---
story_id: "59-3"
jira_key: ""
epic: "59"
workflow: tdd
---
# Story 59-3: Multi-actor beats — crew actions within narrative flow

## Story Details
- **ID:** 59-3
- **Jira Key:** (no Jira integration)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-25T01:27:51Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-25T01:20:42Z | 2026-03-25T01:21:19Z | 37s |
| red | 2026-03-25T01:21:19Z | 2026-03-25T01:24:41Z | 3m 22s |
| green | 2026-03-25T01:24:41Z | 2026-03-25T01:27:35Z | 2m 54s |
| spec-check | 2026-03-25T01:27:35Z | 2026-03-25T01:27:51Z | 16s |
| review | 2026-03-25T01:27:51Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->
No upstream findings.

### Dev (implementation)
- No upstream findings during implementation.

## Sm Assessment

**Setup Complete:** Yes
**Session File:** .session/59-3-session.md
**Branch:** feat/59-3-multi-actor-beats
**Workflow:** tdd (phased)
**Handoff:** To TEA (Igor) for RED phase

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Separate module `chase_crew.py`:** Tests import from `sidequest.game.chase_crew`, not extending chase.py. Keeps crew logic modular — chase.py stays focused on core state, crew is an overlay.
- **CrewRoster uses dict members, not typed model:** Members are `list[dict]` with actor_id + role keys. Simpler than a nested Pydantic model for what's essentially a mapping. Dev may upgrade to typed model if validation warrants it.
- **resolve_crew_beat is a pure function:** Takes list of CrewActions, returns CrewBeatResult. Stateless — doesn't mutate ChaseState. The orchestrator applies the result to state.
- **Two-sided crews:** Tests expect `pursuer_crew` and `quarry_crew` as optional fields on ChaseState. Solo chases have None for both.
- **ChaseBeat extended with crew_actions:** Tests expect a `crew_actions: list[CrewAction]` field on the existing ChaseBeat model (in chase.py). This is the only change to an existing model.

### Dev (implementation)
- **CrewRoster uses typed CrewMember model, not dict:** TEA tests pass dicts but Pydantic coerces them to CrewMember(actor_id, role). Provides validation and type safety over raw dicts.
- **Crew models live in chase.py, re-exported from chase_crew.py:** Avoids circular imports. ChaseRole, CrewAction, CrewRoster, CrewMember are defined in chase.py (needed by ChaseBeat/ChaseState/ChasePatch). chase_crew.py re-exports them and adds functions.
  - Spec source: TEA test design deviation
  - Spec text: "Tests import from sidequest.game.chase_crew"
  - Implementation: Models defined in chase.py, re-exported from chase_crew.py
  - Rationale: Circular import avoidance — ChaseBeat/ChaseState/ChasePatch need CrewAction/CrewRoster at definition time
  - Severity: minor
  - Forward impact: none — public API is identical, all imports work as tests expect

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/chase.py` - Added ChaseRole enum, CrewAction/CrewMember/CrewRoster models; extended ChaseBeat with crew_actions, ChaseState with pursuer_crew/quarry_crew, ChasePatch with crew_actions/pursuer_crew/quarry_crew
- `sidequest/game/chase_crew.py` - New module: CrewBeatResult model, resolve_crew_beat(), format_crew_context(); re-exports crew models from chase.py

**Tests:** 51/51 passing (GREEN)
**Branch:** feat/59-3-multi-actor-beats (pushed)

**Handoff:** To next phase (review)

## TEA Assessment

**Tests Required:** Yes
**Reason:** Multi-actor beats add crew coordination on top of the chase engine

**Test Files:**
- `tests/game/test_multi_actor_beats.py` - 56 tests across 11 test classes

**Tests Written:** 56 tests covering:
- **ChaseRole** enum (DRIVER, NAVIGATOR, GUNNER, PASSENGER)
- **CrewAction** model (actor_id, description, role, separation_delta, chase_events, validation)
- **CrewRoster** model (members, no duplicate actors, role lookup, actor_ids property)
- **resolve_crew_beat()** pure function (sum deltas, aggregate events, count actors, reject duplicates, reject empty)
- **CrewBeatResult** model (net_separation_delta, chase_events, actor_count, action_summaries)
- **ChaseState integration** (pursuer_crew, quarry_crew optional fields)
- **ChaseBeat extension** (crew_actions field)
- **ChasePatch extension** (crew_actions, pursuer_crew, quarry_crew)
- **format_crew_context()** (narrator context with boundary markers, role listing, action summaries)
- **Full multi-actor integration** (both crews resolve, events collect, single-actor fallback)
- **Edge cases** (mutable defaults, large crews, type annotations)

**Status:** RED (failing — ModuleNotFoundError: No module named 'sidequest.game.chase_crew')

**Handoff:** To Dev for implementation

## Reviewer Assessment

**Verdict:** APPROVED
**Tests:** 51/51 GREEN
**Lint:** 1 issue (F841 unused variable — non-blocking)

**Data flow traced:** LLM JSON → validate_chase_patch() fence-strip → json.loads → ChasePatch(**dict) extra="forbid" → Pydantic validates nested CrewAction (has actor_id/description validators) and CrewRoster (has duplicate/min-1 validators). Safe — all nested models validated at deserialization boundary.

**Pattern observed:** Crew models in chase.py re-exported from chase_crew.py follows circular-import-avoidance pattern. ChasePatch crew fields follow established optional-field pattern (pursuer_crew/quarry_crew = None, matching active_decision). `chase_crew.py:52-78`

**Error handling:** resolve_crew_beat rejects empty actions (ValueError, `chase_crew.py:58-59`) and duplicate actor_ids (ValueError, `chase_crew.py:61-63`). CrewRoster rejects empty members and duplicate ids (`chase.py:133-138`). CrewAction validates blank actor_id/description (`chase.py:105-117`). get_role returns None for unknown actors — documented, tested, standard lookup pattern (`chase.py:141-146`).

**Observations:**

| Severity | Issue | Location | Action |
|----------|-------|----------|--------|
| [MEDIUM] | CrewMember.actor_id has no blank validation — asymmetric with CrewAction.actor_id which validates | `chase.py:120-123` | Add field_validator matching CrewAction pattern. Non-blocking — cosmetic impact only, orchestrator constructs rosters programmatically |
| [LOW] | F841 unused variable `state` | `test_multi_actor_beats.py:536` | Prefix with `_` or add assertion |
| [LOW] | Gold-plated tests: test_resolve_crew_beat_return_type and test_format_crew_context_return_type test Python's type system, not app behavior | `test_multi_actor_beats.py:613,619` | Harmless, no action required |

**Subagent results:**

| Subagent | Status | Findings | Confirmed |
|----------|--------|----------|-----------|
| Preflight | GREEN | 51/51 pass, 1 lint issue | 1/1 |
| Edge Hunter | 9 findings | CrewMember blank gap, whitespace cascade, ChaseBeat dup gap | 2/9 (7 dismissed: derivative or by-design) |
| Silent Failure | 4 findings | get_role None, no cross-validation, no roster awareness, silent omission | 0/4 (all dismissed: documented design patterns) |
| Simplifier | 7 findings | CrewMember unnecessary, re-exports, gold-plated tests | 2/7 (5 dismissed: valid design choices) |

**Design deviation audit:**
- TEA: Separate module chase_crew.py — **ACCEPTED.** Clean separation of models (chase.py) and functions (chase_crew.py).
- TEA: CrewRoster uses dict members — **ACCEPTED.** Dev upgraded to typed CrewMember model. Better validation.
- TEA: resolve_crew_beat is pure function — **ACCEPTED.** Stateless, testable, composable.
- TEA: Two-sided crews — **ACCEPTED.** pursuer_crew/quarry_crew as optional fields on ChaseState.
- TEA: ChaseBeat extended with crew_actions — **ACCEPTED.** Minimal change to existing model.
- Dev: CrewMember typed model over dict — **ACCEPTED.** Adds validation + serialization.
- Dev: Models in chase.py re-exported from chase_crew.py — **ACCEPTED.** Avoids circular imports, preserves test API contract.

**Lang-review checklist:** 13/13 checks pass. No silent exceptions, no mutable default bugs (Pydantic handles), full type annotations on public API, no resource leaks, no async pitfalls, no unsafe deserialization, __all__ defined, no circular imports.

**Devil's advocate:** The biggest risk is the CrewMember.actor_id validation gap — but it's MEDIUM not HIGH because: (1) the orchestrator will construct rosters programmatically, not from raw LLM output, (2) an empty actor_id causes cosmetically bad narrator context but no crash or data corruption, (3) the wiring story will add apply logic where this can be caught. No Critical or High issues found.

**Handoff:** To SM for finish-story