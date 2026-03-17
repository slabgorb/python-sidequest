---
story_id: "5-5"
jira_key: null
epic: "5"
workflow: "tdd"
---
# Story 5-5: AudioQueue — async background audio processing

## Story Details
- **ID:** 5-5
- **Title:** AudioQueue — async background audio processing
- **Points:** 2
- **Priority:** p1
- **Workflow:** tdd
- **Stack Parent:** 5-4 (feat/5-4-librarybackend-curated-audio-from-genre-packs)
- **Repos:** sidequest

## Story Context

**Dependency Chain:**
```
5-1: AudioCue model
  ├─ 5-2: AudioInterpreter
  ├─ 5-3: AudioMixer
  │   └─ 5-4: LibraryBackend
  │       └─ 5-5: AudioQueue (this story)
  │           └─ 5-6: Orchestrator hookup
  └─ 5-8: Creature voices
  └─ 5-9: MusicGen backend
      └─ 5-10: ModelMemoryManager
```

**Task:** Implement AudioQueue as an async background task processor for audio operations. This queue will enable non-blocking audio playback, scene transitions, and playlist management. The queue integrates with LibraryBackend (5-4) to manage playback state without blocking the game loop.

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-16T19:03:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T14:54:00Z | 2026-03-16T19:01:00Z | - |
| review | 2026-03-16T19:01:00Z | 2026-03-16T19:03:00Z | ~2m |
| finish | 2026-03-16T19:03:00Z | - | - |

## Acceptance Criteria
- [ ] AudioQueue class with async task queue (using asyncio.Queue)
- [ ] Support enqueue operations: play, stop, crossfade, loop
- [ ] Integration with LibraryBackend for audio track loading
- [ ] Background worker processes queue without blocking main game loop
- [ ] Proper error handling for missing audio files
- [ ] Tests cover: enqueue, dequeue, error conditions, integration with mixer

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

- **Gap** (non-blocking): `_process_cue` is synchronous — `backend.resolve()` and `mixer.play()` will block the event loop with real pygame/filesystem I/O. Wrap in `asyncio.to_thread()` before 5-6 hookup.
- **Gap** (non-blocking): `notify_channel_done("sfx")` called immediately after `play()` (queue.py:109-110) — un-ducks music before SFX finishes. Needs duration-based callback or polling for production use.
- **Gap** (non-blocking): `enqueue()` has no guard on `_stopping` flag — race window where cues enqueued after `stop()` are orphaned.
- **Gap** (non-blocking): Priority test (`test_higher_priority_cue_processed_first`) is vacuous — asserts `call_count == 2` but doesn't verify processing order.
- **Gap** (non-blocking): No test coverage for `enqueue()` before `start()`, `CancelledError` path, or music-cue-does-not-trigger-notify_channel_done.
- **Improvement** (non-blocking): Unused imports in test file (AsyncMock, call, patch) — lint failure.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
