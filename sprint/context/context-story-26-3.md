---
parent: context-epic-26.md
workflow: tdd
---

# Story 26-3: Tone context composition

## Business Context

Axis values (floats 0.0–1.0) must be translated into natural language modifiers that instruct the four game agents (Narrator, Combat, NPC, WorldState) how to adjust their tone for the session. `format_tone_context()` composes a `[TONE]` prompt section from axis values and axis definitions using threshold interpolation: values below 0.35 yield one pole's text, values above 0.65 yield the other pole's text, and values in between blend both. This is the core logic that bridges session configuration to prompt injection.

The function follows the pattern established by `format_trope_context()` in `narrator.py`: returns a formatted markdown block that starts with an HTML comment marker and a section header, builds content from the game state, and ends with a closing comment. The output becomes part of the agent prompts at session init (static injection) and per-turn when axes change (dynamic injection via `[TONE UPDATE]`).

## Technical Guardrails

**New file:** `sidequest/genre/axes.py`

**Function signature:** Follow `format_trope_context()` exactly.
- `format_trope_context(game_state: GameState, trope_defs: list[TropeDefinition]) -> str`
- New: `format_tone_context(axis_values: list[AxisValue], axis_defs: list[AxisDefinition]) -> str`

**Threshold interpolation logic:**
- Value < 0.35 → first pole modifier text only
- Value > 0.65 → second pole modifier text only
- Value 0.35–0.65 → both poles with "Balance between X and Y" framing

**Output format:**
- Opens with `<!-- START: tone -->\n[TONE]`
- Each axis produces a subsection (axis name, current value description, modifier text)
- Closes with `<!-- END: tone -->`
- Empty string if no axes or empty axis_values list

**Token budget constraint:** Total output must stay under 400 tokens for 4 axes (NFR-1). Modifier text is already 50-100 words per axis per pole; interpolation framing adds ~20 words per middle-range axis.

**Pure function requirements:**
- No side effects (no GameState mutation, no I/O)
- Deterministic output for same input
- No LLM calls — threshold logic only
- No external state dependencies

## Scope Boundaries

**In scope:**
- `format_tone_context(axis_values, axis_defs) -> str` function definition
- Threshold interpolation logic (< 0.35, > 0.65, middle blend)
- `[TONE]` block formatting with HTML comment markers and structured axis subsections
- Unit tests for threshold boundaries and token output
- Edge cases: empty axis lists, single axis, all axes in blend range

**Out of scope:**
- GameState integration (story 26-2)
- Orchestrator prompt injection call to `format_tone_context()` (story 26-4)
- Per-turn `[TONE UPDATE]` injection (story 26-4/26-5)
- `/tone` command (story 26-6)
- Axis definition data model and loader (story 26-1)
- AxisValue model changes to GameState (story 26-2)

## AC Context

**AC1:** When an axis value < 0.35, format_tone_context returns the first pole's modifier text (no mention of the second pole).

**AC2:** When an axis value > 0.65, format_tone_context returns the second pole's modifier text (no mention of the first pole).

**AC3:** When an axis value is 0.35–0.65 (inclusive), format_tone_context includes both poles' modifier texts with a transition phrase like "Balance between X and Y" or "Blend of X and Y".

**AC4:** With all 4 axes configured and in middle range (full blending), total [TONE] block output is < 400 tokens. Verify via token counter after interpolation tests pass.

**AC5:** Empty or None axis_values returns empty string (""). Empty axis_defs with non-empty axis_values returns empty string.

**AC6:** Function matches `format_trope_context()` pattern: HTML comment markers (<!-- START/END -->), section header, multi-line subsections per axis, pure function with no side effects.
