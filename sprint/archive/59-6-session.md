---
story_id: "59-6"
jira_key: "none"
epic: "59"
workflow: "tdd"
---
# Story 59-6: Boarding and inter-vehicle action

## Story Details
- **ID:** 59-6
- **Jira Key:** none (personal project)
- **Workflow:** tdd
- **Epic:** 59 - Cinematic Chase Engine
- **Points:** 3
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-25T02:15:04Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T22:10:00Z | 2026-03-25T02:08:41Z | 3h 58m |
| red | 2026-03-25T02:08:41Z | 2026-03-25T02:12:28Z | 3m 47s |
| green | 2026-03-25T02:12:28Z | - | - |

## Story Context

**Epic 59: Cinematic Chase Engine**
First-class chase system with beat engine, multi-actor crews, rig-as-armor damage model, terrain escalation, and attrition narrative. Genre-agnostic foundation with Road Warrior as proving ground.

**Story 59-6: Boarding and inter-vehicle action**
Implement narrative mechanics for mid-chase boarding sequences where characters transition between vehicles. Must support:
- Boarding decision points in chase flow
- Risk assessment narratives during inter-vehicle action
- Crew member assignment changes mid-chase
- Cinematic narration of boarding attempts and outcomes

**Definition of Done:**
- Boarding mechanics integrated into chase beat system
- Test coverage for success/failure paths
- Cinematic narrator renders boarding attempts with appropriate drama weight
- Handles multi-actor boarding sequences

**Acceptance Criteria:**
1. Chase beat engine accepts "boarding_attempt" beat type
2. Narrator renders boarding sequences with risk-appropriate pacing hints
3. Crew state updates reflect successful/failed boarding transitions
4. Multi-actor scenarios support simultaneous or sequential boarding

## Delivery Findings

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Sm Assessment

**Setup Complete:** Yes
**Session File:** .session/59-6-session.md
**Branch:** feat/59-6-boarding-action
**Workflow:** tdd (phased)
**Handoff:** To TEA (Igor) for RED phase

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core boarding mechanic with difficulty scaling, outcome resolution, crew transfers, and narrator integration

**Test Files:**
- `tests/game/test_boarding_action.py` - 63 tests across 13 classes

**Tests Written:** 63 tests covering 4 ACs
- AC-1 (Boarding beat type): TestBoardingObjective (2), TestBoardingOutcome (2), TestBoardingAttempt (6), TestBoardingDifficulty (9), TestResolveBoardingAttempt (10), TestBoardingResult (5), TestChaseBeatBoardingType (2)
- AC-2 (Narrator renders boarding): TestBoardingNarratorCue (6), TestFormatBoardingContext (6)
- AC-3 (Crew state updates): TestCrewStateOnBoarding (5)
- AC-4 (Multi-actor boarding): TestMultiActorBoarding (4)
- Integration + Edge: TestBoardingChaseIntegration (6), TestEdgeCases (5)

**Status:** RED (failing — ModuleNotFoundError, implementation module does not exist)
**Commit:** 5890d81

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/chase_boarding.py` - New module: BoardingObjective, BoardingOutcome, BoardingAttempt, BoardingDifficulty, BoardingResult, boarding_difficulty_for_separation(), resolve_boarding_attempt(), boarding_narrator_cue(), format_boarding_context()

**Tests:** 69/69 passing (GREEN)
**Regression:** 669/669 game tests passing
**Branch:** feat/59-6-boarding-action (pushed)

**Handoff:** To next phase

## Design Deviations

### TEA (test design)
- **Separate `chase_boarding.py` module:** Tests import from `sidequest.game.chase_boarding`. Boarding is a self-contained action system (attempt model, difficulty scaling, outcome resolution, narrator cues) that overlays onto the chase. Follows chase_crew.py/chase_modes.py/chase_rig.py pattern.
- **`force_outcome` parameter on resolve_boarding_attempt:** Tests use `force_outcome=BoardingOutcome.SUCCESS` etc. to deterministically test narrative and crew-transfer behavior per outcome. Without this, tests would be non-deterministic. Spec doesn't mention this but it's essential for testability.
- **BoardingDifficulty as frozen dataclass:** Static computation result, not mutable state. Has base_difficulty (numeric) and description (narrative) fields.
- **Crew transfer signaling, not application:** BoardingResult has `crew_transfer: bool`, `transfer_from`, `transfer_to` fields that SIGNAL what should happen. The orchestrator applies the actual crew roster change. Follows resolve_crew_beat pattern (compute result, caller applies).
- **Boarding during RESOLUTION is invalid:** Tests assert ValueError when attempting to board during RESOLUTION phase. The chase is winding down — boarding is an ESCALATION/CLIMAX action.
- **Boarding from wrecked rig is invalid:** Tests assert ValueError when rig_hp=0. Can't leap from a wreck.
- **control_change field on BoardingResult:** Successful HIJACK sets `control_change=True` to signal the rig has changed hands. This is a flag, not the actual state mutation.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Reviewer (audit)
- **Separate `chase_boarding.py` module:** ACCEPTED. Self-contained overlay, consistent with chase_crew.py/chase_modes.py/chase_rig.py pattern.
- **`force_outcome` parameter:** ACCEPTED. Essential for deterministic testing of random-roll logic. Well-precedented pattern.
- **BoardingDifficulty as frozen dataclass:** ACCEPTED. Follows ModeConfig, RigProfile pattern established in 59-4/59-5.
- **Crew transfer signaling, not application:** ACCEPTED. Pure function pattern consistent with resolve_crew_beat, apply_mode_transition.
- **Boarding during RESOLUTION is invalid:** ACCEPTED. Correct domain constraint — boarding is escalation, not wind-down.
- **Boarding from wrecked rig is invalid:** ACCEPTED. Reasonable guard. Note: boarding with rig=None (no rig at all) IS allowed — this may need revisiting when orchestrator is wired.
- **control_change field:** ACCEPTED. Signal flag, not state mutation. Consistent with crew_transfer pattern.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** BoardingAttempt (actor_id validated, from_side validated) → resolve_boarding_attempt (phase guard, wreck guard, difficulty lookup, roll/force_outcome) → BoardingResult (signals only, no state mutation) → format_boarding_context (boundary markers). Safe: pure function, no side effects, validated inputs.

**Pattern observed:** Pure function + signal result (not state mutation) at `chase_boarding.py:267-349`. Consistent with resolve_crew_beat (59-3), apply_mode_transition (59-4), apply_rig_damage (59-5). force_outcome parameter for testability follows established pattern.

**Error handling:** Phase guard at `chase_boarding.py:278-279` (ValueError for RESOLUTION). Wreck guard at `chase_boarding.py:282-283` (ValueError for rig_hp=0). Both tested. from_side validated via field_validator at `chase_boarding.py:59-63`.

**Observations:**

| Severity | Issue | Location | Notes |
|----------|-------|----------|-------|
| [MEDIUM] | Dead code branch in nested ternary — ESCAPE branch gives same value as HIJACK/SABOTAGE. `if obj != ESCAPE else opposite` always yields `opposite`. Can simplify to `transfer_to = from_side if RESCUE else opposite`. | `chase_boarding.py:305-311` | Not a logic bug (behavior is defensible), but dead code suggests developer confusion. |
| [MEDIUM] | Test gap — test_escape_transfers_actor_off_enemy_rig only checks `crew_transfer is True`, does NOT verify `transfer_to` direction. Escape semantics are ambiguous without this assertion. | `test_boarding_action.py:630-642` | Add `assert result.transfer_to == "quarry"` (or from_side, depending on intended semantics) to disambiguate. |
| [MEDIUM] | Boarding with rig=None proceeds silently — wreck guard only fires when rig exists AND hp=0. Can "hijack" a non-existent rig and get `control_change=True`. | `chase_boarding.py:282-283` | May need guard when orchestrator is wired. Low risk while boarding is standalone. |
| [LOW] | `_OPPOSITE_SIDE.get()` fallback to "quarry" is dead code — from_side is validated on BoardingAttempt construction. Use direct dict access `_OPPOSITE_SIDE[attempt.from_side]` for fail-loud. | `chase_boarding.py:299` | Non-blocking cosmetic. |
| [LOW] | Negative separation accepted — `boarding_difficulty_for_separation(-1)` returns difficulty 1. Unlikely in practice but no guard. | `chase_boarding.py:100-103` | Non-blocking edge case. |

**Lang-review checklist:** 13/13 pass (7 applicable, 6 N/A for this module type)
- silent-exceptions: PASS (no try/except)
- mutable-defaults: PASS (no mutable defaults)
- type-annotations: PASS (all public functions annotated)
- logging: N/A (game logic, no logging)
- path-handling: N/A
- test-quality: PASS (specific value assertions throughout; ESCAPE transfer_to gap noted above)
- resource-leaks: N/A
- unsafe-deserialization: N/A
- async-pitfalls: N/A
- import-hygiene: PASS (no star imports, no circular imports, __all__ absent but consistent with all chase modules)
- input-validation: PASS (actor_id blank check, from_side value check)
- dependency-hygiene: N/A (no new deps)
- fix-regressions: N/A (first review)

**Subagents:** 4 spawned (preflight, edge-hunter, silent-failure-hunter, simplifier). Findings incorporated above.

**Handoff:** To SM for finish-story

### Reviewer (code review)
- **Improvement** (non-blocking): Dead code branch in nested ternary at `chase_boarding.py:305-311` — simplify to `transfer_to = from_side if RESCUE else opposite`. *Found by Reviewer during code review.*
- **Gap** (non-blocking): Test `test_escape_transfers_actor_off_enemy_rig` at `test_boarding_action.py:630-642` doesn't verify `transfer_to` direction. Add explicit assertion to disambiguate escape semantics. *Found by Reviewer during code review.*
- **Gap** (non-blocking): Boarding with `rig=None` allows hijack with `control_change=True` on a non-existent rig. Guard when orchestrator is wired. *Found by Reviewer during code review.*