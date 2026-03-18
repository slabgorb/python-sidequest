---
story_id: "12-3"
jira_key: null
epic: "12"
workflow: "tdd"
branch: "feat/12-3-map-slash-command"
---
# Story 12-3: /map slash command — serve current area map image on demand

## Story Details
- **ID:** 12-3
- **Jira Key:** (Not assigned)
- **Epic:** 12 (Discord Media Delivery)
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p1
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-18T18:49:16Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-18T17:54:06Z | 2026-03-18T17:55:02Z | 56s |
| red | 2026-03-18T17:55:02Z | 2026-03-18T18:00:03Z | 5m 1s |
| green | 2026-03-18T18:00:03Z | 2026-03-18T18:08:12Z | 8m 9s |
| spec-check | 2026-03-18T18:08:12Z | 2026-03-18T18:27:08Z | 18m 56s |
| verify | 2026-03-18T18:27:08Z | 2026-03-18T18:39:09Z | 12m 1s |
| review | 2026-03-18T18:39:09Z | 2026-03-18T18:49:05Z | 9m 56s |
| spec-reconcile | 2026-03-18T18:49:05Z | 2026-03-18T18:49:16Z | 11s |
| finish | 2026-03-18T18:49:16Z | - | - |

## Story Context

**What:** Implement a `/map` slash command for Discord that serves the current area map image on demand. Builds on 12-1 (RenderQueue Discord upload wiring) and 12-2 (inline scene illustrations) to provide players with on-demand map rendering.

**Acceptance criteria:**
- AC1: /map command triggers CARTOGRAPHY render via RenderQueue with location and requester metadata
- AC2: Rendered map image sent to requesting player only (not all players)
- AC3: No-session graceful error message
- AC4: NullRenderer text fallback (existing text-only behavior)
- AC5: Acknowledgment shown while generating

## Sm Assessment

**Setup Complete.** Story context written with technical approach and ACs. Ready for TEA.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core story — adds image rendering to /map command and requester-only delivery

**Test Files:**
- `tests/test_map_image_command.py` — 10 tests across 5 test classes

**Tests Written:** 10 tests covering 5 ACs
**Status:** RED (8 failing, 2 passing from existing behavior)

**Handoff:** To Dev (Bicycle Repair Man) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/discord/commands/map.py` — Added render_queue parameter, CARTOGRAPHY cue submission with metadata, acknowledgment message, text fallback preserved
- `sidequest/discord/image_delivery.py` — Added `_get_recipients` method for requester-only delivery via metadata check

**Tests:** 70/70 passing (GREEN) — 10 map + 12 scene + 24 image + 24 slash commands (no regressions)
**Branch:** feat/12-3-map-slash-command (pushed)

**Handoff:** To next phase (verify)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 5 ACs covered:
- AC1: `map.py:32-42` submits CARTOGRAPHY StageCue with location and requester metadata via `render_queue.submit(cue)`
- AC2: `image_delivery.py:56-65` `_get_recipients` checks `metadata["source"] == "map_command"` and returns `[metadata["requester"]]`
- AC3: `map.py:26-30` handles None state with user-friendly message
- AC4: `map.py:48-63` preserves existing text-only map when `render_queue is None`
- AC5: `map.py:43-45` sends "Generating map of {location}..." acknowledgment

**Decision:** Proceed to verify

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 3

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 4 findings | _mock_interaction duplication (high — flagged), _make_game_state extractable (high — flagged), _mock_render_queue (medium — flagged), _get_recipients abstraction (low — dismissed) |
| simplify-quality | 1 finding | Unused asyncio import (high — applied) |
| simplify-efficiency | clean | No issues |

**Applied:** 1 high-confidence fix (removed unused `asyncio` import)
**Flagged for Review:** 3 findings (test helper duplication — cross-file refactoring, out of scope for this story)
**Noted:** 0
**Reverted:** 0

**Overall:** simplify: applied 1 fix

**Quality Checks:** All passing (34/34 tests, lint clean)
**Handoff:** To Reviewer (The Argument Professional) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 1 | confirmed 1 (MEDIUM) |
| 3 | reviewer-silent-failure-hunter | Yes | clean | none | N/A |
| 4 | reviewer-test-analyzer | Yes | findings | 1 | confirmed 1 (LOW) |
| 5 | reviewer-comment-analyzer | Yes | clean | none | N/A |
| 6 | reviewer-type-design | Yes | clean | none | N/A |
| 7 | reviewer-security | Yes | findings | 1 | confirmed 1 (LOW) |
| 8 | reviewer-simplifier | Yes | clean | none | N/A |
| 9 | reviewer-rule-checker | Yes | clean | none | N/A |

**All received:** Yes (9 returned, 3 with findings)
**Total findings:** 3 confirmed, 0 dismissed, 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] [TYPE] `render_queue: RenderQueue | None = None` with TYPE_CHECKING guard — correct, avoids circular imports. `_get_recipients` returns `list[int]` matching `bot.players: set[int]`.
2. [VERIFIED] [SIMPLE] Three clear branches in `map_command`: no state → error, render queue → submit cue + ack, no queue → text fallback.
3. [VERIFIED] [SILENT] `_get_recipients` uses `.get()` safely. Parent `__call__` catches exceptions with `exc_info=True`.
4. [VERIFIED] [SEC] Metadata constructed server-side from `interaction.user.id` (Discord gateway). Not user-controllable.
5. [VERIFIED] [DOC] Docstrings accurate. Inline comment "Text fallback when no renderer is available" correct.
6. [VERIFIED] [RULE] All Python rules compliant. TYPE_CHECKING guard, logging, pathlib, annotations present.
7. [VERIFIED] [EDGE] `interaction.user.id` always int from Discord. `state.location` defaults non-empty.
8. [MEDIUM] [EDGE] Empty `state.location` produces "Generating map of ..." and poor renderer prompt. Non-blocking — requires deliberate patching to trigger.
9. [LOW] [TEST] No test for empty location edge case.
10. [LOW] [SEC] Future metadata sources could theoretically route to non-players. Current architecture prevents this.

### Data Flow

**Input:** `interaction.user.id` → `StageCue.metadata["requester"]` → `render_queue.submit(cue)` → render completes → `_get_recipients` reads metadata → returns `[requester_id]` → DM sent to requester only. Safe: ID from Discord gateway, Pydantic-validated StageCue, `get_user()` handles unknowns.

**Handoff:** To SM for finish-story

## Delivery Findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test verification)
- No upstream findings during test verification.

### Reviewer (code review)
- No upstream findings during code review.

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No undocumented deviations found. Implementation matches all 5 ACs.

### Architect (reconcile)
- No additional deviations found.