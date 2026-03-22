---
parent: context-epic-33.md
workflow: tdd
---

# Story 33-11: End-to-end wiring — connect voice receive through STT through orchestrator through TTS response loop

## Business Context

Stories 33-1 through 33-7 build individual components. This story wires them together into a complete loop: player speaks → bot hears → Whisper transcribes → classifier filters → orchestrator responds → TTS speaks → player hears. Without this wiring, the components exist in isolation.

This is the "it works" story. After this, a player can speak into the Discord voice channel and hear the Narrator respond.

## Technical Guardrails

### Key files to modify

| File | Role |
|------|------|
| `sidequest/discord/bot.py` | Wire VoiceReceiver, WhisperTranscriber, AudioBuffer, TranscriptRouter, ThinkingSounds, and VoicePipelineTelemetry into SidequestBot's lifecycle |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/discord/bot.py` lines 248-268 | `init_voice()` and `wire_voice_to_orchestrator()` — the existing pattern for wiring voice output. Voice input wiring follows the same pattern |
| `sidequest/discord/bot.py` lines 321-369 | `on_ready()` — voice auto-join happens here. Voice input starts listening after joining |
| `sidequest/discord/voice_receiver.py` | (33-1) Audio capture |
| `sidequest/discord/audio_buffer.py` | (33-3) VAD + debounce |
| `sidequest/discord/whisper_transcriber.py` | (33-2) STT |
| `sidequest/discord/transcript_router.py` | (33-4) Routing to orchestrator |
| `sidequest/discord/utterance_classifier.py` | (33-7) Three-tier classification |
| `sidequest/discord/thinking_sounds.py` | (33-8) Audio filler |
| `sidequest/discord/voice_telemetry.py` | (33-10) Pipeline timing |

### Patterns to follow

- **Mirror the voice output wiring.** `init_voice()` creates `DiscordVoiceAdapter` and `wire_voice_to_orchestrator()` connects it. Create `init_voice_input()` that creates VoiceReceiver + WhisperTranscriber + AudioBuffer + TranscriptRouter, and `wire_voice_input()` that connects them.
- **Start listening after voice join.** In `on_ready()`, after `join_voice_channel()` succeeds, call `voice_receiver.start_listening()`.
- **Callback chain.** Wire the components via callbacks or async queues:
  ```
  VoiceReceiver.on_audio → AudioBuffer.feed
  AudioBuffer.on_utterance → WhisperTranscriber.transcribe
  WhisperTranscriber.on_transcript → TranscriptRouter.route
  TranscriptRouter.on_game_action → ThinkingSounds.play_random + orchestrator.handle_player_input
  ```
- **Graceful degradation.** If any component fails to initialize (e.g., mlx-whisper model download fails), log the error and continue without voice input. Text input still works.
- **Shutdown cascade.** `end_session()` shuts down voice input components in reverse order.

### What NOT to touch

- `sidequest/orchestrator.py` — No changes. Voice input enters via existing `handle_player_input()`.
- `sidequest/discord/voice_adapter.py` — Output side unchanged.
- Individual component internals (33-1 through 33-8) — this story only wires them together.

## Scope Boundaries

### In scope

- Add `init_voice_input()` method to `SidequestBot` — creates all voice input components
- Add `wire_voice_input()` method — connects components via callback chain
- Modify `on_ready()` to start voice input after voice channel join
- Modify `end_session()` / `shutdown_voice()` to clean up voice input components
- Connect VoiceReceiver → AudioBuffer → WhisperTranscriber → TranscriptRouter → Orchestrator
- Connect ThinkingSounds to play when a game action is detected
- Connect VoicePipelineTelemetry to instrument each stage
- Graceful degradation: voice input failure doesn't break text input

### Out of scope

- New component logic (all components are built in prior stories)
- CLI flags for enabling/disabling voice input (hardcode enabled for now)
- Configuration file for voice input settings (use constructor defaults)

## AC Context

- **AC1:** After bot joins voice channel, voice input is active — `VoiceReceiver` is listening
- **AC2:** When a player speaks, the full pipeline executes: audio → buffer → VAD → transcribe → classify → route → respond
- **AC3:** The narrator's TTS response plays in the voice channel after the orchestrator responds
- **AC4:** Thinking sounds play between transcript completion and narrator response
- **AC5:** Pipeline telemetry logs per-stage timing for each utterance
- **AC6:** If voice input initialization fails, the bot continues working with text-only input
- **AC7:** `end_session()` cleanly shuts down all voice input components
- **AC8:** Integration test: play a pre-recorded WAV file through the pipeline and verify a narrator response is generated (can mock the voice channel but should use real Whisper if available)
