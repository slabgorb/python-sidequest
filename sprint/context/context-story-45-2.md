---
parent: 45-context.md
workflow: tdd
---
# Story 45-2: Wire LocalVoiceAdapter and TTS pipeline to client

## Business Context

The Narrator's voice is the soul of the illustrated-book experience. Without TTS, narration is read silently — it becomes a chat app with pretty CSS. `LocalVoiceAdapter` already exists for exactly this purpose and is used by the TUI. The custom client replaces the TUI's terminal-side playback with an identical call path. This story establishes the `handle_voice_text()` handler in the client that receives a `VOICE_TEXT` message from the server and synthesizes + plays the narration via the local TTS engine.

## Technical Guardrails

- **Create/Modify:** `sidequest/client/local_audio.py` — add `LocalAudioClient` class (or extend the existing client module). It holds `LocalVoiceAdapter`, `VoiceRouter`, and a `SynthesisStream` (or direct engine reference). On `handle_voice_text(payload)`:
  1. For each segment in `payload["segments"]`: call `VoiceRouter.route(text)` to get `list[tuple[str, VoicePreset]]`
  2. For each `(text, preset)` pair: synthesize via the active TTS engine using `SynthesisEngine.synthesize(text, preset)`
  3. Stream the resulting `AudioSegment` objects to `LocalVoiceAdapter.stream_voice()`
- **Engine selection at startup:** The client selects the TTS engine based on platform and what's installed. Priority: Kokoro → XTTS → Piper → None (text-only fallback). The engine is instantiated once at startup and passed to `LocalAudioClient`.
- **`LocalVoiceAdapter.warm_up()`** must be called at client startup (in `sidequest/client/app.py`) before any `VOICE_TEXT` message can be processed.
- **Graceful degradation (NFR10):** If `LocalVoiceAdapter` is not connected (warm_up failed), `handle_voice_text()` logs a warning and returns without raising. Narration text is already displayed in the narrative panel — audio is supplementary.
- **Do not modify:** `LocalVoiceAdapter`, `VoiceRouter`, `SynthesisStream`, any TTS engine. This story is wiring only.
- **Pattern:** Follow `music_director.py` `_call_claude()` for the executor pattern. Follow `LocalVoiceAdapter.stream_voice()` — it accepts `AsyncIterator[AudioSegment]`. Build an async generator from the synthesized segments.

## Scope Boundaries

**In scope:**
- `LocalAudioClient.handle_voice_text()` implementing the synthesis-to-playback path
- `LocalVoiceAdapter.warm_up()` called at client startup
- Engine selection logic (platform-aware priority)
- Graceful degradation if warm_up fails
- Tests verifying the full call path with mocked TTS engine

**Out of scope:**
- Whisper TTS routing (Story 44-4 — uses this same path but is wired separately for audience targeting)
- Volume control for TTS (Story 45-4)
- TTS ducking during WebRTC voice (Story 45-5)
- TTS model download/installation (out of scope for any single story — handled by E48 distribution)

## AC Context

1. **`VOICE_TEXT` triggers TTS playback:** When the client receives a `VOICE_TEXT` message with `{"segments": [{"text": "The merchant greets you.", "preset_name": "narrator"}]}`, `LocalAudioClient.handle_voice_text()` calls the TTS engine and `LocalVoiceAdapter.stream_voice()` with the synthesized audio. No exception is raised.

2. **`VoiceRouter` maps speaker names to presets:** If a segment has `preset_name="innkeeper"`, the handler calls `VoiceRouter` to resolve the preset from the `VoicePresetRegistry`. Unknown preset names fall back to the narrator preset.

3. **Multiple segments play sequentially:** Given `{"segments": [{"text": "Kael speaks.", ...}, {"text": "The Narrator responds.", ...}]}`, both segments are synthesized and played in order. The second segment begins only after the first finishes playback.

4. **Graceful degradation if not connected:** If `LocalVoiceAdapter.is_connected` is `False`, `handle_voice_text()` logs `"TTS unavailable — skipping voice playback"` and returns without raising `RuntimeError` or crashing the client.

5. **No blocking the Qt event loop:** `handle_voice_text()` is an async coroutine. It does not block the Qt main thread. TTS synthesis runs in a thread executor. `LocalVoiceAdapter.stream_voice()` uses `asyncio.sleep()` for non-blocking playback pacing.

## Assumptions

- `LocalVoiceAdapter` is importable from `sidequest.voice.local_adapter`
- `VoiceRouter` and `VoicePresetRegistry` are importable from `sidequest.voice`
- A `SynthesisEngine` subclass is available on the target platform (at minimum Piper for all platforms)
- `MessageType.VOICE_TEXT` is defined in `sidequest/server/protocol.py` (E41)
- The client's WebSocket message dispatcher routes `VOICE_TEXT` messages to `LocalAudioClient.handle_voice_text()`
