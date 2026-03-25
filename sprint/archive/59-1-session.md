---
story_id: "59-1"
jira_key: null
epic: "59"
epic_title: "Cinematic Chase Engine"
workflow: "tdd"
---
# Story 59-1: Chase beat engine — narrative sequence with decision points

## Story Details
- **ID:** 59-1
- **Epic:** 59 (Cinematic Chase Engine)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-25T00:54:25Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-25T00:34:04Z | 2026-03-25T00:36:13Z | 2m 9s |
| red | 2026-03-25T00:36:13Z | 2026-03-25T00:41:21Z | 5m 8s |
| green | 2026-03-25T00:41:21Z | 2026-03-25T00:48:31Z | 7m 10s |
| spec-check | 2026-03-25T00:48:31Z | 2026-03-25T00:49:00Z | 29s |
| review | 2026-03-25T00:49:00Z | 2026-03-25T00:54:25Z | 5m 25s |
| finish | 2026-03-25T00:54:25Z | - | - |

## Delivery Findings

### TEA (test design)
No upstream findings

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Improvement** (non-blocking): Validation asymmetry between ChasePatch and ChaseState — ChasePatch validates drama_weight range and allows negative separation, while ChaseState does the opposite. Affects `sidequest/game/chase.py` (align validators between Patch and State models when apply_chase_patch is implemented). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Missing state invariant — in_chase=True with outcome set is logically contradictory but accepted. Affects `sidequest/game/chase.py` (add model_validator to enforce mutual exclusion). *Found by Reviewer during code review.*

## Sm Assessment

**Setup Complete:** Yes
**Session File:** .session/59-1-session.md
**Branch:** feat/59-1-chase-beat-engine
**Workflow:** tdd (phased)
**Handoff:** To TEA (Igor) for RED phase — write failing tests for chase beat engine

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core game logic — chase state, patch validation, decision points

**Test Files:**
- `tests/game/test_chase_beat_engine.py` - 55 tests across 14 test classes

**Tests Written:** 55 tests aligned with Architect's pattern assessment:
- ChasePhase/ChaseOutcome/ChaseEvent enums (str-valued for JSON serialization)
- **ChaseState** (Pydantic BaseModel, sibling to CombatState on GameState) — in_chase, pursuer, quarry, separation, phase, beat_number, outcome, drama_weight, beats, terrain_tags, active_decision
- **ChaseBeat** (follows EscalationBeat pattern: at/event/stakes + chase_events + separation_delta)
- **DecisionPoint/DecisionOption** (NOVEL: player choices gate progression, carry separation_delta + risk tag)
- **ChasePatch** (like CombatPatch: extra="forbid", all fields optional, carries beat + decision)
- **validate_chase_patch()** (strips markdown fences, parses JSON, rejects unknown fields)
- **GameState integration** (chase field exists, defaults inactive, can be set)
- **Full chase sequence** via patches (5-patch sequence: opening → decision → escalation → climax → resolution)
- Edge cases (blank names, mutable defaults, type annotations, drama_weight range validation)

**Status:** RED (failing — ModuleNotFoundError: No module named 'sidequest.game.chase')

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/chase.py` - New module: ChasePhase, ChaseOutcome, ChaseEvent enums; ChaseBeat, DecisionOption, DecisionPoint models; ChaseState, ChasePatch models; validate_chase_patch function
- `sidequest/game/state.py` - Added chase: ChaseState field to GameState

**Tests:** 74/74 passing (GREEN)
**Branch:** feat/59-1-chase-beat-engine (pushed)

**Handoff:** To next phase (review)

## Design Deviations

### TEA (test design)
- **No standalone ChaseBeatEngine class:** Architect says to reuse existing patterns — ChaseState on GameState, ChasePatch for agent output. Tests follow this guidance.
- **ChaseBeat follows EscalationBeat:** Uses `at: float (0-1)`, `event: str`, `stakes: str` — same shape as genre model EscalationBeat. Extended with `chase_events` and `separation_delta`.
- **DecisionPoint requires >= 2 options:** A decision with 0 or 1 options isn't a real choice. Tests enforce minimum 2.
- **Decision option risk tag:** Optional `risk: str` on DecisionOption for narrator flavor ("high", "low"). Not mechanically enforced.
- **Separation is integer-based:** Simplest model. Player choice deltas are integers. Dev owns the exact event-to-delta mapping.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- **No standalone ChaseBeatEngine class:** Architect guidance to reuse CombatState/CombatPatch pattern. Code follows this exactly. → ✓ ACCEPTED by Reviewer: correct pattern reuse
- **ChaseBeat follows EscalationBeat:** Uses at/event/stakes shape, extended with chase_events and separation_delta. → ✓ ACCEPTED by Reviewer: clean extension of existing pattern
- **DecisionPoint requires >= 2 options:** Model validator enforces this at chase.py:84. → ✓ ACCEPTED by Reviewer: agrees with author reasoning — a single option is not a choice
- **Decision option risk tag:** Optional str, not mechanically enforced. → ✓ ACCEPTED by Reviewer: appropriate for narrator flavor; mechanical enforcement would over-constrain LLM output
- **Separation is integer-based:** Simple model, matches the domain well. → ✓ ACCEPTED by Reviewer: agrees with author reasoning

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 11 | confirmed 2, dismissed 6, deferred 3 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 2 | dismissed 2 |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Yes | findings | 7 | confirmed 1, dismissed 4, deferred 2 |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (4 returned, 5 disabled via settings)
**Total findings:** 3 confirmed, 12 dismissed (with rationale), 5 deferred

### Subagent Finding Decisions

**Edge-hunter findings:**
1. **ChaseState.drama_weight no range validation** (high confidence) → **CONFIRMED [EDGE]** — ChasePatch validates 0-1 at line 167 but ChaseState at line 121 accepts any float. Asymmetric validation means direct construction bypasses the guard. Severity: [MEDIUM] — consistent with CombatState which also lacks this validation, but should be fixed.
2. **ChasePatch.separation no non-negative validation** (high confidence) → **CONFIRMED [EDGE]** — ChasePatch at line 156 accepts separation=-5 while ChaseState at line 126 rejects it. Patch validation should catch this early. Severity: [MEDIUM] — error surfaces later at application time rather than validation time.
3. **pursuer == quarry not checked** (medium) → Dismissed: creative scenario (shapeshifter chasing itself, time loop) is plausible in a narrative game. Not a data integrity concern.
4. **Whitespace-only pursuer stored when not in_chase** (medium) → Deferred: edge case only matters when apply_chase_patch is implemented (future story). The model_validator catches it when in_chase transitions to True.
5. **JSON array error message unclear** (low) → Dismissed: "Expected dict, got list" is clear enough. LLM retry loops use the error type, not message text.
6. **Multi-fence regex** (low) → Dismissed: matches CombatPatch pattern exactly (combat.py:45). Consistent behavior.
7. **No upper bound on separation** (medium) → Dismissed: narrative integer with no mechanical maximum. LLM-generated values are contextual. Adding an arbitrary cap (100) would be over-engineering.
8. **beat_number no non-negative validation** (medium) → Deferred: minor, consistent with CombatState.round_number which also has no validation. Low risk.
9. **DecisionOption.label not stripped** (low) → Dismissed: whitespace preservation is standard Pydantic behavior. Stripping would be an opinionated choice.
10. **terrain_tags no per-element validation** (medium) → Deferred: consistent with existing list[str] fields throughout the codebase. Over-constraining LLM output.
11. **outcome + in_chase contradiction** (medium) → **CONFIRMED [EDGE]** — no invariant prevents `in_chase=True, outcome=CAUGHT`. Logically contradictory state. Severity: [MEDIUM] — should have a model_validator, but downstream code doesn't exist yet to be confused by it.

**Silent-failure-hunter findings:**
1. **Empty patch {} succeeds** (medium) → Dismissed: CombatPatch also accepts {} — this is the established pattern. Partial patches are intentional; an empty patch is a valid no-op. Caller decides whether to check.
2. **ChaseBeat.stakes defaults to ""** (low) → Dismissed: matches EscalationBeat pattern where stakes can be omitted for minor beats. Not every narrative moment has stakes text.

**Simplifier findings:**
1. **separation validator redundant with Field(ge=0)** (high) → **CONFIRMED [SIMPLE]** — inconsistent within the same file: ChaseBeat.at uses Field(ge=0.0, le=1.0) at line 92, but separation uses a 5-line manual validator for the same thing. Severity: [LOW] — style inconsistency, not a bug.
2. **drama_weight_in_range redundant** (high) → Dismissed: the Optional[float] + None handling is slightly more nuanced than Field() for Optional types. The explicit validator is clearer about intent.
3. **Enum tests are gold-plating** (high) → Dismissed: these tests serve as documentation of the contract for future story implementers. The test file is TEA's domain; these are inexpensive and harmless.
4. **Type annotation tests** (high) → Dismissed: lang-review rule #3 requires boundary annotations. Tests enforce this mechanically. Cost is near-zero.
5. **Duplicate mutable defaults test** (high) → Deferred: genuine duplication (lines 236 and 712). Should delete one. Non-blocking.
6. **ChasePatch field tests test Pydantic** (medium) → Dismissed: they document the patch contract. The integration test exercises them through validate_chase_patch, but individual field tests catch regressions in field definitions.
7. **Duplicate markdown fence tests** (medium) → Deferred: two tests for essentially the same regex path. Could parametrize. Non-blocking.

### Rule Compliance

**Python lang-review checklist applied to changed files:**

**#1 Silent exception swallowing:** No try/except in chase.py except validate_chase_patch which re-raises with `from exc`. COMPLIANT.

**#2 Mutable default arguments:** All list fields use Pydantic's default factory pattern (e.g., `beats: list[ChaseBeat] = []`). Pydantic handles this correctly — each instance gets a fresh list. Tests at lines 236 and 712 verify this. COMPLIANT.

**#3 Type annotation gaps at boundaries:** validate_chase_patch has full annotations: `raw: str | dict | Any` → `ChasePatch` (chase.py:178). All model fields have type annotations. All validators have return type annotations. COMPLIANT.

**#4 Logging:** Module does not import logging. No error paths require logging — all errors raise exceptions. COMPLIANT (N/A).

**#5 Path handling:** No file path operations. COMPLIANT (N/A).

**#6 Test quality:** No `assert True`, no bare `assert result`, no mock.patch usage, no skipped tests, all tests have specific assertions. COMPLIANT.

**#7 Resource leaks:** No file/network/database resources opened. COMPLIANT (N/A).

**#8 Unsafe deserialization:** json.loads on LLM output at chase.py:189. The input is validated through ChasePatch(extra="forbid") which rejects unknown fields. No pickle/eval/exec. COMPLIANT.

**#9 Async/await pitfalls:** No async code. COMPLIANT (N/A).

**#10 Import hygiene:** No star imports. Import from chase in state.py is direct. No circular dependency (chase.py imports only stdlib + pydantic, state.py imports chase). No `__all__` — internal module, exempt per rule. COMPLIANT.

**#11 Security input validation:** validate_chase_patch validates LLM output (not user input). Pydantic extra="forbid" rejects unknown fields. No SQL/HTML/file path handling. COMPLIANT.

**#12 Dependency hygiene:** No new dependencies added. COMPLIANT (N/A).

### Devil's Advocate

Let me argue this code is broken.

**The validation asymmetry is a time bomb.** ChasePatch validates drama_weight to [0, 1] but ChaseState doesn't. ChasePatch allows negative separation but ChaseState doesn't. When someone writes `apply_chase_patch` in a future story, they'll face a choice: validate in the patch (already partially done), validate in the state (already partially done), or validate in the application function (duplicating both). The inconsistency means the next developer will have to reason about which layer catches what. With CombatState/CombatPatch, the asymmetry exists too — but combat has been in production and the asymmetry hasn't bitten because `apply_combat_patch` does its own validation. So the precedent exists, but that doesn't make it right. The question is whether to fix the pattern here or accept the existing technical debt.

**The `in_chase=True, outcome=CAUGHT` contradiction could corrupt game state.** If the orchestrator applies patches sequentially (set outcome, then set in_chase=False), there's a window where the state is logically contradictory. If the game saves during that window, or if the narrator reads state between patches, it sees a chase that's simultaneously active and resolved. The CombatState doesn't have this problem because it has no "outcome" field — combat just flips `in_combat` to False. The chase system introduced a new concept (outcome) without the corresponding invariant.

**What would a confused LLM do?** An LLM generating ChasePatch could: (a) set separation to -10 (passes patch validation, fails state application — late error with a confusing traceback), (b) set drama_weight to 5.0 on the state directly (no validation), (c) create a state with outcome=ESCAPE but in_chase=True (accepted silently). These are exactly the kind of LLM hallucinations that validation is supposed to catch early.

**What would a malicious user do?** This is a local game — no external attack surface. The LLM is the "untrusted input" and it's already gated by validate_chase_patch with extra="forbid". The risk surface is low.

**Does the devil's advocate change anything?** The validation asymmetry findings are real but MEDIUM severity — they're consistent with existing patterns and the application code doesn't exist yet. I don't see anything that rises to CRITICAL or HIGH from this analysis. The code does what the story asks it to do: define models and validation. The wiring is for future stories.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** LLM JSON string → validate_chase_patch() strips markdown fences → json.loads() → ChasePatch(**dict) with extra="forbid" → validated ChasePatch returned. Safe because: fences stripped with anchored regex (consistent with combat.py), unknown fields rejected by Pydantic, JSON parse errors propagated with chain.

**Pattern observed:** [VERIFIED] Follows CombatState/CombatPatch pattern exactly — chase.py:111 mirrors state.py:101 structure, chase.py:148 mirrors combat.py:26 structure, chase.py:178 mirrors combat.py:42 structure. Complies with Architect's "reuse existing patterns" guidance from design deviations.

**Error handling:** [VERIFIED] validate_chase_patch at chase.py:178-196: empty string raises ValueError (line 187), bad JSON raises ValueError with chain (line 191), non-dict raises TypeError (line 194), unknown fields rejected by extra="forbid" (line 151). All error paths tested in TestValidateChasePatch.

**Wiring:** [VERIFIED] GameState.chase field at state.py:134 is accessible, defaults to inactive ChaseState(). Import at state.py:17 is direct, no circular dependency.

**Observations:**
1. [VERIFIED] All 74 tests pass, ruff clean — evidence: preflight subagent report
2. [EDGE] ChasePatch.separation accepts negative values (chase.py:156) while ChaseState rejects them (chase.py:126) — asymmetric validation. [MEDIUM]
3. [EDGE] ChaseState.drama_weight has no range validation (chase.py:121) while ChasePatch validates 0-1 (chase.py:167) — asymmetric validation. [MEDIUM]
4. [EDGE] No invariant prevents in_chase=True with outcome set (chase.py:111-124) — logically contradictory state accepted. [MEDIUM]
5. [SIMPLE] separation_must_be_non_negative validator (chase.py:126-131) duplicates what Field(ge=0) does, inconsistent with ChaseBeat.at which uses Field(ge=0.0, le=1.0) at line 92. [LOW]
6. [VERIFIED] Mutable defaults are safe — Pydantic handles list field defaults correctly. Tests verify independence at lines 236 and 712.
7. [VERIFIED] DecisionPoint minimum 2 options enforced by model_validator at chase.py:83-86. Tests verify at line 568-572.
8. [VERIFIED] Blank name rejection: pursuer/quarry checked in model_validator at chase.py:134-140 when in_chase=True. Event/label/prompt checked by field validators. Tests cover all paths.
9. [SILENT] No swallowed errors found — all error paths raise, json errors chained properly.
10. [DOC] Module docstring at chase.py:1-8 accurately describes purpose and pattern. No stale documentation.

**No Critical or High issues.** Three MEDIUM findings are real but non-blocking: they're consistent with existing CombatState/CombatPatch patterns and the application code (where these would matter) is in future stories.

**Handoff:** To SM (Captain Carrot) for finish-story