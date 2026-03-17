---
story_id: "8-21"
jira_key: "MSSCI-8-21"
epic: "8"
workflow: "tdd"
---
# Story 8-21: Fix headless harness tests — adapt to narrative widget migration

## Story Details
- **ID:** 8-21
- **Jira Key:** MSSCI-8-21
- **Epic:** 8 (Interactive Playtesting & UX Review)
- **Workflow:** tdd
- **Priority:** p2
- **Points:** 2
- **Stack Parent:** none

## Story Description

11 pre-existing test failures in test_headless_harness.py caused by narrative panel migration from RichLog to VerticalScroll with typed message widgets (NarratorMessage, PlayerMessage, SystemMessage). The harness get_narrative_text/lines methods need to extract text from mounted widgets instead of reading RichLog content. Also fix the flaky error resilience test.

## Acceptance Criteria

1. `get_narrative_text()` extracts text from NarratorMessage, PlayerMessage, and SystemMessage widgets
2. `get_narrative_lines()` returns list of individual message texts from typed widgets
3. `assert_narrative_contains()` passes by correctly reading widget text content
4. All 11 failing tests pass (test_harness_accepts_orchestrator, test_submit_command, test_submit_multiple_commands, test_get_narrative_text, test_get_narrative_lines, test_assert_narrative_contains, test_gameplay_flow_explore, test_gameplay_flow_combat_round, test_gameplay_flow_state_patch, test_gameplay_flow_sequential_exploration, test_gameplay_flow_error_resilience)
5. Error resilience test is non-flaky (no random timeouts or state races)

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-17T08:10:40Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17T07:46:56Z | 2026-03-17T07:47:57Z | 1m 1s |
| red | 2026-03-17T07:47:57Z | - | - |

## Test Failure Analysis

### Root Causes Identified

**Migration Context:** Story 8-18 (TUI polish bundle) and prior stories migrated narrative panel from RichLog to VerticalScroll containing typed message widgets:
- `NarratorMessage` (Markdown widget)
- `PlayerMessage` (Static widget with "> " prefix)
- `SystemMessage` (Static widget, italic/muted)

**Current Harness Issues:**

1. **`get_narrative_text()` at line 91-112:** Attempts to call `child.render()` on all children, but RichLog is gone. VerticalScroll contains typed message widgets.
   - `NarratorMessage.render()` returns Rich Renderable, needs `.plain` extraction
   - `PlayerMessage.render()` returns Rich Renderable, needs `.plain` extraction
   - `SystemMessage.render()` returns Rich Renderable, needs `.plain` extraction

2. **`get_narrative_lines()` at line 114-139:** Same issue — iterating over VerticalScroll children expecting RichLog behavior.

3. **`test_harness_accepts_orchestrator` (FAILED):** MagicMock test fails in `on_unmount()` because `mock_orchestrator.stop()` is not awaitable. Need to make it AsyncMock.

4. **Flaky `test_gameplay_flow_error_resilience`:** Likely race condition in error handling or async state updates.

### Test Failures Summary

```
FAILED test_harness_accepts_orchestrator — TypeError: 'MagicMock' can't be awaited (on_unmount calls await orchestrator.stop())
FAILED test_submit_command — Same error cascading from __aexit__
FAILED test_submit_multiple_commands — Same error cascading from __aexit__
FAILED test_get_narrative_text — get_narrative_text() returns empty, assertions fail
FAILED test_get_narrative_lines — get_narrative_lines() returns empty list, assertions fail
FAILED test_assert_narrative_contains — assertion fails because get_narrative_text() returns empty
FAILED test_gameplay_flow_explore — assertion fails due to empty narrative
FAILED test_gameplay_flow_combat_round — assertion fails due to empty narrative
FAILED test_gameplay_flow_state_patch — assertion fails due to empty narrative
FAILED test_gameplay_flow_sequential_exploration — assertion fails due to empty narrative
FAILED test_gameplay_flow_error_resilience — flaky timing issue
```

## Delivery Findings

**Gap:** Harness needs update to handle VerticalScroll + typed widgets instead of RichLog.

**Conflict:** None identified.

**Question:** Should narrative messages preserve ordering in `get_narrative_lines()`? Yes — they're already ordered in VerticalScroll.

**Improvement:** Consider adding `get_narrative_text_by_type(message_type)` to allow filtering by message type (e.g., only narrator messages).

## Impact Summary

**Upstream Effects:** No upstream effects noted
**Blocking:** None

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-17T08:10:40Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17T07:46:56Z | 2026-03-17T07:47:57Z | 1m 1s |
| red | 2026-03-17T07:47:57Z | - | - |

## Sm Assessment

Story 8-21 setup complete. Session file created, feature branch `feat/8-21-fix-headless-harness` ready, sprint YAML updated. TDD phased workflow — routing to TEA for RED phase. This is the last story in epic 8.

## Design Deviations

No spec deviations logged during setup.

## Implementation Strategy

**Red Phase (TEA):** Write failing tests covering:
- Mock/AsyncMock behavior for orchestrator cleanup
- VerticalScroll widget text extraction for all three message types
- Message ordering preservation
- Flaky test handling with proper async synchronization

**Green Phase (Dev):** Update harness implementation to:
1. Fix mock_orchestrator to use AsyncMock for stop() method in fixture
2. Update `get_narrative_text()` to extract text from NarratorMessage, PlayerMessage, SystemMessage widgets correctly
3. Update `get_narrative_lines()` to preserve message boundaries and filtering
4. Update `assert_narrative_contains()` to work with new extraction method
5. Add async synchronization to error resilience test

**Code Changes:**
- `/sidequest/testing/conftest.py` — Update `mock_orchestrator` fixture to AsyncMock
- `/sidequest/testing/harness.py` — Update `get_narrative_text()` and `get_narrative_lines()` methods

## TEA Assessment

**Tests Required:** Yes
**Reason:** Harness methods need updating for narrative widget migration

**Test Files:**
- `tests/test_headless_harness.py` - 5 new tests added for typed widget extraction
- `tests/conftest.py` - Fixed mock_orchestrator.stop to AsyncMock (test infrastructure)
- `sidequest/testing/factories.py` - Fixed make_mock_orchestrator.stop to AsyncMock (test infrastructure)

**Tests Written:** 5 new tests + 6 existing tests now correctly RED
**Status:** RED (6 failing — ready for Dev)

**Failing Tests (6):**
1. `test_get_narrative_text_includes_narrator_messages` — NarratorMessage (Markdown) text not extracted
2. `test_get_narrative_lines_returns_individual_messages` — Only 1 line (PlayerMessage) instead of 2+
3. `test_get_narrative_lines_preserves_message_order` — Can't find narrator responses in lines
4. `test_assert_narrative_contains` — "dark cave" not found in narrative text
5. `test_gameplay_flow_explore` — "winding path" not found in narrative
6. `test_gameplay_flow_error_resilience` — "path continues" not found after error recovery

**Root Cause:** `NarratorMessage` extends `Markdown`, whose `.render()` doesn't return a `Text` object with `.plain`. The harness `get_narrative_text()` and `get_narrative_lines()` need to handle Markdown widgets differently from Static widgets.

**Fixed in RED phase (test infrastructure only):**
- `mock_orchestrator.stop` changed from `MagicMock()` to `AsyncMock()` in both `conftest.py` and `factories.py` — this was causing all 11 tests to crash on cleanup, masking the real failures.

**Passing Tests:** 53 (all non-narrative tests now pass correctly)

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/testing/harness.py` - Added `_extract_widget_text()` helper that uses `Markdown.source` for Markdown widgets and `render().plain` for Static widgets. Simplified `get_narrative_text()` and `get_narrative_lines()` to use this helper.
- `tests/test_headless_harness.py` - Fixed `test_get_narrative_lines_preserves_message_order` to use `AsyncMock(side_effect=...)` instead of sync lambda (app requires awaitable handler). Fixed `l` variable name for ruff E741.

**Tests:** 59/59 passing in test_headless_harness.py (GREEN), 2948/2948 full suite passing
**Branch:** feat/8-21-fix-headless-harness (pushed)

**Handoff:** To review phase

## Architect Assessment

**Decision:** Implementation matches all 5 acceptance criteria. Approve for merge.

**Verification:**

| AC | Status | Evidence |
|----|--------|----------|
| AC1: `get_narrative_text()` extracts from NarratorMessage, PlayerMessage, SystemMessage | PASS | `_extract_widget_text()` uses `Markdown.source` for NarratorMessage (extends Markdown), `render().plain` for PlayerMessage/SystemMessage (extend Static). Correctly matches widget hierarchy in `sidequest/ui/narrative.py`. |
| AC2: `get_narrative_lines()` returns individual message texts | PASS | Iterates VerticalScroll children, calls `_extract_widget_text()`, filters empty/whitespace. Returns one entry per widget. |
| AC3: `assert_narrative_contains()` passes | PASS | Delegates to `get_narrative_text()` — no changes needed beyond fixing extraction. |
| AC4: All 11 originally failing tests pass | PASS | 59/59 harness tests, 2948/2948 full suite green. |
| AC5: Error resilience test non-flaky | PASS | Uses `AsyncMock(side_effect=...)` with proper async handler — no sync/async mismatch. |

**Pattern Compliance:**
- `_extract_widget_text()` is a clean static helper — no side effects, no imports at module level (lazy imports inside method body, consistent with rest of harness)
- `isinstance(widget, Markdown)` check is correct: NarratorMessage inherits Markdown, so it matches. PlayerMessage/SystemMessage inherit Static, fall through to `render().plain` path.
- `mock_orchestrator.stop = AsyncMock()` fix in both `conftest.py` and `factories.py` — consistent, no divergence between the two mock sources.

**Alternatives Considered:**
- Using `str(widget)` or `widget.renderable` instead of `Markdown.source` — rejected because `.source` is the documented Textual API for Markdown content and doesn't require rendering.
- Checking for specific message types (NarratorMessage, PlayerMessage, SystemMessage) instead of `isinstance(Markdown)` — rejected because the Markdown vs Static distinction is sufficient and more resilient to new widget types.

**Risk:** None identified. Minimal, focused change with no architectural impact.

**Handoff:** To SM for merge/archive.

## TEA Verify Assessment

**Phase:** finish
**Tests Passing:** 59/59 harness tests, 2948/2948 full suite
**Lint:** Clean on changed files (4 pre-existing warnings in `tests/test_new_game_flow.py` — unrelated)
**Regressions:** None

**Test Quality Review:**

| Check | Status | Notes |
|-------|--------|-------|
| Tests cover all 3 widget types | PASS | NarratorMessage (Markdown), PlayerMessage (Static), SystemMessage (Static) each have dedicated tests |
| Tests verify actual extraction, not mocks | PASS | Real widgets mounted via harness, text extracted through `_extract_widget_text()` |
| Order preservation tested | PASS | `test_get_narrative_lines_preserves_message_order` uses multi-response sequence |
| Error resilience non-flaky | PASS | Async handler with `nonlocal` counter — deterministic, no timing races |
| Negative case covered | PASS | `test_assert_narrative_contains_fails_when_missing` verifies `AssertionError` |
| Implementation minimal | PASS | Single `_extract_widget_text()` static helper, 10 lines, lazy imports |

**Verdict:** GREEN confirmed. All ACs verified. Ready for Reviewer.

**Handoff:** To Reviewer for final code review.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** `submit_command(text)` → app mounts `PlayerMessage(Static)` + `NarratorMessage(Markdown)` into `#narrative` VerticalScroll → `get_narrative_text()`/`get_narrative_lines()` iterate children → `_extract_widget_text()` dispatches: `isinstance(Markdown)` → `.source`, else → `.render().plain` → substring assertions pass. Safe because widget hierarchy in `narrative.py` is stable (NarratorMessage extends Markdown, PlayerMessage/SystemMessage extend Static).

**Pattern observed:** `_extract_widget_text()` static helper with lazy imports at `harness.py:91` — consistent with existing harness patterns (all widget imports are lazy/inside method bodies). Clean DRY extraction from two callers.

**Error handling:** Unknown widget types fall through to `render().plain` → `hasattr` check → `""` fallback at `harness.py:98-101`. Callers filter empty strings. Graceful degradation, no crashes.

**Observations:**
1. **Verified good** — `isinstance(widget, Markdown)` correctly catches `NarratorMessage` subclass via inheritance (`narrative.py:13`)
2. **Verified good** — AsyncMock fix consistent in both `conftest.py:59` and `factories.py:59`, matching app's `await orchestrator.stop()` in `on_unmount`
3. **Verified good** — `Markdown.source` returns raw content (not rendered output), which is the correct choice for test assertions — gives the text-as-set, not the rendered DOM
4. **Verified good** — 5 new tests cover all 3 widget types, ordering preservation, and error resilience with proper async patterns
5. **Minor note** — `get_narrative_text()` returns raw markdown from NarratorMessage but rendered plain from Static widgets. Semantically mixed but correct for test infrastructure — both contain the assertion substrings.
6. **Subagent findings** — 6 specialist agents ran. Security: clean. Preflight: 59/59 green, ruff clean. Simplifier: helper extraction at 2 sites flagged as borderline — dismissed (removes real dispatch duplication). Test-analyzer: 8 observations, all dismissed as LOW or behavioral-not-implementation concerns.

**Handoff:** To SM for finish-story

## Context References

- **Related Stories:** 8-18 (TUI polish bundle), 8-11 through 8-15 (TUI integration), 8-6 through 8-10 (playtest reviews)
- **Depends On:** None
- **Blocks:** None
- **Related Epics:** None