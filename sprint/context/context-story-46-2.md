---
parent: 46-context.md
workflow: tdd
---
# Story 46-2: Wire WhisperTranscriber for push-to-talk STT (CPU/CUDA/Metal)

## Business Context

The walkie-talkie promise requires that "hold key, speak, release" produces a game action within 3 seconds. That 3-second budget is mostly Whisper — the STT engine. On Keith's M3 Max, `mlx-whisper` uses Metal acceleration and hits this target comfortably. On Windows PCs (all other players), `faster-whisper` (CTranslate2 CPU inference) is the fallback — slower but still within budget for 10-15 second speech clips. This story wires the audio buffer from `MicRouter` into the appropriate Whisper backend, producing a `Transcript` that the client can display and submit.

## Technical Guardrails

- **Create:** `sidequest/client/stt.py` — `WhisperBackend` thin abstraction.
  ```python
  class WhisperBackend:
      async def transcribe(self, audio: np.ndarray) -> Transcript: ...
      async def warm_up(self) -> None: ...
      async def shutdown(self) -> None: ...
  ```
  - On `sys.platform == "darwin"`: delegate to `WhisperTranscriber` from `sidequest/discord/whisper_transcriber.py` (mlx-whisper, unchanged).
  - On Windows/Linux: use `faster-whisper` directly — wrap in the same executor pattern as `WhisperTranscriber._transcribe_sync()`.
- **`convert_audio()` for format conversion:** After `MicRouter.on_ptt_released()`, call `convert_audio(pcm_bytes, src_rate=48000, channels=1, target_rate=16000)` from `sidequest/discord/whisper_transcriber.py`. This produces the `np.ndarray` ready for Whisper. Do not modify `convert_audio()`.
- **Integration in `MicRouter` or client dispatcher:** In `sidequest/client/mic_router.py` (or a new `PTTHandler`), after `on_ptt_released()`: get the buffer, call `convert_audio()`, call `await backend.transcribe(audio, user_id=0)` (user_id is irrelevant for local STT — use 0). Emit the `Transcript` to Story 46-3's display handler.
- **Add to `pyproject.toml`:** `faster-whisper` as an optional dependency (Windows users) or platform-conditional. macOS users do not need it.
- **`WhisperTranscriber.warm_up()` on startup:** Call at client startup to pre-load the model. On macOS this loads into Metal; on Windows this loads into CPU/GPU. First transcription after warm_up is fast; without warm_up it is slow.
- **Model download on first use:** If the Whisper model is not cached, `mlx-whisper` downloads it automatically (~1.5GB for large-v3). Add a progress indicator in the client when warm_up takes more than 2 seconds.
- **Do not modify:** `WhisperTranscriber`, `convert_audio()`. This story is wiring only.
- **Windows CUDA support:** `faster-whisper` uses CUDA automatically if a CUDA-capable GPU is available. No explicit configuration needed — it detects at runtime.

## Scope Boundaries

**In scope:**
- `WhisperBackend` platform-aware abstraction in `sidequest/client/stt.py`
- macOS: delegates to existing `WhisperTranscriber`
- Windows: `faster-whisper` CPU/CUDA implementation
- `convert_audio()` call between `MicRouter` buffer and Whisper input
- `warm_up()` call at client startup
- Tests for both backends (mocked — no hardware required)

**Out of scope:**
- Transcript display (Story 46-3)
- Real-time streaming transcription (PTT is push-and-release, not real-time)
- Linux STT support (no current player need)
- Speaker identification or emotion detection

## AC Context

1. **macOS uses mlx-whisper:** On `sys.platform == "darwin"`, `WhisperBackend()` wraps `WhisperTranscriber`. Calling `await backend.transcribe(audio, user_id=0)` calls `WhisperTranscriber.transcribe(audio, 0)` and returns its `Transcript`.

2. **Windows uses faster-whisper:** On `sys.platform == "win32"`, `WhisperBackend()` instantiates a `faster-whisper` `WhisperModel`. Calling `await backend.transcribe(audio, user_id=0)` runs transcription in a thread executor and returns a `Transcript` with the recognized text.

3. **`convert_audio()` converts mic format:** Given raw PCM bytes from `MicRouter.get_audio_buffer()` at 48kHz mono int16, `convert_audio(pcm_bytes, src_rate=48000, channels=1)` returns a `np.float32` array at 16kHz ready for Whisper input.

4. **Transcript produced within 3 seconds (macOS):** For a 5-10 second audio clip on the M3 Max, `WhisperBackend.transcribe()` returns within 3 seconds from when the audio buffer is submitted. (Not a hard test assertion — a timing benchmark in the test suite with a tolerance.)

5. **Warm-up pre-loads model:** After `await backend.warm_up()`, a subsequent `transcribe()` call does not trigger a model load delay. The model is already in memory/VRAM.

6. **Empty audio returns empty transcript:** Given `convert_audio()` of a buffer containing only silence (no speech), `backend.transcribe()` returns a `Transcript` with `text=""`. The caller (Story 46-3) handles this by not submitting an empty action.

7. **faster-whisper missing on macOS:** If `faster-whisper` is not installed on macOS (expected), `WhisperBackend` does not import it on macOS. The `sys.platform` check gates the import.

## Assumptions

- Story 46-1 is complete: `MicRouter.get_audio_buffer()` returns raw PCM bytes
- `WhisperTranscriber` from `sidequest/discord/whisper_transcriber.py` is importable from `sidequest/client/stt.py` without circular imports
- `mlx-whisper` is already in `pyproject.toml` as a dependency (check before adding)
- `faster-whisper` is a new dependency — add to `pyproject.toml` as optional or platform-conditional
- The Whisper large-v3 model is the recommended model; allow `model_size` to be configurable via `client_prefs.json` for slower machines
