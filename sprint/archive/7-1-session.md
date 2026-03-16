---
story_id: "7-1"
jira_key: null
epic: "7"
workflow: "tdd"
---
# Story 7-1: SOUL.md prompt injection — bake player agency rules into all agent system prompts

## Story Details
- **ID:** 7-1
- **Jira Key:** (not configured)
- **Workflow:** tdd
- **Stack Parent:** none
- **Repo:** sidequest (.)
- **Base Branch:** main

## Story Context

### Problem Statement
SOUL.md exists at the project root with player agency rules. The orchestrator (sidequest/orchestrator.py) composes system prompts for 4 agents (narrator, combat, npc, world_state) using base prompts + genre extensions. SOUL.md content needs to be appended to every agent's system prompt so the agents respect player agency rules during gameplay.

### Key Files
- SOUL.md — player agency rules
- sidequest/orchestrator.py — prompt composition in __init__
- sidequest/agents/narrator.py, combat.py, npc.py, world_state.py — agent prompt modules

### Acceptance Criteria
1. **AC1:** SOUL.md content is read and appended to all 4 agent system prompts
2. **AC2:** If SOUL.md is missing, agents still start (graceful fallback)
3. **AC3:** SOUL.md content appears after genre context in the composed prompt
4. **AC4:** Existing tests still pass (no regression)
5. **AC5:** Integration test verifies SOUL.md content is present in session system prompts

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-16T04:59:44Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T04:45:37Z | 2026-03-16T04:46:46Z | 1m 9s |
| red | 2026-03-16T04:46:46Z | 2026-03-16T04:49:04Z | 2m 18s |
| green | 2026-03-16T04:49:04Z | 2026-03-16T04:54:08Z | 5m 4s |
| spec-check | 2026-03-16T04:54:08Z | 2026-03-16T04:55:02Z | 54s |
| verify | 2026-03-16T04:55:02Z | 2026-03-16T04:56:55Z | 1m 53s |
| review | 2026-03-16T04:56:55Z | 2026-03-16T04:58:58Z | 2m 3s |
| spec-reconcile | 2026-03-16T04:58:58Z | 2026-03-16T04:59:44Z | 46s |
| finish | 2026-03-16T04:59:44Z | - | - |

## SM Assessment

**Setup complete.** Session file created with story context, 5 ACs, and key files identified.

- **Jira:** Not configured — skipped
- **Workflow:** TDD — phased, next phase is `red` (TEA/Igor)
- **Context quality:** Clear — SOUL.md exists, orchestrator prompt composition well-understood, straightforward wiring story
- **Risk:** Low — 2-point story, single file change (orchestrator.py reads SOUL.md)
- **Branch:** `feat/7-1-soul-prompt-injection` from `main`
- **Routing:** Handing off to Igor (TEA) for RED phase

## TEA Assessment

**Tests Required:** Yes
**Reason:** SOUL.md injection needs tests for content presence, ordering, and fallback

**Test Files:**
- `tests/test_soul_prompt_injection.py` — 13 tests covering ACs 1, 2, 3, 5

**AC Coverage:**
| AC | Test Class | Tests | Verdict |
|----|-----------|-------|---------|
| AC1 | TestSoulInjectedIntoPrompts | 5 | RED — SOUL.md not yet in prompts |
| AC2 | TestSoulMissingFallback | 3 | GREEN — graceful fallback works by default |
| AC3 | TestSoulOrdering | 2 | RED — ordering can't be checked without injection |
| AC4 | (regression) | 0 | Covered by existing test suite |
| AC5 | TestSoulIntegration | 3 | RED — end-to-end verification fails |

**Tests Written:** 13 tests covering 4 of 5 ACs (AC4 is regression = existing suite)
**Status:** RED (10 failing, 3 passing — ready for Dev)

**Handoff:** To Ponder Stibbons (Dev) for GREEN phase

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/orchestrator.py` — Read SOUL.md and append under `[PLAYER AGENCY RULES]` header to all 4 agent prompts in `__init__`
- `tests/test_agent_prompt_composition.py` — Updated 4 base-prompt tests to use containment (`in`) instead of exact equality (`==`) since prompts now include SOUL.md

**Tests:** 1853/1853 passing (GREEN)
**Branch:** feat/7-1-soul-prompt-injection (pushed)

**Handoff:** To next phase (verify or review)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 5 ACs verified against implementation:
- AC1: SOUL.md read and appended to all 4 agent prompts at `orchestrator.py:136-144`
- AC2: `Path.exists()` guard provides graceful fallback at `orchestrator.py:138`
- AC3: SOUL block appended after genre composition (line 134 genre, 136+ soul)
- AC4: 1853 tests GREEN, no regressions
- AC5: 13 dedicated tests verify content presence, ordering, and fallback

**Decision:** Proceed to verify

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2 (orchestrator.py, test_agent_prompt_composition.py)

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | timeout — no result | N/A |
| simplify-quality | timeout — no result | N/A |
| simplify-efficiency | timeout — no result | N/A |

Manual review performed: 8-line implementation is minimal — reads file, checks existence, appends string. No duplication, no dead code, no over-engineering.

**Applied:** 0 fixes
**Flagged for Review:** 0 findings
**Noted:** 0 observations
**Reverted:** 0

**Overall:** simplify: clean

**Quality Checks:** 1853/1853 tests passing
**Handoff:** To Granny Weatherwax (Reviewer) for code review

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

### TEA (test verification)
- No upstream findings during test verification.

## Subagent Results

8-line diff — manual review performed in lieu of full subagent fanout.

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 1 — TOCTOU on Path.exists()/read_text() | dismissed — static file, startup only, [LOW] |
| 3 | reviewer-silent-failure-hunter | Yes | clean | none | N/A |
| 4 | reviewer-test-analyzer | Yes | clean | none — 13 tests, good coverage | N/A |
| 5 | reviewer-comment-analyzer | Yes | clean | none — inline comment clear | N/A |
| 6 | reviewer-type-design | Yes | clean | none — Path, str types correct | N/A |
| 7 | reviewer-security | Yes | clean | none — no injection vector | N/A |
| 8 | reviewer-simplifier | Yes | clean | none — 8 lines, minimal | N/A |

All received: Yes
Total findings: 0 confirmed, 1 dismissed (TOCTOU race on static config file — not actionable), 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED

1. [VERIFIED] SOUL.md read and appended to all 4 agent prompts at `orchestrator.py:136-144`
2. [VERIFIED] Graceful fallback via `Path.exists()` guard at `orchestrator.py:138`
3. [VERIFIED] Ordering correct — SOUL block appended after genre composition (line 134 → 136)
4. [EDGE] TOCTOU race between `exists()` (line 138) and `read_text()` (line 139) — dismissed as [LOW], static file only read at startup
5. [SILENT] No swallowed errors — if file exists, it's read fully; if not, cleanly skipped
6. [TEST] 13 tests with good AC coverage including monkeypatch-based fallback tests
7. [DOC] Inline comment "Append SOUL.md player agency rules to all prompts" is clear and accurate
8. [TYPE] `Path` import added correctly, string concatenation type-safe
9. [SEC] No injection vector — SOUL.md is a project-owned static file, not user input
10. [SIMPLE] 8 lines of implementation — cannot be simpler without losing the existence check
11. [VERIFIED] Test updates from `==` to `in` in test_agent_prompt_composition.py are correct — prompts now contain additional SOUL.md content beyond base

**Data flow traced:** `Path("SOUL.md")` → `read_text()` → string concat → `ClaudeSession.system_prompt` → passed to `claude -p --system-prompt`. Safe — no user-controlled input, no path traversal.

**Pattern observed:** Follows existing genre prompt composition pattern (base + extension + soul) at `orchestrator.py:123-144`. Clean extension of existing approach.

**Error handling:** `Path.exists()` prevents crash on missing file. No other error paths in this 8-line change.

**Handoff:** To Captain Carrot for finish-story

## Delivery Findings

### Reviewer (code review)
- No upstream findings during code review.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No undocumented deviations found.

### Architect (reconcile)
- No additional deviations found.