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
**Phase:** red
**Phase Started:** 2026-03-17T06:37:26Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17 | 2026-03-17T06:37:26Z | 6h 37m |
| red | 2026-03-17T06:37:26Z | - | - |

## Delivery Findings

No upstream findings at setup phase.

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