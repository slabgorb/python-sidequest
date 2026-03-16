---
story_id: "7-10"
jira_key: "MSSCI-16488"
epic: "MSSCI-7"
workflow: "tdd"
---
# Story 7-10: Renderer pipeline hookup — orchestrator emits StageCues to RenderQueue to ImagePanel

## Story Details
- **ID:** 7-10
- **Jira Key:** MSSCI-16488
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-16T12:23:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16 | 2026-03-16 | <1d |
| red | 2026-03-16 | 2026-03-16T12:17:14Z | 12h 17m |
| green | 2026-03-16T12:17:14Z | 2026-03-16T12:23:00Z | 5m 46s |
| spec-check | 2026-03-16T12:23:00Z | - | - |

## Acceptance Criteria

- **AC1:** Orchestrator emits StageCues after narrator responses
- **AC2:** StageCues flow through RenderQueue
- **AC3:** ImagePanel displays rendered images from queue
- **AC4:** Pipeline handles missing/failed renders gracefully

## Architecture Context

### Key Files (Existing Infrastructure)
- `sidequest/renderer/` — RenderQueue, models (StageCue), display
- `sidequest/ui/image_panel.py` — ImagePanel widget
- `sidequest/orchestrator.py` — needs to emit StageCues after narration
- `sidequest/scene_interpreter.py` — SceneInterpreter extracts visual cues

### What We're Wiring
This story connects the renderer infrastructure (built in previous epics) to the orchestrator. The RenderQueue and ImagePanel already exist; we need to:
1. Have the orchestrator extract scene descriptions from narrator responses
2. Create StageCues with those descriptions
3. Push StageCues to the RenderQueue
4. Have the ImagePanel consume and display queued renders

## Delivery Findings

No upstream findings at setup phase.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/orchestrator.py` — Added SceneInterpreter and RenderQueue wiring, emit StageCues in handle_player_input

**Tests:** 20/20 passing (GREEN), 2404/2404 full suite (no regressions)
**Branch:** feat/7-10-renderer-pipeline (pushed)

**Handoff:** To next phase (verify or review)

## Delivery Findings

### Dev (implementation)
- No upstream findings during implementation.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story wires existing renderer infrastructure to orchestrator — needs integration tests

**Test Files:**
- `tests/test_renderer_pipeline.py` — 20 tests covering all 4 ACs

**Tests Written:** 20 tests covering 4 ACs
**Status:** RED (6 failing, 14 passing — ready for Dev)

**Failing tests (AC1 — orchestrator wiring):**
1. `test_orchestrator_has_scene_interpreter` — Orchestrator missing `scene_interpreter` attribute
2. `test_orchestrator_has_render_queue` — Orchestrator missing `render_queue` attribute
3. `test_orchestrator_no_render_queue_without_renderer` — `render_queue` attribute missing entirely
4. `test_handle_player_input_emits_stage_cues` — `handle_player_input` doesn't call `render_queue.submit()`
5. `test_multiple_cues_emitted_for_complex_scene` — SceneInterpreter not invoked in pipeline
6. `test_orchestrator_wires_queue_on_complete_to_image_panel` — No queue wiring exists

**Passing tests:** AC2 (RenderQueue processing), AC3 (ImagePanel display), AC4 (graceful error handling) — existing infrastructure works correctly.

**Implementation guidance for Ponder Stibbonth:**
1. Add `scene_interpreter` (SceneInterpreter) to `Orchestrator.__init__`
2. Add `render_queue` (RenderQueue | None) to `Orchestrator.__init__`, conditional on renderer
3. In `handle_player_input`, after narrator response: call `scene_interpreter.interpret(response, state)`, submit each cue to `render_queue`
4. Wrap scene interpretation in try/except so render failures don't block narration

**Handoff:** To Dev for implementation