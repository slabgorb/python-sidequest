---
parent: context-epic-33.md
workflow: tdd
---

# Story 33-3: VAD and debounce — silence detection with configurable group debounce window

## Business Context

Without VAD (Voice Activity Detection), the system doesn't know when a player has finished speaking. Without the debounce window, the system would fire a transcription request after every brief pause — even mid-sentence. Together, VAD + debounce create the natural "the table has settled, time to respond" rhythm that makes voice interaction feel like talking to a real DM.

The debounce window is particularly important for this group: players discuss strategy ("Should we go left?"), react to narration ("That was awesome!"), and chat between turns. The debounce window lets the table chatter settle before the Narrator considers responding.

## Technical Guardrails

### Key files to create

| File | Role |
|------|------|
| `sidequest/discord/audio_buffer.py` | Per-user audio accumulation with silence detection + group debounce |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/discord/voice_receiver.py` | (33-1) Provides per-user audio chunks. AudioBuffer consumes these |
| `sidequest/discord/whisper_transcriber.py` | (33-2) AudioBuffer emits complete utterances to the transcriber |
| `sidequest/game/playback_scheduler.py` | Reference for timer-based scheduling patterns in the codebase |

### Patterns to follow

- **RMS energy for silence detection.** Compute `np.sqrt(np.mean(audio_chunk.astype(float)**2))`. Compare against a threshold (configurable, default ~500 for 16-bit PCM). If below threshold for `silence_duration_ms` (default 1500ms), the utterance is complete.
- **Per-user state machine.** Each user's buffer has states: `idle` → `speaking` → `silence_detected` → `utterance_complete`. State transitions are driven by audio energy.
- **Group debounce as a separate timer.** After ANY user's utterance completes, start/reset a group debounce timer (default 3 seconds). When the timer fires AND no user is currently speaking, emit all pending utterances as a batch.
- **Configurable thresholds.** Expose `silence_threshold`, `silence_duration_ms`, and `debounce_window_ms` as constructor parameters with sensible defaults.

### What NOT to touch

- `sidequest/discord/voice_receiver.py` — Consume its output, don't modify it
- `sidequest/orchestrator.py` — No changes
- Transcript routing (33-4)
- Three-tier classification (33-7)

## Scope Boundaries

### In scope

- Create `AudioBuffer` class with per-user audio accumulation
- Implement energy-based silence detection (RMS threshold)
- Implement per-user state machine (idle → speaking → silence → complete)
- Implement group debounce window (configurable, default 3s)
- Emit complete utterances via callback or async queue
- Configurable silence threshold, silence duration, and debounce window
- Handle edge cases: user starts speaking again during debounce (reset timer)

### Out of scope

- WebRTC VAD or ML-based voice activity detection (future enhancement)
- Push-to-talk mode (future enhancement)
- Audio format conversion (handled in 33-2)
- Whisper transcription (33-2)
- Self-hearing prevention (33-6 — AudioBuffer doesn't filter, it receives pre-filtered data)

## AC Context

- **AC1:** `AudioBuffer` accumulates audio chunks for a given user ID
- **AC2:** When a user stops speaking (energy below threshold for `silence_duration_ms`), the buffer emits the complete utterance
- **AC3:** Group debounce: after all users are silent for `debounce_window_ms`, all pending utterances are emitted as a batch
- **AC4:** If a user resumes speaking during the debounce window, the timer resets
- **AC5:** Silence threshold, silence duration, and debounce window are configurable via constructor parameters
- **AC6:** Empty utterances (silence-only) are discarded, not emitted
- **AC7:** Unit tests verify state transitions: idle → speaking → silence → complete, with controllable mock audio data
