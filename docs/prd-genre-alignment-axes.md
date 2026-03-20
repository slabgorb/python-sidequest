# PRD: Genre Alignment Axes

*The same low-fantasy setting could play as Discworld or as The First Law. Right now, you'd need two genre packs to find out.*

## Problem Statement

Genre packs define *what* the world is (low fantasy, sci-fi, cosmic horror) but not *how* it feels. Tone is currently baked into the prose of `prompts.yaml` — "gritty, low-magic world where survival is never guaranteed" is hardcoded for `low_fantasy`. Changing tone requires duplicating an entire genre pack even when the setting, lore, rules, visuals, and audio are identical.

This creates two problems:

1. **Genre pack sprawl.** Every tone variation of a setting becomes a separate pack to maintain. "Comedic low fantasy" and "grimdark low fantasy" share 90% of their content but live as separate directories with separate lore, rules, archetypes, and audio.

2. **No runtime tone control.** Once a session starts, the tone is fixed. The operator can't nudge the world toward gallows humor after a grim scene or dial up the epic grandeur when the party reaches the ancient citadel. The trope engine's `tension_level` proves per-turn tone modulation works — but it only covers tension, and only for the narrator.

### SOUL.md Alignment

> **Genre Truth.** Consequences follow the genre pack's tone and lethality. Don't soften beyond it, don't escalate beyond it.

Axes *are* genre truth — they let the operator define exactly what that truth is. A comedic axis doesn't soften consequences; it changes how the narrator describes them. A low-gravity axis doesn't reduce stakes; it makes them personal instead of cosmic.

> **Cost Scales with Drama.** Computational effort should follow narrative weight.

Axis modifiers add ~50-100 tokens per axis to agent prompts. With 3-4 axes, that's 150-400 extra tokens — a fraction of the genre context already injected. The cost is proportional to the tonal precision gained.

## Target User

Same as the main PRD: a technically savvy operator running a session for friends. The operator selects axis values at session start (or accepts genre pack defaults) and can adjust mid-session via a command. Players never interact with axes directly — they experience the result as consistent tone.

## Current Architecture

### Tone is prompt text today

The entire tone pipeline:

1. `GenrePack.prompts` → `PromptExtensions` model holds per-agent prompt strings from `prompts.yaml`
2. `Orchestrator.__init__` (L330-355) composes agent prompts: `compose_prompt(base, genre_extension)` appends genre text as `[GENRE CONTEXT]`
3. Lore, factions, and geography are injected as additional sections (L357-369)
4. No structured tone metadata exists anywhere in the data model

### Trope engine's tension_level (existing pattern)

`TropeDefinition.tension_level` (0.0–1.0) already modulates narrator tone at runtime via `_tension_guidance()` in `narrator.py`:
- `>= 0.8` → "urgent, dramatic, intense"
- `<= 0.3` → "subtle, understated, gentle"
- middle → "growing tension, building momentum"

This is narrow (tension only, narrator only) but **proves the pattern works**: a float value driving prompt text injection per-turn, composing naturally with other context sections.

### What we have that helps

| Existing | Reusable For |
|----------|-------------|
| `PromptExtensions` model | Extend with axis modifier fields |
| `_FILE_MAP` in `loader.py` | Add `axes.yaml` discovery |
| `compose_prompt()` pattern | Inject `[TONE]` section after `[GENRE CONTEXT]` |
| `format_trope_context()` | Template for `format_tone_context()` |
| `GameState.apply_patch()` | Axis value changes via agent patch cycle |
| `TropeState.progression` (0.0–1.0) | Proves float-driven narrative modulation works |

## Solution: Orthogonal Tone Axes

Layer configurable tone/style axes on top of genre packs. A single pack produces dramatically different play experiences by adjusting axis values — no content duplication.

### Axis Definition (in genre pack)

Each genre pack declares its supported axes in a new `axes.yaml` file:

```yaml
# genre_packs/low_fantasy/axes.yaml
definitions:
  - id: gravity
    name: "High / Low"
    description: "Epic grandeur vs street-level stakes"
    poles: ["high", "low"]
    default: 0.5
    genre_specific: true

  - id: comedy
    name: "Comedic / Serious"
    description: "Tonal weight — Pratchett vs Abercrombie"
    poles: ["comedic", "serious"]
    default: 0.7    # leans serious
    genre_specific: false

  - id: outlook
    name: "Grimdark / Hopeful"
    description: "Does the world reward good intentions or punish naivety?"
    poles: ["grimdark", "hopeful"]
    default: 0.5
    genre_specific: false

modifiers:
  gravity:
    low: |
      Stakes are personal, not world-ending. Daggers in the dark, debts unpaid,
      a name whispered in the wrong tavern. Heroes are not heroes — they're
      people trying not to get killed before supper.
    high: |
      The world trembles at the edge of transformation. Ancient powers stir,
      prophecies coalesce, and the choices of the few will echo through ages.
      Even small moments carry the weight of destiny.

  comedy:
    comedic: |
      The world is absurd and knows it. Lean into irony, understatement, and
      the comedy of competent people trapped in incompetent systems. Death is
      still possible — it's just embarrassing.
    serious: |
      Every choice matters and the world doesn't care about your feelings.
      Moments of levity exist but they're earned — gallows humor from people
      who've seen too much, not narrative whimsy.

  outlook:
    grimdark: |
      Good intentions get people killed. The powerful exploit the weak, and
      idealism is a luxury for those who haven't lost anything yet. Victories
      are Pyrrhic. Trust is a vulnerability.
    hopeful: |
      Kindness matters and courage is rewarded — not always immediately, but
      eventually. The world is hard but not hopeless. Small acts of decency
      ripple outward. Heroes are flawed but genuine.
```

### Axis Values at Runtime

Axis values live in `GameState` as session-level configuration:

```python
class AxisValue(BaseModel):
    axis_id: str
    value: float = Field(ge=0.0, le=1.0)  # 0.0 = first pole, 1.0 = second pole

class GameState(BaseModel):
    # ... existing fields ...
    axis_values: list[AxisValue] = []
```

Values are set at session start (from genre pack defaults or operator override) and adjustable mid-session.

### Prompt Injection

Two injection points, following existing patterns:

**At init (static):** After `[GENRE CONTEXT]`, inject a `[TONE]` section built from axis values and modifiers. All four agents receive it.

```
[GENRE CONTEXT]
{existing prompts.yaml text}

[TONE]
{interpolated axis modifiers based on current values}
```

**Per-turn (dynamic):** When axes change mid-session, inject a `[TONE UPDATE]` block in the next agent message — the same pattern `format_trope_context` uses for `[ACTIVE TROPES]`. No session restart needed.

### Interpolation

Threshold blend (simple, deterministic):
- Value < 0.35 → use first pole text
- Value > 0.65 → use second pole text
- 0.35–0.65 → use both poles with "Balance between X and Y" framing

No LLM-based blending. The threshold approach is predictable, testable, and cheap.

## Interaction with Existing Systems

### Trope engine tension_level

Tension is *situational* (this scene is tense). Axes are *tonal* (this campaign is comedic). They layer naturally:

- Comedic + high tension = dire situation described with dark humor and ironic detachment
- Serious + high tension = dire situation narrated with visceral urgency
- Hopeful + high tension = stakes are real but the narrative implies a way through

`format_trope_context` remains unchanged. `[TONE]` and `[ACTIVE TROPES]` are separate prompt sections. The LLM synthesizes both — this is literally what it's good at.

### Visual style and audio

Axes modify *narrative voice*, not *assets*. A tavern looks and sounds the same whether the scene is comedic or serious. No changes to `VisualStyle`, `AudioConfig`, or the render/audio pipelines.

### NPC dialogue

The NPC agent's prompt extension currently prescribes a fixed dialogue style. Axis modifiers in `[TONE]` override this naturally — the comedic modifier can specify "colorful complaints, running commentary on the absurdity" while the serious modifier keeps "clipped speech, guarded manners." The NPC agent receives the same `[TONE]` section as all other agents.

### Character creation

`CharCreationScene` narrations are static text. Axes modify how the narrator *frames* those scenes without changing scene content. This works automatically since the narrator agent is tone-aware during character creation.

## Genre-Universal vs Genre-Specific Axes

| Axis | Universal? | Notes |
|------|-----------|-------|
| Comedic / Serious | Yes | Every genre benefits from this dial |
| Grimdark / Hopeful | Yes | Tone of consequences and world outlook |
| Verbose / Terse | Yes | Narration density — purple prose vs Hemingway |
| High / Low (fantasy) | No | Specific to fantasy genres |
| Hard / Soft (sci-fi) | No | Specific to sci-fi genres |
| Mythic / Mundane | No | Fantasy/historical — divine intervention level |

Genre packs declare which axes they support via `genre_specific: true/false`. Universal axes (`genre_specific: false`) can be shared across packs via a base `axes.yaml` or defined independently per pack.

### Axis Presets

Named combinations for quick setup:

```yaml
presets:
  pratchett:
    description: "Discworld — absurd, warm, sharply observed"
    values: { comedy: 0.1, gravity: 0.3, outlook: 0.6 }
  abercrombie:
    description: "First Law — brutal, cynical, darkly funny"
    values: { comedy: 0.6, gravity: 0.4, outlook: 0.2 }
  tolkien:
    description: "High epic — grand, earnest, mythic"
    values: { comedy: 0.9, gravity: 0.9, outlook: 0.7 }
  leiber:
    description: "Fafhrd & Mouser — swashbuckling, irreverent, street-level"
    values: { comedy: 0.3, gravity: 0.2, outlook: 0.5 }
```

Simple dict mapping, no new infrastructure. Stored in `axes.yaml` alongside definitions.

## Functional Requirements

### FR-1: Axis Definition Data Model
Add `AxisDefinition`, `AxisModifier`, and `AxisPreset` Pydantic models to `sidequest/genre/models.py`. Add `axes` field to `GenrePack`. Extend `_FILE_MAP` in `loader.py` to discover `axes.yaml`. Validate modifier keys match definition pole names.

### FR-2: Axis Values in GameState
Add `axis_values: list[AxisValue]` to `GameState`. Initialize from genre pack defaults at session start. Support `apply_patch()` updates for mid-session changes.

### FR-3: Tone Context Composition
Create `format_tone_context(axis_values, axis_defs)` in `sidequest/genre/axes.py`, following the `format_trope_context` pattern. Threshold interpolation. Returns formatted `[TONE]` text block.

### FR-4: Orchestrator Tone Injection
Modify `Orchestrator.__init__` to build and inject `[TONE]` section after `[GENRE CONTEXT]` for all four agents. Source axis values from `GameState`, definitions from `GenrePack`.

### FR-5: Per-Turn Tone Updates
When `axis_values` change in `GameState`, include `[TONE UPDATE]` block in the next agent message. Same injection pattern as `format_trope_context` for `[ACTIVE TROPES]`.

### FR-6: Low Fantasy Axes Reference Implementation
Create `axes.yaml` for `low_fantasy` genre pack with gravity, comedy, and outlook axes. Include modifier text for all poles. Include at least 2 presets.

### FR-7: Operator Tone Command
CLI command for mid-session axis adjustment: `/tone <axis_id> <value>` (e.g., `/tone comedy 0.8`). Display current axis values when called with no args. Rich-formatted output showing axis positions.

## Story Breakdown

Stories are ordered by dependency and value. Each can be developed and shipped independently.

| # | Story | Points | Deps | Notes |
|---|-------|--------|------|-------|
| 1 | **Axis data model + loader** — `AxisDefinition`, `AxisModifier`, `AxisPreset` models, `_FILE_MAP` extension, `axes.yaml` validation | 3 | None | Foundation — everything else depends on this |
| 2 | **AxisValue in GameState** — `axis_values` field, `apply_patch()` support, session save/load round-trip | 2 | 1 | Runtime state tracking |
| 3 | **Tone context composition** — `format_tone_context()`, threshold interpolation, `[TONE]` block generation | 3 | 1 | Core prompt injection logic |
| 4 | **Orchestrator tone injection** — inject `[TONE]` at init, `[TONE UPDATE]` per-turn on change | 3 | 2, 3 | Wires axes into agent prompts |
| 5 | **Low fantasy axes.yaml** — reference implementation with 3 axes, modifier text, presets | 2 | 1 | Content — gives story 4 real data to inject |
| 6 | **`/tone` operator command** — CLI command, Rich display, mid-session adjustment | 2 | 2, 4 | Player-facing interface |

**Total: 15 points across 6 stories.**

### Critical Path: Stories 1 → 3 → 4 + 5 (11 points)

Stories 1, 3, and 4 form the core pipeline: define axes, compose tone text, inject into prompts. Story 5 provides the content. After these four, the system is functional with genre pack defaults — no operator interaction needed.

### Polish: Stories 2 + 6 (4 points)

Story 2 adds persistence (axis values survive save/load). Story 6 adds runtime adjustment. Both are valuable but not required for the core experience of "genre pack defaults produce tonally distinct sessions."

## Non-Goals

- **Per-character axes.** Massive complexity for marginal value. Axes are session-wide tone. Character-level differences are what personality fields and NPC archetypes already handle.
- **LLM-based interpolation.** Asking Claude to synthesize a blended tone description from two poles. Overkill — threshold blend is predictable, testable, and free.
- **Audio axis coupling.** Axes modify narrative voice, not audio. The audio system has its own variation mechanism (theme families, per the thematic audio PRD). They compose later without coupling now.
- **Axis validation/restrictions.** No enforcing "sensible" combinations. A comedic grimdark game sounds like Monty Python's Black Knight, and that's fine.
- **Discrete enum levels.** A float lets interpolation be continuous and avoids an explosion of modifier text. Three thresholds (pole A / blend / pole B) is sufficient granularity.

## Success Metrics

- **Zero genre pack duplication** for tone variants — one `low_fantasy` pack serves comedic, serious, grimdark, and hopeful configurations
- **Perceptible tone shift** when axis values differ by ≥ 0.4 on any axis (validated in playtest)
- **No tone/tension conflicts** — axes and trope tension compose cleanly without contradictory narrator behavior
- **< 400 extra tokens** in agent system prompts with 4 axes configured
- **Preset selection at session start** takes < 5 seconds (pick from named list)

## Open Questions

1. **How many axes before prompt bloat?** Each axis adds ~50-100 words of modifier text. With 4 axes, that's 200-400 extra tokens per agent. Acceptable, but worth monitoring. Should we cap at 4 axes per genre pack or let pack authors decide?

2. **Should axes affect `prompts.yaml` base text or augment it?** Recommendation: augment. Base text in `prompts.yaml` remains the setting foundation. `[TONE]` overlays style. If they conflict, `[TONE]` wins (placed after `[GENRE CONTEXT]`).

3. **Axis drift over a session.** Should axes shift gradually based on narrative events (e.g., a tragedy nudges `outlook` toward grimdark)? This is interesting but complex — probably a separate story for automatic axis modulation via the world state agent.

4. **Cross-pack axis inheritance.** Universal axes defined once and inherited by all packs, or redefined per pack? Per-pack is simpler and avoids a new discovery mechanism. Revisit if/when we have 5+ genre packs.
