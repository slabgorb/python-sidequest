# E46: Custom Client: Voice Input -- Epic Context

## 1. Epic Overview

E46 delivers push-to-talk voice input: hold a key, speak a game action, release — the game receives a text action. This is the input side of the walkie-talkie model. Without it, players must type every action, which breaks immersion during live sessions. With it, "I charge the archer and tackle him off the ledge" is spoken naturally and arrives at the server as a clean transcript within 3 seconds.

The implementation reuses `WhisperTranscriber` and `convert_audio()` from `sidequest/discord/whisper_transcriber.py` without modification. The only new work is: local mic capture via `sounddevice`, a push-to-talk key binding in Qt, and a transcript display widget for player verification before submission.

**This epic does NOT include WebRTC voice chat (E49).** In MVP without group voice, push-to-talk is voice-to-text only. The mic is captured locally; the audio never goes to the network. The walkie-talkie routing (muting local mic from WebRTC group voice during PTT) is an E49 concern.

**Platform note:** On macOS, `WhisperTranscriber` uses `mlx-whisper` (Metal acceleration). On Windows, it uses `faster-whisper` (CPU via CTranslate2, or CUDA). The STT wiring story (46-2) must handle both backends.

### What "Done" Looks Like

- Player holds a configurable push-to-talk key (default: Space bar or Right Alt); audio is captured from the local microphone via `sounddevice`
- On release, audio is passed to `WhisperTranscriber.transcribe()` (or the Windows equivalent) and produces a `Transcript`
- The transcript text appears in a verification widget in the input bar; player can edit or confirm
- On confirm (Enter or auto-submit after timeout), the transcript is sent to the server as a `PLAYER_ACTION` message
- Failure modes are handled: no microphone, transcription timeout, empty transcript — all fall back to text input without crashing

## 2. Dependencies

### Hard Dependencies

| Dependency | File | Status | Why |
|---|---|---|---|
| `WhisperTranscriber` + `convert_audio()` | `sidequest/discord/whisper_transcriber.py` | Done | Reused unchanged for macOS Metal STT |
| `sounddevice` library | `pyproject.toml` | Must be added | Mic capture on macOS and Windows |
| `QShortcut` / Qt key binding | PySide6 | Available | Push-to-talk key detection in Qt |
| Client shell + input bar | `sidequest/client/app.py`, `sidequest/client/input_bar.py` | E42 | PTT key binding and transcript display require the client window to exist |
| `GameServer` WebSocket connection | `sidequest/client/connection.py` | E50/E42 | Transcript is sent as `PLAYER_ACTION` over the existing WebSocket |

### Downstream Dependents

| Epic | What It Needs from E46 |
|---|---|
| E45 (Audio) Story 45-5 | PTT key-down/key-up events are consumed by `AudioCoordinator` for TTS pause/resume |
| E49 (WebRTC Voice) | PTT key-down triggers mic mute-from-group-voice in `MicRouter` — that logic lives in E49, but it depends on the PTT event interface established here |

### External Dependencies

| Dependency | Version | Why |
|---|---|---|
| `sounddevice` | Latest stable | Cross-platform mic capture using PortAudio |
| `mlx-whisper` | Already in deps (macOS) | Metal-accelerated STT on Apple Silicon |
| `faster-whisper` | Add to deps (Windows) | CPU/CUDA STT on Windows |
| `numpy` | Already in deps | Audio format conversion in `convert_audio()` |
| `scipy` | Already in deps | Resampling in `convert_audio()` |

## 3. Design Decisions

### 3.1. WhisperTranscriber Reused Unchanged

`WhisperTranscriber` takes a `numpy.ndarray` (16kHz mono float32) and returns a `Transcript`. The only difference from Discord usage is the audio source: Discord's `Sink.write()` is replaced by `sounddevice.rec()`. `convert_audio()` handles format conversion. Zero changes to `whisper_transcriber.py`.

### 3.2. Windows: faster-whisper as Fallback

`mlx-whisper` is macOS only (requires Metal). On Windows, use `faster-whisper` (CTranslate2). Both produce the same output format. Create a thin `WhisperBackend` abstraction in `sidequest/client/stt.py` that selects the correct backend at runtime based on platform (`sys.platform`). The `transcribe(audio: np.ndarray)` interface is identical.

### 3.3. Push-to-Talk Key Binding in Qt

Use `QShortcut` with `Qt.Key_Space` (or user-configurable key). `QShortcut` with `context=Qt.ApplicationShortcut` fires globally within the application window. On `activated`, start capture. On `activatedAmbiguously` (key held), continue capture. Release detection requires `QKeyEvent` filtering or monitoring `key_hold` state — use `QShortcut` for press, `QKeyEvent.KeyRelease` for release.

Alternative: use `inputBar.keyPressEvent` override for the input bar widget. This is simpler but only works when the input bar has focus. Recommendation: `QShortcut` at application level so PTT works regardless of which widget is focused.

### 3.4. Transcript Verification Before Submission

After transcription, the transcript text populates a `QLineEdit` in the input bar. The player can see it, edit it, and press Enter to submit. Auto-submit after 3 seconds if the player does not edit (configurable preference). This satisfies FR42 ("Client displays the transcript for the player to verify") without requiring an explicit confirmation click every time.

### 3.5. Audio Buffer Collection

`sounddevice.rec()` is blocking and requires knowing duration in advance. For PTT (variable duration), use `sounddevice.InputStream` with a callback that appends audio chunks to a `bytearray` buffer. On PTT release, stop the stream and pass the buffer to `convert_audio()`.

## 4. Story Breakdown

| Story | Pts | Priority | Description |
|---|---|---|---|
| 46-1 | 2 | P1 | Local mic capture via `sounddevice` with push-to-talk key binding |
| 46-2 | 3 | P1 | Wire `WhisperTranscriber` for push-to-talk STT (CPU/CUDA/Metal) |
| 46-3 | 2 | P1 | Transcript display and verification UI |

**Total: 7 points**

## 5. Risk & Mitigation

| Risk | Severity | Mitigation |
|---|---|---|
| `sounddevice` mic permission denied on macOS | Medium | Wrap `sounddevice.InputStream()` in try/except; display a clear error ("Microphone access denied — check System Preferences"). Fall back to text-only input. |
| `sounddevice` PortAudio not found on Windows | Medium | Add `sounddevice` to the PyInstaller bundle with PortAudio DLL. Document in packaging instructions. |
| PTT key conflicts with game input (Space in text field) | Medium | Disable PTT key shortcut when the text input widget has focus. Switch to `QShortcut` context-awareness or use a less common key (Right Alt, F2) as default. |
| WhisperTranscriber model not downloaded yet | Medium | On first PTT use, show "Downloading Whisper model... (~1.5GB)" progress indicator. Transcription begins after download completes. |
| `mlx-whisper` not available on Windows | High | This is expected — use `faster-whisper` on Windows. The `WhisperBackend` abstraction in Story 46-2 handles this by platform. |
| Empty transcript from background noise | Low | Check `transcript.text.strip()`. If empty, do not submit or populate the input bar. Show a subtle "No speech detected" status message. |
| PTT held too long causes huge audio buffer | Low | Cap buffer at 30 seconds. After 30 seconds of continuous PTT, warn the player and stop capture. |

## 6. Testing Strategy

- **Unit tests for `WhisperBackend`:** Mock `mlx_whisper` and `faster_whisper`. Verify platform-aware backend selection. Verify `transcribe()` returns a `Transcript` with the correct `text` from either backend.
- **Unit tests for `convert_audio()`:** Already tested in `tests/` from the Discord implementation. Verify the same path works with `sounddevice` input format (48kHz stereo int16 → 16kHz mono float32).
- **Unit tests for PTT state machine:** Verify that key-down starts the audio buffer, key-up stops capture and triggers transcription, empty audio skips transcription.
- **Widget tests for transcript display:** Verify that a `Transcript` with `text="I charge the archer"` populates the `QLineEdit` with that text. Verify that pressing Enter calls `connection.send_action()`.
- **Integration test (manual):** On the dev machine, hold PTT, say "I examine the door", release, verify transcript appears within 3 seconds, confirm submission sends a `PLAYER_ACTION` to the server.
- **No-mic fallback test:** Simulate `sounddevice.InputStream()` raising `PortAudioError`. Verify the client displays an error message and text input remains functional.
