---
parent: context-epic-19.md
workflow: tdd
---

# Story 19-18: Background-first pipeline — move render, audio, and voice off critical path

## Business Context

Player-perceived latency is the top experience issue. The orchestrator's `handle_player_input()` currently awaits render, audio, and voice pipelines sequentially after the primary agent responds, adding 10-30s to every turn. The project has a **<15s total turn latency target**, and the primary agent call alone takes 3-8s, leaving no budget for inline pipeline work.

Only the text response matters for the player's immediate experience. Render output (images), audio (ambient music), and TTS voice narration all arrive asynchronously in Discord anyway — there is no reason to block the text response on them. The existing `_bg_state_update` closure already proves the pattern works.

This is critical path for Sunday game sessions where real players are testing.

## Technical Guardrails

- **Follow ADR exactly:** `docs/adr-background-first-pipeline.md` defines the pattern. Each pipeline becomes a named `_bg_*` async method, fired via `asyncio.create_task()`.
- **Error isolation:** Each `_bg_*` method wraps all work in `try/except`, logs warnings on failure, and never raises. A failed render must not crash the bot or delay the response.
- **Done callback for GC safety:** Every `create_task()` call must attach `task.add_done_callback(lambda t: t.exception() if not t.cancelled() else None)` to prevent silent exception swallowing and prevent the task from being garbage collected. This matches the existing `_bg_state_update` pattern at line 700.
- **No subsystem internals change:** Render queue, audio queue, voice pipeline are already async. This story only restructures the calling code in `handle_player_input()`.
- **`--sync-pipeline` escape hatch:** Add a CLI flag (`--sync-pipeline`) and env var (`SIDEQUEST_SYNC_PIPELINE=1`) that forces all `_bg_*` tasks to be awaited sequentially instead of backgrounded. Essential for debugging timing issues.

## Scope Boundaries

### In Scope

- Extract `_bg_render(response)` from the inline render block (lines 641-649 of `orchestrator.py`)
- Extract `_bg_audio(response)` from the inline audio block (lines 654-679)
- Extract `_bg_voice(response)` from the inline `_process_voice_narration()` call (line 682)
- Promote `_bg_state_update` closure (lines 685-697) to a named method `_bg_state_update(player_input, response)`
- Add `--sync-pipeline` flag to CLI (`main.py`) and thread it to the orchestrator
- Add `SIDEQUEST_SYNC_PIPELINE` env var as alternative trigger
- Tests for each extracted method in isolation and for the background-vs-sync switching

### Out of Scope

- Changing subsystem internals (SceneInterpreter, RenderQueue, MusicDirector, AudioInterpreter, AudioQueue, VoiceRouter, SynthesisStream)
- Adding new pipelines (trope engine, progression) — those follow this pattern but belong to future epics
- Task cancellation or turn-overlap guards — the ADR notes stale patches are harmless and defers cancellation to a future story
- Digest processing changes — the digest step stays on the critical path per the ADR (it affects displayed text when active)

## AC Context

### AC 1: Extract `_bg_render()` method
Move the render pipeline block (SceneInterpreter interpret + RenderQueue submit loop) into `async def _bg_render(self, response: str) -> None`. The method must handle `self.render_queue is None` as a no-op. Wrap in try/except with `log.warning`.

### AC 2: Extract `_bg_audio()` method
Move the audio pipeline block (MusicDirector with AudioInterpreter fallback + AudioQueue enqueue loop) into `async def _bg_audio(self, response: str) -> None`. Must handle `self.audio_queue is None` as a no-op. Wrap in try/except with `log.warning`.

### AC 3: Extract `_bg_voice()` method
Move the TTS pipeline call (`_process_voice_narration`) into `async def _bg_voice(self, response: str) -> None`. The existing `_process_voice_narration` already has try/except — the wrapper adds a second safety net and the `create_task` lifecycle. Note: digest summarization (truncating long narration before TTS) stays inside voice since it does not affect the displayed response text per the ADR.

### AC 4: Promote `_bg_state_update` to named method
Convert the closure at lines 685-697 to `async def _bg_state_update(self, player_input: str, response: str) -> None`. Must preserve all existing behavior: world_state agent call, `_apply_state_update`, `_sync_state`, `_auto_save`, `audio_snapshot`.

### AC 5: `handle_player_input()` fires all four as background tasks
After `response = await session.send(context)`, the method creates four tasks. In default mode, none are awaited — the method returns `response` immediately. Each task gets a done callback for GC safety.

### AC 6: `--sync-pipeline` flag
When `--sync-pipeline` is passed (or `SIDEQUEST_SYNC_PIPELINE=1` is set), all four `_bg_*` methods are awaited sequentially instead of being fired as background tasks. This is for debugging only.

### AC 7: Error isolation
A failure in any single `_bg_*` method must not affect the others or the returned response. Test by injecting exceptions into each pipeline and verifying the response still returns and other pipelines still execute.

## Assumptions

- The existing `_process_voice_narration` method (lines 704+) remains as-is internally; `_bg_voice` simply calls it inside a try/except wrapper.
- `self.render_queue`, `self.audio_queue`, `self.voice_adapter`, `self.voice_router` may all be `None` — each `_bg_*` method must guard with early return.
- The digest processor's `should_digest` / `digest` calls remain inside the voice path (not pulled to critical path) because digest mode is not always active and when inactive the original narration text is what the player sees.
- No task cancellation is needed for this story — if a background task from turn N is still running when turn N+1 starts, it completes harmlessly (per ADR race condition analysis).
- The `--sync-pipeline` flag is development-only and does not need to be documented for end users.

## Key Files

| File | Role |
|------|------|
| `sidequest/orchestrator.py` (lines 630-702) | Primary refactor target — `handle_player_input()` and the inline pipeline blocks |
| `sidequest/orchestrator.py` (lines 704-743) | `_process_voice_narration()` — called by `_bg_voice()` |
| `sidequest/main.py` | CLI flag registration (`--sync-pipeline`) |
| `docs/adr-background-first-pipeline.md` | ADR defining the pattern and rationale |
| `tests/test_orchestrator.py` | Existing orchestrator tests — extend with background pipeline tests |

## Workflow: TDD

This story uses TDD workflow:

1. **Red:** Write tests for each `_bg_*` method in isolation, the background task firing in `handle_player_input`, the sync-pipeline flag behavior, and error isolation
2. **Green:** Extract methods and wire up `create_task` calls to pass all tests
3. **Refactor:** Clean up any duplication in the extracted methods, ensure consistent logging patterns across all four `_bg_*` methods
