---
stepsCompleted: ["step-01-validate-prerequisites", "step-02-design-epics", "step-03-create-stories"]
inputDocuments:
  - docs/prd-genre-alignment-axes.md
  - docs/explorations/genre-alignment-axes.md
  - docs/architecture.md
  - docs/prd.md
---

# Genre Alignment Axes - Epic Breakdown

## Overview

This document provides the complete epic and story breakdown for the Genre Alignment Axes feature, decomposing the requirements from the PRD and Architecture into implementable stories.

## Requirements Inventory

### Functional Requirements

FR-1: **Axis Definition Data Model** — Add `AxisDefinition`, `AxisModifier`, and `AxisPreset` Pydantic models to `sidequest/genre/models.py`. Add `axes` field to `GenrePack`. Extend `_FILE_MAP` in `loader.py` to discover `axes.yaml`. Validate modifier keys match definition pole names.

FR-2: **Axis Values in GameState** — Add `axis_values: list[AxisValue]` to `GameState`. Initialize from genre pack defaults at session start. Support `apply_patch()` updates for mid-session changes.

FR-3: **Tone Context Composition** — Create `format_tone_context(axis_values, axis_defs)` in `sidequest/genre/axes.py`, following the `format_trope_context` pattern. Threshold interpolation (< 0.35 pole A, > 0.65 pole B, middle blends). Returns formatted `[TONE]` text block.

FR-4: **Orchestrator Tone Injection** — Modify `Orchestrator.__init__` to build and inject `[TONE]` section after `[GENRE CONTEXT]` for all four agents. Source axis values from `GameState`, definitions from `GenrePack`.

FR-5: **Per-Turn Tone Updates** — When `axis_values` change in `GameState`, include `[TONE UPDATE]` block in the next agent message. Same injection pattern as `format_trope_context` for `[ACTIVE TROPES]`.

FR-6: **Low Fantasy Axes Reference Implementation** — Create `axes.yaml` for `low_fantasy` genre pack with gravity, comedy, and outlook axes. Include modifier text for all poles. Include at least 2 presets (e.g., "pratchett", "abercrombie", "tolkien", "leiber").

FR-7: **Operator Tone Command** — CLI command for mid-session axis adjustment: `/tone <axis_id> <value>`. Display current axis values when called with no args. Rich-formatted output showing axis positions.

### NonFunctional Requirements

NFR-1: **Token Budget** — Axis modifiers must add < 400 extra tokens to agent system prompts with 4 axes configured.

NFR-2: **Perceptible Tone Shift** — Axis value differences of >= 0.4 on any axis must produce perceptibly different narrator output (validated in playtest).

NFR-3: **Compose, Don't Conflict** — Axes and trope engine `tension_level` must compose cleanly without contradictory narrator behavior. Tension is situational; axes are tonal.

NFR-4: **No Asset Coupling** — Axes modify narrative voice only. No changes to `VisualStyle`, `AudioConfig`, or audio/render pipelines.

NFR-5: **Backward Compatibility** — Genre packs without `axes.yaml` must continue to work unchanged. Axes are optional.

NFR-6: **Preset Selection Speed** — Preset selection at session start must take < 5 seconds (pick from named list).

### Additional Requirements

**From Architecture:**
- Axes integrate via the existing `compose_prompt(base, extension)` pattern in each agent
- `[TONE]` section placed after `[GENRE CONTEXT]` in prompt composition order
- `GameState.apply_patch()` must support `axis_values` updates without breaking existing patch paths
- `_FILE_MAP` in `loader.py` must register `axes.yaml` as an optional file (not required)
- `format_tone_context()` follows the established `format_trope_context()` pattern exactly

**From Exploration doc:**
- Threshold interpolation chosen over LLM blend (deterministic, testable, free)
- Session-level axis values (not per-character) to avoid complexity explosion
- `genre_specific: true/false` flag on definitions for future cross-pack reuse
- Presets stored in `axes.yaml` alongside definitions (no separate infrastructure)

### FR Coverage Map

| FR | Epic | Summary |
|----|------|---------|
| FR-1 | Epic 1 | Axis definition data model + loader |
| FR-2 | Epic 1 | Axis values in GameState |
| FR-3 | Epic 1 | Tone context composition |
| FR-4 | Epic 1 | Orchestrator tone injection |
| FR-5 | Epic 1 | Per-turn tone updates |
| FR-6 | Epic 1 | Low fantasy axes.yaml content |
| FR-7 | Epic 1 | `/tone` operator command |

## Epic List

### Epic 1: Genre Alignment Axes

The operator can configure and adjust session tone via orthogonal axes — start a "Pratchett mode" low-fantasy session and nudge it toward grimdark mid-play, all without duplicating genre packs.

**FRs covered:** FR-1, FR-2, FR-3, FR-4, FR-5, FR-6, FR-7
**Estimated points:** 15

---

## Epic 1: Genre Alignment Axes

The operator can configure and adjust session tone via orthogonal axes — start a "Pratchett mode" low-fantasy session and nudge it toward grimdark mid-play, all without duplicating genre packs.

### Story 1.1: Axis Definition Data Model and Loader

As a **genre pack author**,
I want to define tone axes with poles and modifier text in `axes.yaml`,
So that my genre pack can support multiple tonal configurations without content duplication.

**Acceptance Criteria:**

**Given** a genre pack directory with an `axes.yaml` file
**When** `GenrePackLoader.load()` is called
**Then** the returned `GenrePack` includes parsed `AxisDefinition`, `AxisModifier`, and `AxisPreset` objects
**And** modifier keys are validated against definition pole names (mismatches raise `ValidationError`)

**Given** a genre pack directory without an `axes.yaml` file
**When** `GenrePackLoader.load()` is called
**Then** the `GenrePack` loads successfully with an empty axes configuration
**And** no errors are raised (backward compatibility)

**Given** an `axes.yaml` with a preset referencing an undefined axis id
**When** `GenrePackLoader.load()` is called
**Then** a `ValidationError` is raised identifying the invalid preset

**FRs:** FR-1 | **Points:** 3

---

### Story 1.2: Axis Values in GameState

As a **session operator**,
I want axis values to persist in the game state,
So that tone settings survive save/load and can be updated mid-session.

**Acceptance Criteria:**

**Given** a `GameState` with no explicit axis values
**When** the state is initialized with a `GenrePack` that defines axes
**Then** `axis_values` is populated from the genre pack defaults

**Given** a `GameState` with axis values
**When** `apply_patch({"axis_values": [{"axis_id": "comedy", "value": 0.2}]})` is called
**Then** the comedy axis value is updated to 0.2
**And** other axis values remain unchanged

**Given** a `GameState` with axis values
**When** the state is saved and reloaded
**Then** axis values round-trip correctly (values match within float precision)

**FRs:** FR-2 | **Points:** 2

---

### Story 1.3: Tone Context Composition

As a **game system**,
I want to compose a `[TONE]` text block from axis values and definitions,
So that agent prompts reflect the configured tonal style.

**Acceptance Criteria:**

**Given** axis definitions with two poles and a value < 0.35
**When** `format_tone_context()` is called
**Then** the output contains only the first pole's modifier text

**Given** axis definitions with two poles and a value > 0.65
**When** `format_tone_context()` is called
**Then** the output contains only the second pole's modifier text

**Given** axis definitions with two poles and a value between 0.35 and 0.65
**When** `format_tone_context()` is called
**Then** the output contains both poles' modifier text with blending framing

**Given** 4 axes configured with modifier text
**When** `format_tone_context()` is called
**Then** the total output is < 400 tokens (NFR-1)

**FRs:** FR-3 | **Points:** 3

---

### Story 1.4: Orchestrator Tone Injection

As a **session operator**,
I want all four agents to narrate in the configured tone from the first scene,
So that axis settings produce a perceptibly different play experience.

**Acceptance Criteria:**

**Given** a `GenrePack` with axes and a `GameState` with axis values
**When** the Orchestrator initializes agent prompts
**Then** each agent's system prompt contains a `[TONE]` section after `[GENRE CONTEXT]`
**And** the `[TONE]` content matches `format_tone_context()` output

**Given** axis values that change during a session (via `apply_patch`)
**When** the next agent message is composed
**Then** a `[TONE UPDATE]` block is included reflecting the new values
**And** the agent's behavior shifts to match the updated tone

**Given** a `GenrePack` without axes
**When** the Orchestrator initializes agent prompts
**Then** no `[TONE]` section is injected
**And** prompts are identical to the current behavior (backward compatibility)

**FRs:** FR-4, FR-5 | **Points:** 3

---

### Story 1.5: Low Fantasy Axes Reference Implementation

As a **session operator**,
I want the low_fantasy genre pack to ship with tone axes and presets,
So that I can start a "Pratchett" or "Abercrombie" session immediately.

**Acceptance Criteria:**

**Given** the `low_fantasy` genre pack
**When** loaded by `GenrePackLoader`
**Then** it defines at least 3 axes: gravity, comedy, and outlook
**And** each axis has modifier text for both poles

**Given** the `low_fantasy` genre pack
**When** loaded by `GenrePackLoader`
**Then** it includes at least 4 named presets (e.g., pratchett, abercrombie, tolkien, leiber)
**And** each preset maps to valid axis ids with values between 0.0 and 1.0

**Given** two sessions started with different presets (e.g., "pratchett" vs "abercrombie")
**When** the narrator describes the same scene
**Then** the tone is perceptibly different (NFR-2 — validated in playtest)

**FRs:** FR-6 | **Points:** 2

---

### Story 1.6: Operator Tone Command

As a **session operator**,
I want a `/tone` command to view and adjust axes mid-session,
So that I can steer the tone in response to how the session is going.

**Acceptance Criteria:**

**Given** a running session with axes configured
**When** the operator types `/tone` with no arguments
**Then** a Rich-formatted display shows all axes with current values and pole labels

**Given** a running session with axes configured
**When** the operator types `/tone comedy 0.2`
**Then** the comedy axis value is updated in `GameState`
**And** the next agent turn includes a `[TONE UPDATE]` block
**And** confirmation is displayed to the operator

**Given** a running session
**When** the operator types `/tone invalid_axis 0.5`
**Then** an error message lists the valid axis ids

**FRs:** FR-7 | **Points:** 2

---

### Story Dependencies

```
1.1 (data model) ─┬─→ 1.2 (GameState) ─┬─→ 1.4 (orchestrator) ─→ 1.6 (/tone command)
                   ├─→ 1.3 (composition) ─┘
                   └─→ 1.5 (low_fantasy content)
```

**Total: 6 stories, 15 points. All FRs covered.**
