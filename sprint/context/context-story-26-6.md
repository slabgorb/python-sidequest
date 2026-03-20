---
parent: context-epic-26.md
workflow: tdd
---

# Story 26-6: Operator tone command

## Business Context

The operator needs a player-facing command to view and adjust tone axes mid-session without restarting. The `/tone` command provides a control surface: with no arguments, it displays all configured axes with current values and pole labels in Rich-formatted output; with arguments like `/tone comedy 0.2`, it updates a specific axis and confirms the change. This enables dynamic narrative steering — after a grim scene, the operator can nudge toward gallows humor, or dial up epic grandeur when the party reaches a milestone. The command integrates with the existing `apply_patch()` mechanism (story 26-2) to persist changes to GameState, and the orchestrator's `[TONE UPDATE]` injection (story 26-4) automatically surfaces the change in the next agent turn.

## Technical Guardrails

**Where commands are registered:** `Orchestrator._init_slash_commands()` (lines 555–596) creates a `SlashCommandRouter` and registers handler functions with `.register(name, handler)`. Each handler has signature: `(state: GameState, args: str) -> str`.

**Command parsing:** The router (in `slash_commands/router.py`) extracts the command name and args from input like `/tone comedy 0.5`. The `match()` method splits on the first space; the remaining text becomes `args`.

**Handler return value:** A string that gets displayed to the player in Rich panels. Use Rich markup (`[bold]`, `[cyan]`, etc.) for formatting.

**State mutation:** Handlers receive a `GameState` reference. To persist axis value changes, call `state.apply_patch({"axis_values": [...]})`. The patch format is a list of `{axis_id, value}` dicts — only specified axes update, others retain current values (story 26-2).

**Rich output formatting:** Import `from rich.table import Table` and `from rich.console import Console`. Follow the pattern in `_init_slash_commands()`: use `Console().print()` for direct output or return formatted strings. For the `/tone` display, create a table with columns for axis name, current value, and pole labels.

**Axis metadata:** Access axis definitions via `self.genre_pack.axes` (a list of `AxisDefinition` objects from story 26-1). Each definition has: `id`, `name`, `description`, `poles` (list of 2 strings), `default`, `genre_specific`. GameState.axis_values has the current values (story 26-2).

**Error cases:** Invalid axis id (not in genre pack definitions) → return error listing valid axis ids. Invalid value (not 0.0–1.0) → return error explaining the range. No args → display all axes.

## Scope Boundaries

**In scope:**
- Command handler registration in `Orchestrator._init_slash_commands()` for `/tone`
- Parsing `/tone` input with optional axis_id and value arguments
- Rich-formatted table display of all axes (no args case): axis name, current value (0.0–1.0), pole labels
- `apply_patch()` call to update state when an axis is adjusted
- Confirmation message after update showing the new value
- Error message listing valid axis ids if an unknown axis is specified
- Error message on invalid value (outside 0.0–1.0 range)
- Unit tests covering all three ACs (no args display, successful update, error cases)

**Out of scope:**
- Axis definition data model and loader (story 26-1)
- GameState.axis_values field and apply_patch support (story 26-2)
- Tone context composition (story 26-3)
- Orchestrator injection of `[TONE UPDATE]` blocks per-turn (story 26-4)
- Reference implementation with actual axes.yaml (story 26-5)
- Preset selection at session start (that's orchestrator init, 26-4)

**Dependencies:**
- Depends on 26-1 (AxisDefinition model in genre/models.py)
- Depends on 26-2 (GameState.axis_values field and apply_patch support)
- Depends on 26-4 (Orchestrator init populates axis_values from genre pack defaults; orchestrator reference passed to handler)

## AC Context

### AC-1: /tone with no args displays all axes in Rich table format

**Given** a session with a loaded genre pack defining 3+ axes (e.g., low_fantasy: comedy, gravity, outlook)

**When** the player enters `/tone` with no arguments

**Then** a Rich-formatted output appears showing:
- Column headers: "Axis", "Current Value", "Range", "Poles"
- One row per axis with axis name, current value (as float or percentage), 0.0–1.0 range, and the two pole labels (e.g., "Comedic ← → Serious")
- Optional: a brief header line like "Current Tone Configuration"
- No errors, no state changes

**Test pattern:** Create a mock GameState with axis_values list, call the handler with `args=""`, assert the returned string contains all axis names and current values.

---

### AC-2: /tone <axis_id> <value> updates axis and confirms

**Given** GameState with axis_values `[{axis_id: "comedy", value: 0.2}, ...]`

**When** the player enters `/tone comedy 0.8`

**Then**:
1. The handler calls `state.apply_patch({"axis_values": [{axis_id: "comedy", value: 0.8}]})` to update the state
2. A confirmation message is returned to the player, e.g.: "[green]Tone updated: comedy 0.8 (Serious ← → Comedic)[/green]"
3. The next orchestrator turn picks up the updated axis_values and injects `[TONE UPDATE]` into agent prompts (handled by 26-4, but this AC confirms the state change happened)

**Test pattern:** Initialize GameState with axis_values, call handler with `args="comedy 0.8"`, assert apply_patch was called with the correct dict, assert returned string contains "comedy" and "0.8".

---

### AC-3: /tone <invalid_axis> <value> returns error with valid axis ids

**Given** a genre pack with valid axes: comedy, gravity, outlook

**When** the player enters `/tone invalid_axis 0.5`

**Then** an error message is returned listing the valid axis ids, e.g.:
```
[red]Invalid axis id: 'invalid_axis'
Valid axes: comedy, gravity, outlook[/red]
```
- No state changes
- apply_patch is not called
- The list of valid ids comes from genre_pack.axes[*].id

**Test pattern:** Call handler with `args="invalid_axis 0.5"`, assert returned string contains "Invalid axis" and lists valid ids, assert apply_patch was not called.

---

### AC-4: /tone <axis_id> <invalid_value> returns range error

**Given** any axis id

**When** the player enters `/tone comedy 1.5` or `/tone gravity -0.1` (values outside 0.0–1.0)

**Then** an error message is returned, e.g.:
```
[red]Invalid value: must be between 0.0 and 1.0 (received: 1.5)[/red]
```
- No state changes
- apply_patch is not called

**Test pattern:** Call handler with `args="comedy 1.5"`, assert error message, assert apply_patch was not called. Repeat for negative values.

---

### AC-5: /tone with malformed input returns usage hint

**Given** any malformed input like `/tone comedy` (missing value) or `/tone` with too many args

**When** the player enters `/tone comedy` (axis but no value)

**Then** a helpful message is returned, e.g.:
```
[yellow]Usage: /tone [<axis_id> <value>]
  /tone — display all axes
  /tone comedy 0.5 — set comedy to 0.5[/yellow]
```
- No state changes

**Test pattern:** Call handler with `args="comedy"` (no value), assert usage message returned.
