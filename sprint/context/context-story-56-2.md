---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-2: Assignment engine — randomize hidden role, motive, method, and atmosphere at session start

## Business Context

When a scenario session starts, the system must pick who did it, why, how, when, and what the atmosphere feels like — all from the valid combinations in the assignment matrix. The player never sees the assignment directly; it flows into NPC prompts and clue graph activation.

The engine must avoid repeating recent assignments (via cumulative memory) so replays feel genuinely different.

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/scenario/assignment.py` | New file: `AssignmentEngine` class |
| `sidequest/game/state.py` | Add `scenario_assignment: ScenarioAssignment | None` field to GameState (confidential, excluded from player-facing context) |
| `sidequest/orchestrator.py` | Call `AssignmentEngine.assign()` during scenario init, store result in GameState |

### AssignmentEngine

```python
class ScenarioAssignment(BaseModel):
    """The confidential result of role assignment. Never exposed to players."""
    guilty_suspect_id: str
    motive: str
    method: str
    opportunity: str
    atmosphere_variant_id: str
    npc_mood_overrides: dict[str, str]

class AssignmentEngine:
    def __init__(self, scenario: ScenarioPack, cumulative_dir: Path | None = None):
        self.scenario = scenario
        self.history = self._load_history(cumulative_dir)

    def assign(self, seed: int | None = None) -> ScenarioAssignment:
        """Select a valid assignment, avoiding recent repeats."""
        # 1. Filter suspects to can_be_guilty=True
        # 2. Exclude last N guilty suspects from history (N = min(3, len(suspects)-1))
        # 3. Weighted random selection from remaining suspects
        # 4. Pick motive from suspect's valid motives (avoid last-used for this suspect)
        # 5. Pick method from suspect's valid methods
        # 6. Pick opportunity from suspect's valid opportunities
        # 7. Pick atmosphere variant (avoid last-used)
        # 8. Return ScenarioAssignment

    def _load_history(self, cumulative_dir: Path | None) -> list[dict]:
        """Read session_archive.jsonl for prior assignments."""
```

### GameState Integration

```python
# In GameState:
scenario_assignment: ScenarioAssignment | None = Field(default=None, exclude=True)
# exclude=True prevents it from appearing in model_dump() sent to agents
# The orchestrator accesses it directly when building scenario context
```

### Patterns to Follow

- **Seed parameter** for deterministic testing — same pattern as stat generation in character builder
- **Weighted random** — suspects who haven't been guilty recently get higher weight, not excluded entirely (ensures no suspect is permanently skipped)
- **History window** — configurable N for repeat avoidance (default 3), falls back to unrestricted if all suspects exhausted

### What NOT to Touch

- ClueGraph activation (56-4) — the assignment engine picks the killer, the clue graph story activates evidence
- NPC prompts (56-3) — the assignment engine stores the result, prompt injection is a separate story
- Pacing clock (56-5) — assignment happens before the turn loop starts

## Scope Boundaries

**In scope:**
- `AssignmentEngine` class with `assign()` method
- `ScenarioAssignment` Pydantic model
- History loading from `cumulative/session_archive.jsonl`
- Repeat avoidance logic
- `scenario_assignment` field on GameState (confidential)
- Orchestrator calls `assign()` on scenario init
- Tests: deterministic assignment with seed, repeat avoidance, edge cases (all suspects used)

**Out of scope:**
- Clue graph activation (56-4)
- NPC prompt injection (56-3)
- Session archive writing (56-6)
- Atmosphere effects on narrator tone (handled by context builder in 56-3/56-5)

## AC Context

### AC-1: Assignment produces valid combinations

**What:** `AssignmentEngine.assign()` returns a `ScenarioAssignment` where the motive is in the selected suspect's valid motives, method is in their valid methods, and opportunity is in their valid opportunities.

**Verify:** Generate 100 assignments with different seeds, assert all fields are valid combinations.

### AC-2: Repeat avoidance works

**What:** If the last 3 sessions had suspects A, B, C as guilty, the next assignment avoids A, B, C (if other suspects are available).

**Verify:** Load history with 3 prior sessions, generate assignment, assert guilty suspect is not in the last-3 set. Edge case: if all suspects are in last-N, fallback to unrestricted selection.

### AC-3: Assignment is confidential

**What:** `GameState.scenario_assignment` is excluded from `model_dump()` and never appears in any agent context unless explicitly injected by the scenario context builder.

**Verify:** Dump GameState to dict, assert `scenario_assignment` key is absent. Serialize to JSON, assert field is absent.

### AC-4: Atmosphere variant selected

**What:** Assignment includes an atmosphere variant ID. Atmosphere mood baseline and NPC mood overrides are populated from the selected variant.

**Verify:** Assignment contains valid atmosphere_variant_id. NPC mood overrides dict is populated for NPCs that have overrides in the selected atmosphere variant.
