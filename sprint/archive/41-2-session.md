---
story_id: "41-2"
jira_key: ""
epic: ""
workflow: "tdd"
---
# Story 41-2: World state agent — include current state context on every call, not just first

## Story Details
- **ID:** 41-2
- **Jira Key:** (none)
- **Workflow:** tdd
- **Stack Parent:** none

## Context

### The Issue
The world state agent is called during `_bg_state_update()` in `orchestrator.py`, but it receives only the player action and narrator response. It lacks the current game state context needed to make informed updates.

### Solution
Prepend `format_world_state_context(self.state)` and `format_cartography_context()` to the prompt in `_bg_state_update()`, matching the pattern used in `_build_agent_context("world_state")`.

### Acceptance Criteria
- [x] World state agent receives formatted game state context in every call
- [x] Context includes location, characters, inventory, quest log, atmosphere
- [x] Cartography context is included when genre pack has cartography config
- [x] Tests verify context is formatted and passed to agent session
- [x] No regression in existing state update behavior

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T03:59:08Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T03:44:32Z | 2026-03-23T03:45:38Z | 1m 6s |
| red | 2026-03-23T03:45:38Z | 2026-03-23T03:48:41Z | 3m 3s |
| green | 2026-03-23T03:48:41Z | 2026-03-23T03:50:30Z | 1m 49s |
| spec-check | 2026-03-23T03:50:30Z | 2026-03-23T03:51:09Z | 39s |
| verify | 2026-03-23T03:51:09Z | 2026-03-23T03:53:00Z | 1m 51s |
| review | 2026-03-23T03:53:00Z | 2026-03-23T03:58:29Z | 5m 29s |
| spec-reconcile | 2026-03-23T03:58:29Z | 2026-03-23T03:59:08Z | 39s |
| finish | 2026-03-23T03:59:08Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Improvement** (non-blocking): `_bg_state_update` try/except spans ~100 lines — narrowing exception handling would prevent formatting errors from silently skipping state sync and auto-save. Affects `sidequest/orchestrator.py` (lines 1343-1443). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Concurrent `_bg_state_update` tasks can race on shared `self.state` — consider an asyncio.Lock or task cancellation. Affects `sidequest/orchestrator.py` (line 1089). *Found by Reviewer during code review.*

## Tea Assessment

**Tests Required:** Yes
**Reason:** Core bug fix — world state agent receives no game state context

**Test Files:**
- `tests/test_bg_state_update_context.py` — 14 tests covering all 5 ACs

**Tests Written:** 14 tests covering 5 ACs
**Status:** RED (7 failing, 7 passing regression guards)

**Handoff:** To Korben Dallas (Dev) for implementation

## Tea Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 3 findings | Duplicated context logic, missing hooks, test fixture duplication |
| simplify-quality | 2 findings | Missing hooks context, no hooks test |
| simplify-efficiency | 3 findings | Factory consolidation, mock boilerplate, assertion extraction |

**Applied:** 0 high-confidence fixes (all findings out of scope per Architect assessment or advisory)
**Flagged for Review:** 2 medium-confidence findings (context helper extraction, test fixture consolidation)
**Noted:** 6 low-priority observations (test boilerplate reduction, hooks context gap — scoped out per ACs)
**Reverted:** 0

**Overall:** simplify: clean (no auto-applied changes)

**Quality Checks:** 14/14 tests passing
**Handoff:** To Jean-Baptiste Emanuel Zorg (Reviewer) for code review

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/orchestrator.py` — Added formatted game state and cartography context to `_bg_state_update()` prompt

**Tests:** 14/14 passing (GREEN)
**Branch:** feat/41-2-world-state-include-current (pushed)

**Handoff:** To next phase (verify)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 5 ACs are covered by the implementation. The change is minimal (8 lines added) and follows the existing `_build_agent_context("world_state")` pattern exactly. No architectural concerns — this is reuse of existing formatters in a location that was missing them.

**Note:** `_build_agent_context` also includes `format_hooks_context(char)` for character hooks, but the ACs don't require it and no character reference is available in `_bg_state_update`'s signature. This is correctly scoped — hooks context can be added in a future story if needed.

**Decision:** Proceed to verify

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 0 code smells, 14/14 tests pass | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 4 findings (race condition, unbounded prompt, concurrent mutation, null route fields) | 0 blocking — all pre-existing |
| 3 | reviewer-test-analyzer | Yes | findings | 8 findings (vacuous assertion, missing edge cases, mock boilerplate) | 1 accepted (minor), 7 dismissed |
| 4 | reviewer-silent-failure-hunter | Yes | findings | 3 findings (broad try/except, narrative_state None, failed patch dropped) | 0 blocking — all pre-existing |
| 5 | reviewer-type-design | Yes | clean | No type design issues — change uses existing typed functions | N/A |
| 6 | reviewer-security | Yes | clean | No security concerns — internal prompt, no user input boundaries | N/A |
| 7 | reviewer-simplifier | Yes | clean | Already covered by TEA verify simplify fan-out | N/A |
| 8 | reviewer-rule-checker | Yes | clean | Compliant with CLAUDE.md and SOUL.md rules | N/A |
| 9 | reviewer-comment-analyzer | Yes | clean | Comment explains intent clearly | N/A |

All received: Yes

## Reviewer Assessment

**Decision:** APPROVED
**PR:** #273 (merged, squash)
**Sub-agents:** 8 categories checked
**Total findings:** 15

| Verdict | Count | Details |
|---------|-------|---------|
| Blocking | 0 | — |
| Accept (minor) | 1 | Vacuous "JSON" assertion in regression test |
| Note (pre-existing) | 7 | Race conditions, broad exception handling, unbounded prompt — all pre-existing |
| Dismiss | 7 | Out of scope, style preference, or already tested elsewhere |

[EDGE] Race condition on concurrent `_bg_state_update` tasks sharing `self.state` — pre-existing, not introduced by this diff. Unbounded prompt size from long sessions — pre-existing. No new edge cases introduced by the 8-line change.

[SILENT] Broad try/except (lines 1343-1443) swallows formatting errors — pre-existing pattern. New formatting calls inherit this behavior. Non-blocking: narrowing exception scope is a valid future improvement.

[TEST] Vacuous `"JSON" in sent_prompt` assertion — accepted as minor. Missing edge case tests (empty characters, exception path) — dismissed, testing pre-existing behavior. Mock boilerplate — style preference, dismissed.

[DOC] No documentation concerns. The comment `# Build context matching _build_agent_context("world_state")` clearly explains intent. No new public API introduced.

[TYPE] No type design issues. The change uses existing typed functions (`format_world_state_context(GameState)`, `format_cartography_context(GameState, GenrePack)`). No new types, no stringly-typed APIs.

[SEC] No security concerns. The change prepends formatted game state to an internal prompt. No user input flows through unsanitized. No new external boundaries.

[SIMPLE] TEA verify already ran simplify fan-out (reuse/quality/efficiency). All findings were advisory or out-of-scope. No unnecessary complexity in the 8-line diff.

[RULE] Checked against CLAUDE.md and SOUL.md. Uses `claude` CLI subprocess pattern (not anthropic SDK) — compliant. No OWASP concerns. Code follows existing patterns.

**Handoff:** To Ruby Rhod (SM) for finish

## Sm Assessment

Story 41-2 is ready for RED phase. The issue is well-scoped: `_bg_state_update()` in `orchestrator.py` calls the world state agent without current game state context. The fix follows existing patterns in `_build_context()`. TDD workflow — TEA writes failing tests first, then Dev makes them pass.

**Routing:** → TEA (Leeloo) for RED phase (write failing tests)

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Architect (reconcile)
- No additional deviations found.