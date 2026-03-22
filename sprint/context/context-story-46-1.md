---
parent: 46-context.md
workflow: tdd
---
# Story 46-1: Local mic capture via sounddevice with push-to-talk key binding

## Business Context

Push-to-talk is the explicit, reliable alternative to utterance classification. The player holds a key; the game listens. Releases the key; the game processes. No ambiguity, no false positives, no background noise submissions. This story establishes the capture mechanism — mic audio into a buffer while the PTT key is held — without yet involving transcription. It also defines the PTT event interface that `AudioCoordinator` (Story 45-5) and `MicRouter` (E49) will subscribe to.

## Technical Guardrails

- **Create:** `sidequest/client/mic_router.py` — `MicRouter` class. Manages the `sounddevice.InputStream` lifecycle: open on PTT key down, close on PTT key up, accumulate audio chunks into `self._buffer: bytearray`.
- **`MicRouter` interface:**
  ```python
  class MicRouter:
      def on_ptt_pressed(self) -> None:  # Called by Qt key handler
      def on_ptt_released(self) -> None  # Called by Qt key handler; returns audio bytes
      def get_audio_buffer(self) -> bytes  # Raw PCM bytes for transcription
      on_ptt_start: Callable[[], None] | None  # Event hook for AudioCoordinator
      on_ptt_end: Callable[[], None] | None    # Event hook for AudioCoordinator
  ```
- **`sounddevice.InputStream` parameters:** `samplerate=48000, channels=1, dtype="int16"`. Mic audio at 48kHz mono int16 matches `convert_audio()`'s default `src_rate=48000, channels=1` (adjust channels param accordingly). The callback appends `indata.tobytes()` to `self._buffer`.
- **PTT key binding in Qt:** In `sidequest/client/input_bar.py` (or `app.py`), override `keyPressEvent` and `keyReleaseEvent`. On the configured PTT key (default: `Qt.Key_Space` when input field does not have focus, or configurable via `client_prefs.json`): call `mic_router.on_ptt_pressed()` / `mic_router.on_ptt_released()`. Auto-repeat key events (held key) must be filtered — check `event.isAutoRepeat()` and ignore those.
- **Buffer cap:** If PTT is held for more than 30 seconds, stop capture, log a warning, and call `on_ptt_released()` automatically.
- **Add to `pyproject.toml`:** `sounddevice` as a project dependency.
- **Graceful failure:** Wrap `sounddevice.InputStream()` in try/except `sd.PortAudioError`. On failure, set `self._available = False` and emit a user-visible warning. PTT key binding remains active (key events fire) but `on_ptt_pressed()` is a no-op when not available.

## Scope Boundaries

**In scope:**
- `MicRouter` class with PTT press/release lifecycle
- `sounddevice.InputStream` audio capture into `bytearray` buffer
- Qt key binding (press/release, auto-repeat filtering)
- 30-second buffer cap
- `PortAudioError` graceful handling
- `sounddevice` added to `pyproject.toml`
- Tests for PTT state machine (no mic hardware required — mock `sounddevice`)

**Out of scope:**
- Whisper transcription (Story 46-2)
- Transcript display (Story 46-3)
- Mic mute from WebRTC group voice (E49 — `MicRouter` has the interface but `voice_chat` is not yet wired)
- TTS pause during PTT (Story 45-5 subscribes to PTT events from this story)

## AC Context

1. **PTT key press starts capture:** When the PTT key is pressed (and not auto-repeat), `MicRouter.on_ptt_pressed()` is called. `sounddevice.InputStream` opens with `samplerate=48000, channels=1, dtype="int16"`. The internal `_buffer` is cleared.

2. **Audio chunks accumulate during hold:** While PTT is held, the `sounddevice` callback appends audio chunks to `_buffer`. After 1 second of mic input, `len(mic_router.get_audio_buffer()) > 0`.

3. **PTT key release stops capture:** When the PTT key is released, `MicRouter.on_ptt_released()` is called. The `InputStream` is stopped. `get_audio_buffer()` returns the accumulated bytes.

4. **Auto-repeat key events filtered:** If the OS fires repeated `keyPressEvent` calls while PTT is held, `MicRouter.on_ptt_pressed()` is called only once (on the first non-auto-repeat event). `event.isAutoRepeat()` check prevents duplicate starts.

5. **30-second cap:** If PTT is held for more than 30 seconds without release, the `MicRouter` automatically stops capture and invokes `on_ptt_released()`. A warning is logged. The buffer contains the first 30 seconds of audio.

6. **PortAudioError handled gracefully:** When `sounddevice.InputStream()` raises `PortAudioError`, `MicRouter._available` is set to `False`. Subsequent `on_ptt_pressed()` calls are no-ops. A user-visible error message is emitted (e.g., via a signal or callback to the UI layer).

7. **PTT event hooks fire:** `mic_router.on_ptt_start` (if set) is called when capture begins. `mic_router.on_ptt_end` (if set) is called when capture ends. These hooks are used by `AudioCoordinator` (Story 45-5).

## Assumptions

- `sounddevice` is available on both macOS and Windows via PortAudio
- The client window is the active application when PTT is used (key events reach the Qt event loop)
- `Qt.Key_Space` as default PTT key is acceptable for development; configurable key support can be added in Story 46-3 as part of the transcript UI
- The PTT key must not fire when the text input `QLineEdit` has focus (to allow typing spaces); implement by checking `QApplication.focusWidget()` in the key handler
