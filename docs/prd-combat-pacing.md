# PRD: Combat Pacing — Drama Weight & Tension Arc

*Three misses in a row and the system knows the next hit is going to be cinematic. The player doesn't know. They just feel it.*

## Problem Statement

Combat narration is currently tone-deaf to dramatic weight. A critical killing blow on a nemesis gets the same 2-4 sentence treatment as a routine miss against a random goblin. The narrator has no mechanical signal to distinguish "quick and punchy" from "slow-motion cinematic." Every combat turn costs the same compute, generates the same narration length, and receives the same voice treatment.

This violates two SOUL.md principles:

> **Cost Scales with Drama.** Computational effort should follow narrative weight. A quiet walk through town is cheap. A charmed player perceiving a false reality, a traitor receiving secret objectives — these earn the extra work.

> **Tabletop First, Then Better.** A human DM naturally adjusts pacing — rapid-fire for routine exchanges, pregnant pauses for pivotal moments. We should do the same, then leverage the medium to do it better.

### The Gambler's Fallacy Insight

In real games, repeated failure builds tension. Three missed attacks in a row creates an audience expectation: *something's gotta give*. When the hit finally lands, it feels earned — the release is proportional to the buildup. This is the gambler's fallacy made useful: the system should track failure streaks and ramp dramatic weight accordingly.

A human DM does this instinctively. We make it mechanical.

## Target User

Same as main PRD — operator running sessions for friends. Combat pacing is invisible to players. They experience it as "the narration felt cinematic" without knowing the system drove it.

## Current Architecture

### What exists

- **Combat agent** (`sidequest/agents/combat.py`) resolves mechanics and returns `CombatPatch` with hit/miss/damage results
- **Narrator agent** (`sidequest/agents/narrator.py`) receives combat context and generates prose. Prompt says "2-4 sentences per beat, more for dramatic moments" — but has no signal for what constitutes a dramatic moment
- **GamePromptComposer** (Epic 27, complete) assembles prompts with attention-zone placement. `compose_turn_message()` accepts `pacing_hint` for narrator tension escalation
- **Trope engine** `tension_level` (0.0-1.0) modulates narrator tone — proves the float-drives-prose pattern works
- **Voice pipeline** — `DigestProcessor` condenses narration before TTS, `VoicePreset.rate` controls speech speed
- **Background pipeline** — `asyncio.create_task()` pattern for non-blocking render/audio work

### What's missing

- No `drama_weight` signal on CombatPatch
- No tension tracking across combat turns
- No drama-aware narration length targeting
- No drama-aware voice digest or rate modulation
- No speculative pre-generation during voice playback
- No streaming text delivery synchronized with voice

## Design

### Core: Dual-Track Tension Model

Two independent tracks, final `drama_weight = max(action_tension, stakes_tension)`:

#### Action Track — Gambler's Ramp

Tracks the *feel* of combat action. Boring streaks build tension; dramatic events release it.

```
action_tension = min(base + 0.15 * boring_streak, 0.85)
```

- **Boring turn**: miss, blocked, negligible damage. Increments `boring_streak`.
- **Dramatic event**: critical hit, killing blow, death save, clutch heal. Resets `boring_streak` but the *current turn* gets the accumulated tension as its drama_weight. The release IS the payoff.
- `boring_streak` resets to 0 after a dramatic event.

#### Stakes Track — HP Thresholds

Tracks the *danger* of the encounter. Independent of action quality.

```python
def stakes_tension(combatants: list[Character]) -> float:
    min_hp_pct = min(c.hp / c.max_hp for c in combatants if c.is_active)
    if min_hp_pct <= 0.10: return 0.90  # death's door
    if min_hp_pct <= 0.25: return 0.70  # bloodied and desperate
    if min_hp_pct <= 0.50: return 0.50  # the fight is real
    if min_hp_pct <= 0.75: return 0.30  # getting serious
    return 0.10                          # fresh and confident
```

Considers ALL active combatants — PC at 10% HP is dramatic even if enemies are healthy.

#### Event Spikes

Specific events inject temporary tension that decays over 2 turns:

| Event | Spike | Decay |
|-------|-------|-------|
| Critical hit | +0.30 | -0.15/turn |
| Killing blow | +0.40 | -0.20/turn |
| Death save (fail) | +0.35 | -0.15/turn |
| Death save (success) | +0.25 | -0.10/turn |
| First blood | +0.20 | -0.10/turn |
| Last character standing | +0.40 | -0.15/turn |
| Near miss (within 1 of AC) | +0.10 | -0.05/turn |

Event spikes are additive on top of `max(action, stakes)`, capped at 1.0.

#### Encounter Base

Genre pack configurable starting tension:

| Encounter Type | Base |
|----------------|------|
| Random encounter | 0.10 |
| Planned ambush | 0.30 |
| Boss fight | 0.40 |
| Final confrontation | 0.50 |

#### Cooldown After Climax

After any turn with `drama_weight > 0.80`, enforce 2 turns of max 0.35. This creates **contrast** — the next dramatic moment hits harder because there was a valley between peaks. Film editing, not a constant crescendo.

### Downstream Consumers

#### Narrator — Length Targeting

| Drama Weight | Target | Style |
|-------------|--------|-------|
| < 0.30 | 1 sentence | Punchy, rapid. "The blade glances off his shield." |
| 0.30 - 0.50 | 2-3 sentences | Standard combat flow. Grounded detail. |
| 0.50 - 0.70 | 3-4 sentences | Rising tension. Sensory detail increases. |
| > 0.70 | 4-6 sentences | Full cinematic. Camera slows. Stakes visible. |

Injected via `pacing_hint` in `compose_turn_message()`.

#### Voice Pipeline — Drama-Aware Digest

| Drama Weight | Digest Strategy | Voice Rate |
|-------------|----------------|------------|
| < 0.30 | Aggressive (50 char max) | 1.15x |
| 0.30 - 0.70 | Standard (800 char) | 1.0x |
| > 0.70 | No digest (full text) | 0.95x |

Rate contrast itself signals importance — the player hears the pace shift.

#### TUI — Streaming Text Sync

- `drama_weight < 0.30`: Text appears instantly. No delay.
- `drama_weight 0.30 - 0.70`: Text appears in sentence chunks, paced with voice.
- `drama_weight > 0.70`: Text streams character-by-character, synchronized with voice delivery. Subtitles, not spoilers.

#### Background Pipeline — PlaybackScheduler

Voice playback + player deliberation = 8-35 second window. During this window:

1. **Speculative pre-gen** — Pre-generate narrator responses for 3 most likely player actions (attack, defend, flee). Cache all three. (~pennies per combat round, eliminates perceived wait.)
2. **Image pre-render** — If `drama_weight > 0.60`, speculatively render a dramatic scene image via SceneCache.
3. **Music transition** — Pre-compute crossfade to intensity-appropriate track.
4. **Trope updates** — Lightweight, never skip.
5. **NPC reaction pre-gen** — If an NPC will speak next turn, pre-generate their line.

Priority queue with cancellation if player types before playback finishes.

## Functional Requirements

| FR | Description | Priority |
|----|-------------|----------|
| FR-1 | `TensionTracker` class with action track (gambler's ramp) and stakes track (HP thresholds) | P1 |
| FR-2 | `drama_weight` field on `CombatPatch` (0.0-1.0) | P1 |
| FR-3 | Event spike taxonomy with configurable decay rates | P1 |
| FR-4 | Encounter-level base tension from genre pack | P1 |
| FR-5 | Cooldown after climax (2-turn max 0.35 after >0.80) | P1 |
| FR-6 | Narrator length targeting driven by drama_weight via pacing_hint | P1 |
| FR-7 | Voice digest aggressiveness driven by drama_weight | P2 |
| FR-8 | Voice rate modulation driven by drama_weight | P2 |
| FR-9 | TUI streaming text synchronized with voice delivery | P2 |
| FR-10 | PlaybackScheduler core — priority queue with duration estimate | P2 |
| FR-11 | Speculative narrator pre-gen (3 likely actions) | P2 |
| FR-12 | Drama-weighted image pre-render during playback | P3 |
| FR-13 | `time_to_next_input` telemetry for pacing measurement | P2 |

## Out of Scope

- NPC-specific tension arcs (needs Epic 18 character personality)
- Audience memory / recurring character weight (needs trope engine wiring, Epic 23)
- Player investment signal from input length (needs intent analysis)
- Music intensity generation (music is pre-generated; selection only)

## Success Metrics

- Playtesters report combat "feels cinematic" without being told the system exists
- `time_to_next_input` for NPC turns approaches zero (speculative pre-gen working)
- Drama_weight distribution across a 10-round encounter shows variance (not flat)
- High-drama turns produce 3x the narration length of low-drama turns
- Voice playback utilization > 60% (background tasks filling the window)

## Dependencies

- **Epic 27 (complete)** — GamePromptComposer with compose_turn_message() and pacing_hint
- **Story 25-6 (backlog)** — Voice/TTS integration in TUI (needed for FR-7, FR-8, FR-9)
- **Genre pack schema** — encounter_base_tension field addition
