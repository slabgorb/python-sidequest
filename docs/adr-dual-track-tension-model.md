# ADR: Dual-Track Tension Model — Gambler's Ramp + HP Stakes

**Status:** Accepted
**Date:** 2026-03-21 (retrospective)

## Context

Combat pacing needs a signal that tells the narration, voice, and rendering subsystems "how dramatic is this moment?" The existing pacing detection (see `adr-pacing-detection.md`) handles turn-to-turn quiet detection and escalation hints, but combat encounters need a continuous tension signal that responds to both mechanical danger and narrative monotony.

Two failure modes exist without this:
1. **Mechanically dangerous but narratively boring** — player at 10% HP, but every round is "you swing, you miss." The system should still signal high drama.
2. **Mechanically safe but narratively stale** — player at full HP, but five rounds of nothing interesting. The system should inject variety.

## Decision

**A `TensionTracker` produces a `drama_weight` (0.0–1.0) by combining two independent tracks: a gambler's ramp (boring streak counter) and HP-based stakes. Event spikes from a `CombatEvent` table temporarily override the signal.**

### Track 1: Gambler's Ramp

Counts consecutive "quiet" combat turns. Tension rises as nothing happens — the longer the lull, the more the system expects (and signals for) a dramatic break:

```
quiet_turns: 0 → weight: 0.0
quiet_turns: 3 → weight: 0.3
quiet_turns: 6 → weight: 0.6
quiet_turns: 10+ → weight: 1.0
```

### Track 2: HP Stakes

Maps the party's health situation to a danger signal:

```
all healthy (>75% HP) → weight: 0.0
wounded (50-75%) → weight: 0.3
critical (<25%) → weight: 0.7
downed party member → weight: 1.0
```

### Combined Signal

`drama_weight = max(gambler_weight, hp_weight, spike_weight)`

Using `max` rather than average ensures that ANY source of high tension is honored.

### Event Spikes

Discrete combat events temporarily spike the signal regardless of tracks:

| Event | Spike Magnitude | Decay |
|-------|----------------|-------|
| Critical hit | 0.8 | Per-turn cooldown |
| Kill/down | 1.0 | Per-turn cooldown |
| Spell effect | 0.6 | Per-turn cooldown |
| Miss streak broken | 0.5 | Per-turn cooldown |

## Consumers

| Consumer | How it uses drama_weight |
|----------|------------------------|
| Narrative delivery | Selects INSTANT/SENTENCE/STREAMING mode |
| Voice synthesis | Adjusts delivery speed and emphasis |
| Render priority | Higher drama_weight → higher render priority |
| Narration length | Higher drama_weight → more elaborate prose |

## Alternatives Considered

**Single-track HP only:** Misses the "boring combat" problem entirely. Five rounds of exchanging misses at full HP would signal zero tension.

**LLM-assessed drama:** Accurate but adds 2-5s latency per turn on the critical path. Unacceptable for combat pacing.

**Fixed escalation curve:** Predictable. Players would learn the pattern. The gambler's ramp introduces natural variance.

## Implementation

`sidequest/game/tension.py` — `TensionTracker` class (~252 LOC)
