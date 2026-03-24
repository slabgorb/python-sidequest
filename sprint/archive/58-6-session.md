---
story_id: "58-6"
jira_key: null
epic: "58"
workflow: "tdd"
---
# Story 58-6: Extract ScenarioInitializer — _init_scenario as standalone service, lazy on first scenario session

## Story Details
- **ID:** 58-6
- **Epic:** 58 (Orchestrator Decomposition)
- **Workflow:** tdd
- **Stack Parent:** none (independent extraction story)
- **Context:** sprint/context/context-story-58-6.md

## Workflow Tracking

**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-24T15:45:34Z 11:25 UTC
**Round-Trip Count:** 1

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Gap** (non-blocking): Test mocks use `genre_pack.name` directly, but real `GenrePack` has `meta.name`. Affects `tests/test_scenario_initializer.py` (test helper `_make_genre_pack()` should return a more realistic mock or the fallback should be restored). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Unused imports left in `sidequest/orchestrator.py` after extraction — 16 dead imports. Affects `sidequest/orchestrator.py` (run `ruff check --fix`). *Found by Reviewer during code review.*

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- **Dropped `genre_slug` fallback:** Spec (context-story-58-6.md) says "Move entire _init_scenario() logic here." Original code had `pack_name = getattr(self.genre_pack, "name", None) or self.state.genre_slug`. Initializer drops the fallback. Not documented by Dev. Severity: H — production regression.

## Dev Assessment (Rework)

**Implementation Complete:** Yes
**Rework Fixes:**
1. Restored `genre_slug` fallback in `initializer.py:66` — `pack_name = getattr(..., "name", None) or state.genre_slug`
2. Auto-fixed 15 unused imports in `orchestrator.py` via `ruff check --fix`
3. Committed `tests/test_scenario_initializer.py` to branch
4. Added `Any` type justification comments per review checklist #3

**Files Changed:**
- `sidequest/scenario/initializer.py` - ScenarioInitializer with restored fallback + type comments
- `sidequest/orchestrator.py` - Delegate _init_scenario(), cleaned unused imports
- `tests/test_scenario_initializer.py` - 29 tests (now committed)

**Tests:** 29/29 passing (GREEN), 7869/7869 full suite (no regressions, 8+11 pre-existing)
**Branch:** feat/58-6-extract-scenario-initializer (pushed)

**Handoff:** To review (round 2)

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 3 | confirmed 3 |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned with findings, 8 disabled via settings)
**Total findings:** 5 confirmed, 0 dismissed, 1 deferred

## Reviewer Assessment

**Verdict:** REJECTED

### Observations

1. [HIGH] Dropped `genre_slug` fallback — behavioral regression at `sidequest/scenario/initializer.py:66`. Original Orchestrator code had `pack_name = getattr(self.genre_pack, "name", None) or self.state.genre_slug`. The initializer drops the `or self.state.genre_slug` fallback. Since `GenrePack` has no `.name` attribute (it's `meta.name`), `getattr` returns `None` in production, and the fallback was the *only working path*. Tests pass because mocks set `.name` directly, masking this regression.

2. [MEDIUM] 16 unused imports in `sidequest/orchestrator.py` — extraction moved logic to `initializer.py` but left behind the old imports (`GenrePackLoader`, `AssignmentEngine`, `ClueGraphActivator`, `PacingClockRuntime`, `NpcPromptBuilder`, `DepthTracker`, `NpcActionEvaluator`, `BeliefState`, `Suspicion`). Lint failure. [PREFLIGHT]

3. [MEDIUM] Untracked test file — `tests/test_scenario_initializer.py` is not committed to the branch. The branch only contains changes to `sidequest/orchestrator.py` and `sidequest/scenario/initializer.py`. [PREFLIGHT]

4. [VERIFIED] Clean extraction — `initializer.py` logic matches `_init_scenario()` exactly (line-by-line comparison), with the exception of the dropped fallback in observation #1. Evidence: `initializer.py:71-158` mirrors `orchestrator.py:937-1016` (original).

5. [VERIFIED] No Orchestrator import in initializer — `initializer.py` imports only from `sidequest.genre`, `sidequest.scenario`, and `sidequest.game`. No circular dependency. Compliant with AC3 (standalone via DI). Evidence: `initializer.py:15-22`.

6. [VERIFIED] Backward-compat attribute mirroring — `orchestrator.py:940-949` copies all 8 attributes from initializer back to Orchestrator. Reference sharing is safe because downstream only reads (confirmed: `_npc_beliefs` only passed to constructors at lines 504, not mutated). Evidence: grep for `self._npc_beliefs[` returns 0 matches.

7. [VERIFIED] Error handler is faithful copy — `initializer.py:155-158` only clears `_scenario_pack` and `_scenario_assignment` on failure, same as original `orchestrator.py:1012-1015`. Partial cleanup is a pre-existing concern, not introduced by this PR. Rules checked: python-review-checklist #1 (silent exception swallowing) — the `except Exception` logs at error level with exc_info, so it's not silent.

8. [LOW] `Any` type annotations without justification comments at `initializer.py:41,42,53` — `genre_pack: Any`, `state: Any`, `scenario_assignment: Any`. Python review checklist #3 says `Any` is acceptable only with a comment explaining why. [RULE]

### Rule Compliance

**Python review checklist scan of changed files:**

| # | Rule | Status | Detail |
|---|------|--------|--------|
| 1 | Silent exception swallowing | PASS | `except Exception` at initializer.py:155 logs at `error` level with `exc_info=True` |
| 2 | Mutable default arguments | PASS | No mutable defaults in function signatures |
| 3 | Type annotation gaps | FINDING | `Any` used without comment at initializer.py:41,42,53 |
| 4 | Logging coverage | PASS | All error/warning paths have appropriate logging |
| 5 | Path handling | PASS | Uses `pathlib.Path` throughout |
| 6 | Test quality | N/A | Test file not in diff (untracked) |
| 7 | Resource leaks | PASS | No file/connection opens |
| 8 | Unsafe deserialization | PASS | No pickle/eval/unsafe yaml |
| 9 | Async/await pitfalls | PASS | `init()` is async, no blocking calls inside |
| 10 | Import hygiene | FINDING | 16 unused imports left in orchestrator.py after extraction |
| 11 | Security | PASS | No user input handling in this module |
| 12 | Dependency hygiene | PASS | No new dependencies |
| 13 | Fix-introduced regressions | N/A | No fix commits |

### Data Flow Trace

`Orchestrator.bind_genre()` → `_init_scenario()` → creates `ScenarioInitializer(genre_pack, state, scenario_name, save_dir)` → `init()` → `GenrePackLoader().load_scenario(pack_name, scenario_name)` → loads YAML from disk. The `pack_name` is derived from `genre_pack.name` (which is `None` on real `GenrePack` objects since the attribute is `meta.name`). **This path is broken in production.**

### Devil's Advocate

This code looks clean because it's a near-verbatim extraction. But that's exactly the trap. The tests all pass because they were written against the *extracted* interface with mocks that conveniently provide `.name` directly on the genre pack. Nobody tested with a real `GenrePack` object.

In production, `Orchestrator.bind_genre()` passes `self.genre_pack` which is a full `GenrePack` Pydantic model. That model has `meta.name`, not `name`. The `getattr(self._genre_pack, "name", None)` will return `None`. The original code had `or self.state.genre_slug` as a fallback — and that fallback was the *actual mechanism* by which scenarios loaded in production. Dropping it means scenarios will silently fail to initialize. Every bottle episode session will quietly skip scenario setup with a warning log that nobody monitors during gameplay.

The silent failure is worse than a crash. A crash would tell you something's wrong. A warning log during a game session means the players sit down, start a murder mystery scenario, and... nothing happens. No suspects assigned, no clues placed, no pacing clock. The narrator has no scenario context. The game proceeds as a regular session with no scenario mechanics.

Could there also be a GenrePack with `extra="allow"` that gets a `.name` set dynamically? Possible but unreliable — you can't depend on extra fields being populated. The only safe path is using `meta.name` or restoring the `genre_slug` fallback.

The unused imports are a straight lint failure that `ruff --fix` resolves in seconds. The untracked test file is an oversight in the commit. But the fallback regression is the real problem — it's a functional bug that tests don't catch.

### Severity Summary

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [HIGH] | Dropped `genre_slug` fallback — scenario init silently no-ops in production | `initializer.py:66` | Restore fallback: `pack_name = getattr(self._genre_pack, "name", None) or (getattr(self._state, "genre_slug", None) if self._state else None)` |
| [MEDIUM] | 16 unused imports after extraction | `orchestrator.py` | Run `ruff check --fix sidequest/orchestrator.py` |
| [MEDIUM] | Test file not committed to branch | `tests/test_scenario_initializer.py` | `git add tests/test_scenario_initializer.py && git commit` |
| [LOW] | `Any` types without justification comments | `initializer.py:41,42,53` | Add `# type: Any — accepts GenrePack or mock for DI` comments |

[EDGE] Dropped fallback found by manual diff analysis.
[SILENT] Partial error cleanup is pre-existing, not new.
[TEST] Test mocks mask the real GenrePack interface.
[DOC] Module docstring is adequate.
[TYPE] `Any` annotations need comments per rule #3.
[SEC] No security concerns — internal module, no user input.
[SIMPLE] Clean extraction, no over-engineering.
[RULE] Rule #3 (type annotations) and #10 (import hygiene) findings.

**Handoff:** Back to Dev for fixes