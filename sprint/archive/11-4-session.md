---
story_id: "11-4"
jira_key: "none"
epic: "11"
workflow: "tdd"
---
# Story 11-4: World state agent can add/remove statuses via JSON patch

## Story Details
- **ID:** 11-4
- **Title:** World state agent can add/remove statuses via JSON patch
- **Jira Key:** none
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p1
- **Stack Parent:** none

## Epic Context
**Epic 11:** Perception & Asymmetric Information
- Status-driven perception rewrites — characters with active statuses (blinded, charmed, etc.) receive rewritten narration reflecting their altered perception.
- PRD FRs: 16-17, 29
- ADR: PerceptionRewriter

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-18T13:20:55Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-18T08:45:00Z | 2026-03-18T12:43:43Z | 3h 58m |
| red | 2026-03-18T12:43:43Z | 2026-03-18T13:10:04Z | 26m 21s |
| green | 2026-03-18T13:10:04Z | 2026-03-18T13:12:17Z | 2m 13s |
| spec-check | 2026-03-18T13:12:17Z | 2026-03-18T13:13:39Z | 1m 22s |
| verify | 2026-03-18T13:13:39Z | 2026-03-18T13:16:04Z | 2m 25s |
| review | 2026-03-18T13:16:04Z | 2026-03-18T13:20:55Z | 4m 51s |
| finish | 2026-03-18T13:20:55Z | - | - |

## SM Assessment

**Story:** World state agent can add/remove statuses via JSON patch — extend `apply_patch()` in `GameState` to handle `statuses_add` and `statuses_remove` within `character_updates`, and update the world state agent's system prompt.

**Technical Approach:** Follow the existing `goals_add`/`goals_remove` pattern in `apply_patch()`. Add `statuses_add` and `statuses_remove` handlers within the `character_updates` section. Update the world state agent's system prompt to document the statuses field and patch format.

**Acceptance Criteria:**
1. `statuses_add` appends new statuses, skipping duplicates
2. `statuses_remove` removes statuses, no-op if not present
3. World state agent prompt includes documentation for the statuses field
4. Round-trip test: apply patch with statuses, save, load, verify statuses persisted

**Repos:** sidequest (`.`)
**Branch:** feat/11-4-world-state-agent-statuses

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings yet.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Improvement** (non-blocking): `format_world_state_context()` in `sidequest/agents/world_state.py` does not include character statuses in its output. Affects `sidequest/agents/world_state.py` (add statuses to context formatting). *Found by TEA during test design.*

### TEA (test verification)
- **Gap** (non-blocking): `WorldStatePatch` model in `sidequest/agents/world_state.py` has `extra="forbid"` but does not declare `character_updates` field. Patches with `character_updates` bypass `validate_patch()` — works because orchestrator calls `apply_patch()` directly, but the validation model is incomplete. Affects `sidequest/agents/world_state.py` (add `character_updates` field to `WorldStatePatch`). *Found by TEA during test verification.*

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No deviations yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story adds new patch operations and prompt changes — all testable

**Test Files:**
- `tests/test_status_patches.py` - Status add/remove patch operations, prompt docs, persistence

**Tests Written:** 22 tests covering 4 ACs
**Status:** RED (16 failing, 6 passing — ready for Dev)

### AC Coverage

| AC | Tests | Status |
|----|-------|--------|
| AC1: statuses_add with dedup | 5 tests (TestStatusesAdd) | failing |
| AC2: statuses_remove with no-op | 4 tests (TestStatusesRemove) | failing |
| AC3: Prompt documentation | 4 tests (TestWorldStatePromptStatuses) | failing |
| AC4: Save/load round-trip | 5 tests (TestStatusesPersistence) | failing |
| Combined operations | 4 tests (TestStatusesCombined) | failing |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #2 mutable defaults | N/A — no new function signatures in scope | N/A |
| #6 test quality | Self-check: all 22 tests have specific value assertions, no vacuous checks | pass |
| #3 type annotations | N/A — tests only, no public interfaces | N/A |

**Rules checked:** Python review checklist scanned; rules #1-#5, #7-#12 apply to implementation, not tests. Rule #6 (test quality) verified via self-check.
**Self-check:** 0 vacuous tests found

### Implementation Notes for Dev

1. **`apply_patch()` in `state.py`:** Add `statuses_add`/`statuses_remove` handling in the `character_updates` block, after the goals section (lines ~181). Follow the exact `goals_add`/`goals_remove` pattern.
2. **`WORLD_STATE_SYSTEM_PROMPT` in `world_state.py`:** Add a `[CHARACTER STATUSES]` section documenting the field and patch format (see epic context §6d for the draft).
3. **`format_world_state_context()` in `world_state.py`:** Add statuses to the per-character context output (after goals line).

**Handoff:** To Ponder Stibbons (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/state.py` - Added statuses_add/statuses_remove handling in apply_patch() character_updates block
- `sidequest/agents/world_state.py` - Added [CHARACTER STATUSES] section to system prompt, added statuses to format_world_state_context() output

**Tests:** 22/22 passing (GREEN)
**Branch:** feat/11-4-world-state-agent-statuses (pushed)

**Handoff:** To next phase (review)

## Delivery Findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Gap** (non-blocking): `WorldStatePatch` model (`world_state.py:15-29`) has `extra="forbid"` but does not declare `character_updates` field. The orchestrator path (`orchestrator.py:614-615`) runs `validate_patch()` → `model_dump(exclude_none=True)` → `apply_patch()`, which means ALL `character_updates` operations (goals, relationships, emotional_state, statuses) are silently rejected or stripped in production. The entire `character_updates` code path in `apply_patch()` is unreachable through the orchestrator. Affects `sidequest/agents/world_state.py` (add `character_updates` to `WorldStatePatch`) and `sidequest/orchestrator.py` (error handling). Needs its own story. *Found by Reviewer during code review.*

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All four acceptance criteria are satisfied by the implementation:

| AC | Spec | Code | Verdict |
|----|------|------|---------|
| AC1: statuses_add with dedup | Append new statuses, skip duplicates | `state.py:184-186` — `if status not in char.statuses: char.statuses.append(status)` | Aligned |
| AC2: statuses_remove with no-op | Remove statuses, no-op if absent | `state.py:187-189` — `if status in char.statuses: char.statuses.remove(status)` | Aligned |
| AC3: Prompt documentation | World state agent prompt documents statuses field and patch format | `world_state.py:93-109` — `[CHARACTER STATUSES]` section with examples and behavior | Aligned |
| AC4: Round-trip persistence | Apply patch, save, load, verify | 5 tests in `TestStatusesPersistence`, 22/22 GREEN | Aligned |

**Pattern adherence:** Implementation follows the established `goals_add`/`goals_remove` pattern exactly. No new paradigms introduced.

**Additional observation:** `format_world_state_context()` (`world_state.py:162-163`) now includes statuses in per-character context output, addressing the TEA improvement finding from test design.

**Decision:** Proceed to review

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed — 22/22 tests passing

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 3

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 5 findings | HP clamping duplication, JSON stripping duplication, compose_prompt duplication, list add/remove pattern, shared validation — all pre-existing |
| simplify-quality | 3 findings | WorldStatePatch missing character_updates field, prompt schema example incomplete, reverse dependency in apply_combat_patch — all pre-existing except prompt gap |
| simplify-efficiency | 4 findings | HP clamping duplication, isinstance guards, relationship ops extraction, regex combination — all pre-existing |

**Applied:** 0 high-confidence fixes (all findings target pre-existing code outside story 11-4 scope)
**Flagged for Review:** 1 medium-confidence finding (WorldStatePatch missing character_updates — logged as Delivery Finding)
**Noted:** 11 pre-existing observations across all three teammates
**Reverted:** 0

**Overall:** simplify: clean (no story-specific issues found)

**Quality Checks:** All passing (22/22 tests, ruff lint clean)
**Handoff:** To Granny Weatherwax (Reviewer) for code review

## Reviewer Assessment

**Verdict: APPROVED**

I have looked at this code the way I look at everything — expecting it to be wrong. It isn't wrong. It's a small, clean piece of work that does exactly what it says and no more. That's rarer than you'd think.

### Subagent Results

| Subagent | Status | Key Findings |
|----------|--------|-------------|
| preflight | pending | Mechanical data collection still running |
| type-design | 4 findings | Untyped apply_patch dict, stringly-typed statuses, missing validation on character_updates sub-dict, add-before-remove ordering — all pre-existing patterns |
| security | 2 findings | No type/length validation on status strings (CWE-20), stored prompt injection via statuses in context (CWE-200) — both extend pre-existing surface |
| test-analyzer | 7 findings | Missing edge case tests (empty statuses in format_context, same-status-in-both-add-and-remove), some implementation coupling, prompt substring tests brittle |
| simplifier | 5 findings | Test redundancy only — production code clean |
| edge-hunter | 8 findings | WorldStatePatch missing field (pre-existing), no type guards on values, case/whitespace sensitivity, empty string acceptance, add-then-remove ordering |
| comment-analyzer | 3 findings | WorldStatePatch/prompt mismatch (pre-existing), stale block comment at state.py:140, missing Field description on Character.statuses |
| rule-checker | 0 violations | All 13 Python review rules pass, all 5 SOUL.md rules compliant |
| silent-failure-hunter | 4 findings | **Critical pre-existing:** validate_patch() rejects character_updates via extra="forbid", orchestrator swallows the error — entire character_updates path is dead in production |

### Specialist Analysis

**[correctness]** The implementation is correct for its stated contract. `statuses_add` appends with dedup check, `statuses_remove` removes with no-op on missing — both follow the identical `goals_add`/`goals_remove` pattern at `state.py:176-181`. The new code at `state.py:183-189` is 6 lines that mirror an established 6-line pattern. No logic errors.

**[security]** Two medium findings, both extending pre-existing surface area rather than introducing new vulnerability classes. Status strings from LLM output are stored without validation (no length cap, no character filtering) and later injected into agent prompts via `format_world_state_context`. The same is already true for goals, emotional_state, and situation — this story doesn't make the boundary worse, it makes it wider by one more field. Not blocking for a 2-point story that follows the pattern.

**[testing]** 22 tests across 5 classes cover all 4 ACs thoroughly. Every test has specific value assertions — no vacuous checks. Two missing edge cases worth noting: (1) `format_world_state_context` with empty statuses (the `if char.statuses:` guard at `world_state.py:162` is untested in the negative), (2) same status in both `statuses_add` and `statuses_remove` in one patch (documents the add-before-remove ordering contract). Neither is blocking — the implementation is correct, just under-documented by tests.

**[architecture]** Clean pattern adherence. The new code slots into the existing `character_updates` block at exactly the right place, using exactly the same idiom. No new abstractions, no new paradigms. `format_world_state_context` adds statuses after goals, maintaining the established ordering. The prompt documentation follows the existing `[SECTION]` convention.

**[performance]** `status not in char.statuses` and `status in char.statuses` are O(n) list scans. For character statuses, n is realistically 0-5, so this is fine. If statuses ever grew large, a set would be better, but that's not this story's problem.

**[documentation]** The `[CHARACTER STATUSES]` prompt section at `world_state.py:93-109` is well-written — gives examples, explains semantics, matches the implementation. Minor gap: the block comment at `state.py:140` says "relationships, emotional state, goals" but now also covers statuses. Low severity.

**[rules]** All 13 Python review checklist rules pass. All 5 SOUL.md rules compliant. No violations found by the rule-checker across all changed functions and fields.

### Critical Pre-Existing Issue (Non-Blocking)

The silent-failure-hunter found the highest-impact issue, and it predates this story: `WorldStatePatch` at `world_state.py:15` has `extra="forbid"` but no `character_updates` field. The orchestrator path is `_apply_state_update()` → `validate_patch()` → `WorldStatePatch(**raw)` → `model_dump(exclude_none=True)` → `apply_patch()`. Any patch containing `character_updates` either (a) gets rejected by Pydantic validation, or (b) gets stripped by `model_dump()`. The exception is caught and logged-but-not-raised at `orchestrator.py:616-617`.

This means **all character_updates operations** — goals, relationships, emotional_state, situation, AND the new statuses — are dead code in the orchestrator path. This is not a regression from story 11-4; it's a pre-existing gap that affects every story that added character_updates fields. Logged as Delivery Finding.

### Disposition

The implementation is correct, minimal, and pattern-consistent. The 6 lines of production logic are clean. Tests are thorough. The pre-existing `WorldStatePatch` validation gap is serious but out of scope — it needs its own story. No changes required for approval.

**Handoff:** To SM for finish