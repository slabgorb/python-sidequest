---
parent: context-epic-26.md
workflow: tdd
---

# Story 26-2: Axis values in GameState

## Business Context

Axis values define the tone/style configuration for a session. They must be:

1. **Persistent across saves.** Axis values are session-level state, like quest log entries and NPC dispositions. A session saved with `comedy=0.2` and reloaded must restore those exact values.

2. **Adjustable at runtime.** The `/tone` command (26-6) modifies axis values mid-session. These changes flow into the game state and propagate to agents in the next turn via `[TONE UPDATE]` blocks.

3. **Initialized from defaults.** At session start, GameState receives axis definitions from the loaded GenrePack and populates `axis_values` with each axis's `default` value (e.g., `comedy=0.7` from `low_fantasy/axes.yaml`).

Without axis values in GameState, there is nowhere to store the operator's tone choices, and no mechanism to apply them to prompts or persist them across session boundaries.

## Technical Guardrails

**Key file:** `sidequest/game/state.py` — the GameState data model and apply_patch() method.

**Pattern to follow:**
- `apply_patch()` is the transport mechanism for state updates from agents. It already handles combat state updates (lines 207–213), NPC roster changes (lines 231–262), and character evolution (lines 289–339) via partial merges and upserts.
- For axis_values: follow the same pattern. Accept a list of `{axis_id, value}` dicts in the patch, merge into the current axis_values list by axis_id (update existing, skip unknown axes), emit a reactive message if needed.

**AxisValue model:** Will be defined in 26-1 (story 26-1). Expect `class AxisValue(BaseModel)` with `axis_id: str` and `value: float` (0.0–1.0).

**Constraints:**
- Do not break existing patch paths. All other apply_patch() handlers must continue to work.
- Partial updates only — if the patch specifies `{axis_id: "comedy", value: 0.8}`, only that axis changes. Other axes retain their current values.
- No validation on axis_id existence at patch time. The orchestrator/narrator will fail gracefully if an unknown axis is referenced in prompts; the game state is just the container.
- Save/load must round-trip: `GameState.save()` and `GameState.load()` use Pydantic's model_dump_json() and model_validate_json(), so any field on GameState is automatically serialized.

## Scope Boundaries

**In scope:**
- Add `axis_values: list[AxisValue]` field to `GameState` class (default empty list).
- Initialize `axis_values` from genre pack defaults when a session is created (this wiring happens in the orchestrator, but the field must exist on GameState first).
- Support `apply_patch({"axis_values": [...]})` updates for mid-session changes.
- Verify save/load round-trip preserves axis values as JSON.

**Out of scope:**
- Prompt composition with axis values (story 26-3).
- Wiring axis values into orchestrator prompts (story 26-4).
- Reference implementation (axes.yaml for low_fantasy, story 26-5).
- The `/tone` command that triggers mid-session apply_patch calls (story 26-6).

**Dependencies:**
- Depends on story 26-1: AxisValue model and AxisDefinition must be defined first. The import statement `from sidequest.genre.models import AxisValue` must work.

## AC Context

### AC-1: GameState initialized with GenrePack defaults

**Given** a session starts with a loaded `GenrePack` that defines axes (e.g., `low_fantasy` with 3 axes: comedy, gravity, outlook)

**When** the session initializes (orchestrator calls `GameState()` and populates axis_values)

**Then** `GameState.axis_values` is a list of AxisValue instances, one per axis in the genre pack, with values matching the axis definitions' `default` fields
- E.g., `[AxisValue(axis_id="comedy", value=0.7), AxisValue(axis_id="gravity", value=0.5), AxisValue(axis_id="outlook", value=0.5)]`

**Test pattern:** Create a mock GenrePack with axis definitions, construct GameState with axis_values initialized from those defaults, assert the list matches.

---

### AC-2: apply_patch() with axis_values → partial update

**Given** GameState has existing axis_values: `[{axis_id: "comedy", value: 0.2}, {axis_id: "gravity", value: 0.8}, {axis_id: "outlook", value: 0.5}]`

**When** `apply_patch()` is called with: `{"axis_values": [{axis_id: "comedy", value: 0.9}]}`

**Then** GameState.axis_values is updated to: `[{axis_id: "comedy", value: 0.9}, {axis_id: "gravity", value: 0.8}, {axis_id: "outlook", value: 0.5}]`
- Only the `comedy` axis changes; `gravity` and `outlook` remain unchanged.

**Test pattern:** Initialize GameState with three axes, call apply_patch with one axis update, assert the list is merged correctly by axis_id.

---

### AC-3: Save and reload → axis values round-trip correctly

**Given** GameState with `axis_values = [AxisValue(axis_id="comedy", value=0.3), AxisValue(axis_id="gravity", value=0.6)]`

**When** the state is saved to JSON via `GameState.save(path)` and reloaded via `GameState.load(path)`

**Then** the reloaded GameState has identical axis_values with the same axis_ids and values
- JSON serialization must preserve list structure, axis_id strings, and float values.

**Test pattern:** Create GameState with axis_values, save to temp file, load it back, assert axis_values are equal (value-wise and structurally).

---

## Implementation Notes

- The `axis_values` field should have a default factory to avoid mutable default arguments: `axis_values: list[AxisValue] = Field(default_factory=list)`.
- Update the `apply_patch()` method by adding a block similar to the combat or character_updates handlers — check for `"axis_values"` in the patch dict, and if present, merge the provided list with the current list by axis_id.
- No special reactive message is required at patch time (unlike `CharacterStatsChanged`), but if the orchestrator will emit `[TONE UPDATE]` per-turn, it can detect the change via a comparison of axis_values before and after the patch.
- The orchestrator (story 26-4) will be responsible for initializing `axis_values` at session start from genre pack defaults. This story just ensures the field exists and apply_patch handles updates.
