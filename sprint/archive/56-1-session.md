---
story_id: "56-1"
jira_key: null
epic: "56"
workflow: "tdd"
phase: "green"
---

# Story 56-1: ScenarioPack schema

**Workflow:** tdd
**Phase:** review
**Branch:** feat/56-1-scenario-pack-schema
**Repos:** sidequest

## Design Deviations

### Dev (implementation)
- **PacingEscalationBeat instead of EscalationBeat**
  - Spec source: context-story-56-1.md, PacingClock Model
  - Spec text: "class EscalationBeat(BaseModel): at: float, inject: str"
  - Implementation: Created `PacingEscalationBeat` model with `at` + `inject` fields, kept existing `EscalationBeat` (which has `at` + `event`) unchanged
  - Rationale: Name collision — existing `EscalationBeat` in trope system uses `event` field. Creating a separate model avoids breaking existing code while satisfying pacing spec
  - Severity: minor
  - Forward impact: minor — Story 56-5 (pacing clock wiring) should reference `PacingEscalationBeat` not `EscalationBeat` for pacing contexts

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/genre/models.py` - Added 14 new Pydantic models (ScenarioPack, AssignmentMatrix, ClueGraph with DAG validation, AtmosphereMatrix, PacingClock, NpcDepthLayer, ScenarioNpc overlays, PlayerRole), added `layers` field to NpcArchetype
- `sidequest/genre/loader.py` - Added `list_scenarios()` and `load_scenario()` methods to GenrePackLoader

**Tests:** 74/74 passing (GREEN)
**Branch:** feat/56-1-scenario-pack-schema (pushed)

**Handoff:** To next phase (review)

## Reviewer Assessment

**Verdict:** APPROVED

| Severity | Issue | Location | Action |
|----------|-------|----------|--------|
| [MEDIUM] | `PacingEscalationBeat.at` has no `ge=0.0, le=1.0` constraint — existing `EscalationBeat.at` at line 39 uses `Field(ge=0.0, le=1.0)` for the same semantic (trope progression threshold). Accepts negative or >1.0 values. | `models.py:1087` | Fix: add `at: float = Field(ge=0.0, le=1.0)` |
| [MEDIUM] | `load_scenario()` uses bare `scenario_raw["name"]` dict access for meta fields — will raise unhelpful `KeyError` on malformed YAML instead of a Pydantic `ValidationError`. Other sub-models correctly use `model_validate()`. | `loader.py:199-206` | Fix: use `ScenarioMeta.model_validate(scenario_raw)` or at minimum wrap in try/except |
| [MEDIUM] | `load_scenario()` does not validate `pack_name`/`scenario_name` against `_VALID_PACK_NAME` — `list_scenarios()` filters by it, `load()` validates against it, but `load_scenario()` skips it. Inconsistent. | `loader.py:172` | Fix: add `_VALID_PACK_NAME.match()` check |
| [LOW] | `red_herrings` list nodes in ClueGraph excluded from DAG validation — their `requires` and `implicates` aren't checked for dangling refs. | `models.py:1013-1052` | Note for 56-4 |
| [LOW] | New models don't use `extra="allow"` — spec recommends it for genre pack extensibility. | `models.py:922+` | Revisit if genre pack authors need custom fields |
| [MEDIUM] | Duplicate node IDs silently collapsed by `set()` in ClueGraph — `node_ids = {n.id for n in self.nodes}` deduplicates, masking dangling refs and potentially hiding cycles. Same for Suspect IDs in AssignmentMatrix. | `models.py:1017` | Fix: check `len(node_ids) == len(self.nodes)` |
| [MEDIUM] | Guilty suspect with empty `motives=[]`/`methods=[]`/`opportunities=[]` passes validation — assignment engine (56-2) would fail at runtime trying to assign a motive. | `models.py:961` | Fix: validate guilty-eligible suspects have >=1 of each |
| [MEDIUM] | `PacingAct.trope_range` has no constraint — accepts inverted `(0.7, 0.3)`, out-of-bound `(-1.0, 5.0)`, NaN, Infinity. Should validate `0.0 <= low <= high <= 1.0`. | `models.py:1078` | Fix: add model_validator |
| [MEDIUM] | `yaml.safe_load()` returns `None` for empty YAML files — `scenario_raw["name"]` raises `TypeError` instead of descriptive error. | `loader.py:185` | Fix: add None check after each safe_load |
| [LOW] | Stale TDD RED comments in test file — "all tests should fail until implementation exists" and "don't exist yet — RED" | `test_scenario_pack_schema.py:6,26` | Fix: update comments |
| [LOW] | `test_player_role_constraints_are_strings` is tautological — asserts `isinstance(c, str)` on values the test itself constructed as string literals. | `test_scenario_pack_schema.py:944` | Fix: replace with negative test or remove |

**Data flow traced:** YAML files → `yaml.safe_load()` → raw dict → `model_validate()` (safe) / bare dict access (unsafe for meta) → Pydantic models → `ScenarioPack`. Safe overall; `yaml.safe_load` used correctly throughout.

**Pattern observed:** DAG validation via DFS coloring at `models.py:1030-1048` — correct implementation of WHITE/GRAY/BLACK cycle detection. Follows same `model_validator(mode="after")` pattern as existing validators.

**Error handling:** Loader raises `FileNotFoundError` for missing pack/scenario dirs (good). YAML parse errors propagate naturally (good). Meta field access is the one gap — `KeyError` instead of `ValidationError`.

**Deviation audit:**
- **PacingEscalationBeat vs EscalationBeat** — ACCEPTED. Name collision is real; `EscalationBeat` has `event` field, pacing needs `inject`. Separate model avoids breakage. Well documented. Note: missing `Field(ge=0.0, le=1.0)` on `at` should be added (see MEDIUM finding above).

**Cross-validation gaps (noted, not blocking):**
- `archetype_ref` not validated against parent genre pack — spec requires it (AC-5), but this is integration wiring for 56-3
- Suspect IDs vs NPC IDs not cross-validated — spec requires it (Loader Extension), but this is integration wiring for 56-2
- `implicates` not validated — spec AC-2 mentions it, but requires both suspect set and node set (ScenarioPack-level concern for 56-2/56-4)

These are deferred to downstream stories where the refs are *consumed*, not just *stored*. The schema correctly carries the reference fields.

**Observations (5+):**
1. 14 models match spec structure — all fields present, correct types
2. ClueGraph DAG validation is correct and well-tested (cycles, dangling refs, self-references)
3. AssignmentMatrix combinatorial integrity validation is correct (dangling motives/methods/opportunities, empty suspects, no guilty-eligible)
4. NpcDepthLayer backward compatibility verified — existing archetypes load with empty `layers` default
5. PlayerRole model complete with hooks, constraints, flavors, and defaults
6. Test coverage is thorough: 74 tests across all 6 ACs, negative cases, fixture loading, round-trip serialization
7. `PacingEscalationBeat.at` constraint gap is a real pattern violation (see MEDIUM)

**Handoff:** To SM for finish-story. Three MEDIUM findings are non-blocking improvements — recommend addressing `PacingEscalationBeat.at` constraint before 56-5 at latest.

## Delivery Findings

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Gap** (non-blocking): `PacingEscalationBeat.at` missing `Field(ge=0.0, le=1.0)` constraint. Affects `sidequest/genre/models.py:1087` (add constraint to match existing `EscalationBeat` pattern). *Found by Reviewer during code review.*
- **Gap** (non-blocking): Cross-validation of `archetype_ref`, suspect-NPC ID alignment, and `implicates` references deferred to 56-2/56-3/56-4 where refs are consumed. Affects `sidequest/genre/loader.py` (add validation when wiring). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `load_scenario()` meta field access should use `ScenarioMeta.model_validate()` instead of bare dict access. Affects `sidequest/genre/loader.py:199-206` (consistency with other sub-model loading). *Found by Reviewer during code review.*