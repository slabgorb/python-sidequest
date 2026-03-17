---
story_id: "8-19"
jira_key: "MSSCI-8-19"
epic: "8"
workflow: "tdd"
---
# Story 8-19: SDXL/Flux renderer integration — real image generation in TUI

## Story Details
- **ID:** 8-19
- **Jira Key:** MSSCI-8-19
- **Epic:** 8 (Interactive Playtesting & UX Review)
- **Workflow:** tdd
- **Priority:** p1
- **Points:** 5
- **Stack Parent:** none

## Story Description

Replace NullRenderer with SubprocessRenderer backed by SDXL or Flux worker. Wire into both CLI and TUI entry points. Images should render on scene transitions and display in ImagePanel via imgcat (iTerm2) or text fallback. Requires GPU availability detection and graceful fallback to NullRenderer.

## Acceptance Criteria

1. SubprocessRenderer wraps SDXL or Flux subprocess with timeout and error handling
2. GPU availability detection on startup (cuda check or fallback)
3. Graceful fallback to NullRenderer if GPU unavailable or subprocess fails
4. Image generation integrated on scene transitions (DM descriptions)
5. ImagePanel displays via imgcat (iTerm2) or text fallback for non-compatible terminals
6. Both CLI and TUI entry points wired to use real renderer (not NullRenderer)
7. No blocking errors if image generation fails (renders as placeholder)

## Workflow Tracking

**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-17T06:54:00Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17 | 2026-03-17T06:37:26Z | 6h 37m |
| red | 2026-03-17T06:37:26Z | 2026-03-17T06:48:38Z | 11m 12s |
| green | 2026-03-17T06:48:38Z | 2026-03-17T06:54:00Z | 5m 22s |
| review | 2026-03-17T06:54:00Z | - | - |

## Delivery Findings

No upstream findings at setup phase.

### Reviewer (code review)
- **Gap** (blocking): `app.py:350` calls `asyncio.get_event_loop().run_until_complete(create_renderer())` inside Textual's running event loop — will raise `RuntimeError: This event loop is already running` on every TUI character creation. Affects `sidequest/ui/app.py` (must use `await` or `self.run_worker` pattern). *Found by Reviewer during code review.*
- **Gap** (blocking): `orchestrator.stop()` shuts down audio but never calls `renderer.shutdown()` — MediaWorker subprocess leaks on app exit. Affects `sidequest/orchestrator.py` (add renderer shutdown to stop()). *Found by Reviewer during code review.*
- **Gap** (blocking): `renderer_factory.py:31` calls `worker.start()` but `SubprocessRenderer.warm_up()` also calls `worker.start()`. Worker.start() is not idempotent — calling both creates orphan subprocess. Affects `sidequest/media/renderer_factory.py` (remove factory start, let caller warm_up; or make start idempotent). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `renderer_factory.py:29` uses `__import__("pathlib").Path.cwd()` instead of normal `from pathlib import Path`. Affects `sidequest/media/renderer_factory.py`. *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `GpuInfo.backend` is `str` but should be `Literal["cuda", "mps", "none"]` for type safety. Affects `sidequest/media/gpu_detect.py`. *Found by Reviewer during code review.*
- **Question** (non-blocking): Factory always creates SDXL renderer — no Flux path despite story title "SDXL/Flux renderer integration". Is Flux intended for a follow-up story? Affects `sidequest/media/renderer_factory.py`. *Found by Reviewer during code review.*

## Impact Summary

**Upstream Effects:** 2 findings (2 Gap, 0 Conflict, 0 Question, 0 Improvement)
**Blocking:** 2 BLOCKING items — see below

**BLOCKING:**
- **Gap:** `app.py:350` calls `asyncio.get_event_loop().run_until_complete(create_renderer())` inside Textual's running event loop — will raise `RuntimeError: This event loop is already running` on every TUI character creation. Affects `sidequest/ui/app.py`.
- **Gap:** `renderer_factory.py:31` calls `worker.start()` but `SubprocessRenderer.warm_up()` also calls `worker.start()`. Worker.start() is not idempotent — calling both creates orphan subprocess. Affects `sidequest/media/renderer_factory.py`.


## Sm Assessment

Story 8-19 setup complete. Session file created, feature branch `feat/8-19-sdxl-flux-renderer` ready, sprint YAML updated. TDD phased workflow — routing to TEA (Radar) for RED phase to write failing tests covering GPU detection, subprocess renderer, fallback behavior, and image display integration.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core feature story requiring GPU detection, renderer factory, and entry point wiring

**Test Files:**
- `tests/test_gpu_detection.py` - GPU/CUDA/MPS availability detection (13 tests)
- `tests/test_renderer_factory.py` - Renderer factory with fallback logic (10 tests)
- `tests/test_renderer_integration_8_19.py` - End-to-end integration: timeout handling, scene transitions, entry point wiring, non-blocking errors (22 tests, 3 failing/19 validating existing infra)

**Tests Written:** 45 tests covering 7 ACs
**Failing (RED):** 26 tests — these define the new implementation work
**Passing (existing infra):** 19 tests — validate existing SubprocessRenderer, ImagePanel, RenderQueue, SceneInterpreter

**Status:** RED (failing — ready for Dev)

**Handoff:** To Dev for implementation

### New modules Dev must create:
1. `sidequest/media/gpu_detect.py` — `GpuInfo` dataclass + `detect_gpu()` function (CUDA → MPS → none)
2. `sidequest/media/renderer_factory.py` — `create_renderer()` async factory with graceful NullRenderer fallback
3. Update `sidequest/main.py` — replace `NullRenderer()` with `await create_renderer()`
4. Update `sidequest/ui/app.py` — replace `NullRenderer()` with `await create_renderer()`

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/media/gpu_detect.py` - GpuInfo dataclass + detect_gpu() with CUDA→MPS→none chain
- `sidequest/media/renderer_factory.py` - async create_renderer() factory with NullRenderer fallback
- `sidequest/main.py` - replaced hardcoded NullRenderer() with await create_renderer()
- `sidequest/ui/app.py` - replaced hardcoded NullRenderer() with create_renderer()

**Tests:** 45/45 passing (GREEN)
**Branch:** feat/8-19-sdxl-flux-renderer (pushed)

**Handoff:** To review phase

## Reviewer Assessment

**Verdict:** REJECTED (Round 1)

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [HIGH] | `run_until_complete()` on running Textual event loop — TUI crashes on character creation | `sidequest/ui/app.py:350` | Use `self.run_worker(create_renderer())` or make `_on_character_created` async |
| [HIGH] | MediaWorker subprocess never shut down — resource leak on app exit | `sidequest/orchestrator.py:392-397` | Add `renderer.shutdown()` to `orchestrator.stop()` |
| [HIGH] | Double worker start: factory calls `worker.start()`, `warm_up()` also calls `worker.start()` — not idempotent, orphans subprocess | `sidequest/media/renderer_factory.py:31` + `sidequest/media/renderer.py:35` | Either remove factory start (let warm_up handle it) or make start() idempotent |
| [MEDIUM] | `__import__("pathlib")` instead of normal import | `sidequest/media/renderer_factory.py:29` | Use `from pathlib import Path` at module top |
| [MEDIUM] | `GpuInfo.backend` is stringly-typed `str` | `sidequest/media/gpu_detect.py:17` | Use `Literal["cuda", "mps", "none"]` |
| [MEDIUM] | No Flux renderer path despite story scope | `sidequest/media/renderer_factory.py` | Clarify scope or add Flux backend selection |
| [LOW] | No test coverage for TUI `_on_character_created` path (only `hasattr` check) | `tests/test_renderer_integration_8_19.py:562` | Add test that exercises the async wiring |

**Handoff:** Back to Dev for 3 HIGH fixes (event loop crash, worker leak, double-start)

## Reviewer Assessment (Round 2 — Re-review)

**Verdict:** APPROVED

**Re-review of commit `fec7de0`: fix(8-19): address 3 HIGH review findings**

All 3 HIGH and 2 MEDIUM findings verified fixed. 45/45 tests pass.

| Original Finding | Fix Applied | Verification |
|-----------------|-------------|--------------|
| [HIGH] TUI async crash — `run_until_complete()` in running loop | NullRenderer placeholder in `_on_character_created`; real renderer created async in `_prime_orchestrator` via `await create_renderer()` | Correct — `_prime_orchestrator` runs inside Textual's `run_worker()`, safe for async. Renderer assigned to orchestrator before `start()` is called. |
| [HIGH] Worker leak — no `renderer.shutdown()` in `stop()` | Added `await self.renderer.shutdown()` with null-check + try/except in `orchestrator.stop():398-402` | Correct — both NullRenderer and SubprocessRenderer implement `shutdown()`. NullRenderer.shutdown() is a no-op `pass`, so the placeholder path is safe. |
| [HIGH] Double `worker.start()` — factory + warm_up both call start | `warm_up()` now checks `WorkerStatus.READY` before calling `start()` at `renderer.py:37-38` | Correct — factory starts worker (sets READY), subsequent warm_up() sees READY and skips. Idempotent. |
| [MEDIUM] `__import__("pathlib")` hack | Normal `from pathlib import Path` at module top in `renderer_factory.py:6` | Fixed. |
| [MEDIUM] `GpuInfo.backend` stringly-typed | `GpuBackend = Literal["cuda", "mps", "none"]` type alias at `gpu_detect.py:11`, used in `GpuInfo.backend` | Fixed. |

**Remaining observations (non-blocking):**

| Severity | Observation | Location |
|----------|-------------|----------|
| [LOW] | Bare `except Exception: pass` in `stop()` swallows shutdown errors without logging | `orchestrator.py:401` |
| [LOW] | No Flux renderer path (deferred — clarified as follow-up scope) | `renderer_factory.py` |
| [LOW] | No test for TUI async wiring (only AST `hasattr` check) | `tests/test_renderer_integration_8_19.py` |

**Data flow traced (re-verified):** User creates character → `_on_character_created` → NullRenderer placeholder set on Orchestrator → `run_worker(_prime_orchestrator)` → `await create_renderer()` → real renderer swapped in → `orchestrator.start()` → RenderQueue uses real renderer on scene transitions. Both CLI (`main.py` await) and TUI (`_prime_orchestrator` await) paths are now async-safe.

**Error handling (re-verified):** Shutdown now covers audio queue + mixer + renderer. If `_prime_orchestrator` fails before renderer swap, orchestrator retains NullRenderer — `stop()` calls NullRenderer.shutdown() which is a safe no-op.

**Handoff:** To SM for finish-story

## Design Deviations

No spec deviations logged during setup.

## Testing Strategy

- Unit tests for GPU detection logic
- Unit tests for subprocess timeout and error recovery
- Integration tests for renderer fallback behavior
- Manual testing of image generation in both CLI and TUI contexts
- Verify imgcat integration works on iTerm2
- Verify text fallback renders on non-iTerm2 terminals

## Context References

- **Related Stories:** 8-18 (TUI polish bundle), 8-17 (audio pipeline)
- **Depends On:** None
- **Blocks:** None currently
- **Related Epics:** None