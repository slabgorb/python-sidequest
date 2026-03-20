---
story_id: "25-1"
jira_key: null
epic: "25"
workflow: "trivial"
---

# Story 25-1: Switch CLI entry point from old REPL to TUI

## Story Details

- **ID:** 25-1
- **Jira Key:** (not set)
- **Workflow:** trivial
- **Points:** 1
- **Priority:** p1
- **Epic:** 25 - TUI as Primary Local Play Experience
- **Stack Parent:** none

## Workflow Tracking

**Workflow:** trivial
**Phase:** review
**Phase Started:** 2026-03-20T10:02:54Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T09:25:25Z | 2026-03-20T09:26:11Z | 46s |
| implement | 2026-03-20T09:26:11Z | 2026-03-20T10:02:54Z | 36m 43s |
| review | 2026-03-20T10:02:54Z | - | - |

## Sm Assessment

**Routing:** 1-point trivial story → Dev (Bicycle Repair Man) for implementation.
**Context:** Switch the CLI entry point (`main.py`) from the old REPL to the Textual TUI app. This is the gateway story for Epic 25 — making the TUI the default local play experience.
**Risk:** Low. Small scope, clear intent.
**Peloton:** User requested peloton mode for all of Epic 25.

## Delivery Findings

No upstream findings.

## Design Deviations

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/main.py` - Switched `main()` non-discord path from `asyncio.run(_async_main())` to `SidequestApp(...).run()`; added module-level `SidequestApp` import
- `tests/test_character_creation_cli.py` - Updated 5 tests that called `main()` to patch `SidequestApp` instead of old REPL internals
- `tests/test_renderer_orchestration.py` - Updated `test_main_uses_asyncio_run` → `test_main_launches_tui_app` to check for TUI entry

**Tests:** All passing (1 pre-existing failure in `test_renderer_shutdown_error_is_logged` confirmed unrelated)
**Branch:** feat/25-1-tui-entry-point (pushed)

**Handoff:** To next phase (review)

## Delivery Findings

### Dev (implementation)
- **Improvement** (non-blocking): Pre-existing test `test_renderer_shutdown_error_is_logged` fails due to `MagicMock(spec=Orchestrator)` missing `_progression_events` attribute. Affects `tests/test_silent_error_handling.py` (mock needs `_progression_events` configured). *Found by Dev during implementation.*

## Reviewer Assessment

**Verdict:** APPROVED

**Tests:** 5850 passed, 1 failed (pre-existing, unrelated — `test_renderer_shutdown_error_is_logged`)

**Correctness:**
- `main()` correctly loads genre pack, constructs `SidequestApp` with `genre_pack`, `genre_pack_dir`, and `theme`, and calls `app.run()`. Error handling for missing genre pack is proper (`FileNotFoundError` → `SystemExit(1)`).
- `SidequestApp` import verified at `sidequest/ui/app.py` — class exists and accepts the provided kwargs.
- Tests updated to patch `SidequestApp` instead of old REPL internals. Assertions verify genre_pack passthrough and `app.run()` invocation.

**Safety:** No security concerns. No new dependencies. No breaking changes to the discord path.

**Non-blocking observations:**
- `_async_main()` is now dead code from `main()`'s perspective (still exercised directly by `test_discord_cli.py` and checked for existence by `test_main_module_has_async_main`). Cleanup is appropriate for a future story — not in scope here.
- `welcome()` (line 304) is only called inside `_async_main`, so it's also effectively dead for the local play path. Same recommendation: future cleanup.

**Proportionality:** 1-point story, minimal diff (3 files changed, net -13 lines). Implementation is focused and does exactly what the story asks.