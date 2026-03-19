# Genre Alignment Axes — Design Exploration

**Status:** Exploration (not an ADR)
**Date:** 2026-03-19
**Author:** Architect (Leonard of Quirm)

## Problem Statement

Genre packs define *what* the world is (low fantasy, sci-fi, etc.) but not *how* it feels. The same low-fantasy setting could play as Discworld or as The First Law. Currently, tone is baked into the prompt extensions in `prompts.yaml` — "gritty, low-magic world where survival is never guaranteed" is hardcoded for `low_fantasy`. Changing tone requires a separate genre pack even when the setting, lore, rules, visuals, and audio are identical.

**Goal:** Layer orthogonal tone/style axes on top of genre packs so that a single pack can produce dramatically different play experiences through axis configuration.

## Current Architecture (What We Have)

### Tone is prompt text today

The entire tone pipeline is:

1. `GenrePack.prompts` (`PromptExtensions` model) — per-agent prompt strings in `prompts.yaml`
2. Each agent's `compose_prompt(base, genre_extension)` appends genre text as `[GENRE CONTEXT]`
3. The Orchestrator calls `compose_prompt` for all four agents at init time (lines 297-307 of `orchestrator.py`)
4. Lore, factions, and geography are injected as additional sections

Tone lives entirely in the prose of `prompts.yaml`. There is no structured tone metadata anywhere in the data model.

### Trope engine's tension_level

`TropeDefinition.tension_level` (0.0–1.0) already modulates narrator tone at runtime via `_tension_guidance()` in `narrator.py`:
- `>= 0.8` → "urgent, dramatic, intense"
- `<= 0.3` → "subtle, understated, gentle"
- middle → "growing tension, building momentum"

This is the closest existing mechanism to runtime tone modulation. It's narrow (tension only, narrator only) but proves the pattern works.

## Proposed Data Model

### Option A: Axes in pack.yaml metadata (recommended)

Add an `axes` block to `PackMeta` or as a top-level `axes.yaml` in the genre pack:

```yaml
# axes.yaml (new file in genre pack directory)
definitions:
  - id: gravity
    name: "High / Low"
    description: "Epic grandeur vs street-level stakes"
    poles: ["high", "low"]
    default: 0.5          # midpoint
    genre_specific: true   # only meaningful for this genre

  - id: comedy
    name: "Comedic / Serious"
    description: "Tonal weight — Pratchett vs Abercrombie"
    poles: ["comedic", "serious"]
    default: 0.7          # leans serious
    genre_specific: false  # universal axis

# Per-axis prompt modifiers — keyed by axis id, interpolated by value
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
      the comedy of competent people trapped in incompetent systems. Footnotes
      are acceptable. Death is still possible — it's just embarrassing.
    serious: |
      Every choice matters and the world doesn't care about your feelings.
      Moments of levity exist but they're earned — gallows humor from people
      who've seen too much, not narrative whimsy.
```

**Why this option:** It keeps axes co-located with the genre pack that defines them. Genre-specific axes (high/low fantasy) live next to the lore they modify. Universal axes (comedy/serious) can be defined in every pack or inherited from a base.

### Option B: Session-level override (complementary, not alternative)

Axis values should also be settable at session start and adjustable mid-session:

```python
# In GameState or a new SessionConfig
class AxisValue(BaseModel):
    axis_id: str
    value: float = Field(ge=0.0, le=1.0)  # 0.0 = first pole, 1.0 = second pole

class GameState(BaseModel):
    # ... existing fields ...
    axis_values: list[AxisValue] = []
```

This is not an alternative to Option A — it's the runtime counterpart. The genre pack *defines* axes and their prompt modifiers. The session *sets* where the dial sits.

### What I would NOT do

- **Separate config file outside genre packs.** Axes are meaningless without a genre pack to modify. Don't scatter them.
- **Enum-based discrete levels** (e.g., LOW/MEDIUM/HIGH). A float lets the prompt interpolation be continuous and avoids an explosion of modifier text for every level.
- **Per-character axes.** This adds massive complexity for marginal value. Axes are session-wide tone. Character-level differences are what the narrative state and personality fields already handle.

## Prompt Injection Strategy

### At Orchestrator init (static component)

When the Orchestrator composes prompts (lines 297-307), it already iterates agents and appends genre extensions. The new step:

1. Read axis definitions from genre pack
2. Read axis values from session/GameState (or use defaults)
3. For each axis, interpolate the modifier text based on the float value
4. Append as a new `[TONE]` section after `[GENRE CONTEXT]`

```
[GENRE CONTEXT]
{existing prompts.yaml text — setting, rules}

[TONE]
{interpolated axis modifiers based on current axis values}
```

### Interpolation approach

For a float value between poles, blend the modifier text. Two practical options:

1. **Threshold blend** (simpler): if value < 0.35 use pole A text, if > 0.65 use pole B text, otherwise use both with "Balance between X and Y" framing. This is what I'd start with.
2. **LLM blend** (future): Ask Claude to synthesize a tone description given the two poles and a position. Overkill for now.

### At runtime (dynamic component — mid-session adjustment)

When axes change mid-session, the Orchestrator needs to update agent system prompts. Two options:

1. **Fresh session** (simple, lossy): Start a new Claude session with the updated prompt. Loses conversation context.
2. **Prompt injection in message** (recommended): Include a `[TONE UPDATE]` block in the next agent message, similar to how `[ACTIVE TROPES]` is already injected per-turn by `format_trope_context`. The agent's system prompt doesn't change, but the per-turn context overrides the tone guidance.

Option 2 is clearly better — it's the same pattern the trope engine already uses successfully.

## Interaction with Existing Systems

### Trope engine tension_level

The trope system's `_tension_guidance()` already injects tone words based on tension. Axes need to compose with this, not fight it.

**Resolution:** Tension is *situational* (this scene is tense). Axes are *tonal* (this campaign is comedic). They layer:

- Comedic + high tension = "the situation is dire but described with dark humor and ironic detachment"
- Serious + high tension = "the situation is dire, narrated with visceral urgency"

The `format_trope_context` function should remain as-is. The `[TONE]` section provides the tonal lens; the `[ACTIVE TROPES]` section provides the situational pressure. The narrator synthesizes both naturally — this is literally what LLMs are good at.

### Visual style and audio

Per the brief: visuals and SFX stay the same regardless of axis values. This is correct — a tavern looks the same whether the scene is comedic or serious. The axes modify *narrative voice*, not *assets*.

No changes to `VisualStyle`, `AudioConfig`, or the render/audio pipelines.

### NPC dialogue

The NPC agent's `prompts.yaml` extension currently says "clipped speech, regional slang, guarded manners." Comedy axis at the comedic pole should override this with something like "colorful complaints, running commentary on the absurdity of their situation, names that are slightly too on-the-nose."

This works naturally — the `[TONE]` section would be appended to all agent prompts, including NPC. The modifier text for each axis can include NPC-specific guidance.

### Character creation

`CharCreationScene` narrations in `char_creation.yaml` are static text. Axes could modify how the narrator *frames* those scenes (comedic vs serious delivery) without changing the scene content. This works automatically if the narrator agent is tone-aware during character creation.

## Genre-Universal vs Genre-Specific Axes

| Axis | Universal? | Notes |
|------|-----------|-------|
| Comedic / Serious | Yes | Every genre benefits from this dial |
| Grimdark / Hopeful | Yes | Tone of consequences and world outlook |
| Verbose / Terse | Yes | Narration density — purple prose vs Hemingway |
| High / Low (fantasy) | No | Specific to fantasy genres |
| Hard / Soft (sci-fi) | No | Specific to sci-fi genres |
| Mythic / Mundane | No | Fantasy/historical — divine intervention level |

Genre packs should define which axes they support. A `genre_specific: false` flag marks axes that other packs can reuse (or a shared `base_axes.yaml` could provide universal defaults).

## Open Questions

1. **How many axes before prompt bloat?** Each axis adds ~50-100 words of modifier text. With 4 axes, that's 200-400 extra tokens per agent prompt. Acceptable, but worth watching. The system prompt is already substantial.

2. **Should axes affect the `prompts.yaml` base text or replace it?** I lean toward *augment* — the base text in `prompts.yaml` remains the setting foundation, and `[TONE]` overlays the style. If they conflict, the `[TONE]` section should win (placed after `[GENRE CONTEXT]`).

3. **Player-facing UI for axis selection.** At session start, a Rich slider/selector? Mid-session, a command like `/tone comedy 0.8`? This is a UX question for later.

4. **Axis presets.** Named combinations like "Pratchett mode" (comedy=0.9, gravity=low, verbose=0.6) could be a nice shortcut. Simple dict mapping, no new infrastructure needed.

5. **Validation.** Should axes be bounded to combinations that "make sense"? Probably not — let the player experiment. A comedic grimdark game sounds like Monty Python's Black Knight, and that's fine.

## Implementation Guidance

If this moves to a story:

1. **Data model first:** Add `AxisDefinition` and `AxisModifier` to `genre/models.py`. Add `axes.yaml` to `_FILE_MAP` in `loader.py`. Add `axis_values` to `GameState`.
2. **Prompt composition:** Modify `Orchestrator.__init__` to build a `[TONE]` section from axis values + modifiers. ~20 lines of new code.
3. **Runtime adjustment:** Add `format_tone_context(axis_values, axis_defs)` in a new `genre/axes.py` module, following the `format_trope_context` pattern exactly.
4. **Genre pack update:** Add `axes.yaml` to `low_fantasy/` with gravity + comedy axes as the reference implementation.
5. **Tests:** Axis interpolation, prompt composition with axes, mid-session tone changes.

Estimated scope: one story for the data model + prompt injection, one story for runtime adjustment + UI.
