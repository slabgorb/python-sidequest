---
parent: 49-context.md
workflow: tdd
---
# Story 49-3: Walkie-talkie MicRouter (cut mic from group, route to STT on key hold)

## Business Context

This is the feature that required building the custom client. Discord's API cannot route a user's local mic away from the voice channel. The custom client controls the mic directly, making the walkie-talkie model possible.

When a player holds the push-to-talk key:
1. Their mic is silently muted in the WebRTC group channel (other players hear brief silence).
2. Their mic audio is captured to a local buffer.
3. They speak their game action.
4. They release the key.
5. The buffer is sent to local Whisper STT.
6. The transcript is sent to the server as a PLAYER_ACTION WebSocket message.
7. Their mic is unmuted back to the group channel.

Other players experience: brief silence (indistinguishable from a normal conversational pause, especially with noise-cancelling headphones). Nothing else. The action is private until the Narrator reveals it.

## Technical Guardrails

- **Create:** `sidequest/client/mic_router.py` — `MicRouter` class.
  - Constructor: `MicRouter(voice_chat: VoiceChat, transcriber: WhisperTranscriber, connection: GameConnection)`
  - `on_ptt_pressed()` — call `voice_chat.mute_local_mic()`, clear `_audio_buffer`.
  - `on_ptt_released()` — call `voice_chat.unmute_local_mic()`, convert buffer to numpy array via `convert_audio()`, await `transcriber.transcribe(audio)`, if transcript non-empty call `connection.send_action(transcript.text)`.
  - `feed_audio(pcm_bytes: bytes)` — append PCM bytes to `_audio_buffer` while PTT is held. Called by the mic capture callback.
  - Internal state: `_is_ptt_held: bool`, `_audio_buffer: bytearray`.

- **Modify:** `sidequest/client/input_bar.py` (or `app.py`) — wire the PTT key (`QShortcut`) to `mic_router.on_ptt_pressed()` and `on_ptt_released()`.
  - Default PTT key: configurable, default F5 or a dedicated macro key.
  - Show walkie-talkie indicator glowing in input bar while PTT is held.

- **Reuse:** `sidequest/discord/whisper_transcriber.py` — `WhisperTranscriber` and `convert_audio()` are imported directly. No modifications needed. On Windows, use `create_transcriber()` factory from Story 48-1 to get the platform-appropriate implementation.

- **Do NOT modify:** `WhisperTranscriber`, `VoiceChat`, or `GameConnection` interfaces. `MicRouter` is purely a coordinator.

## Scope Boundaries

**In scope:**
- `MicRouter` class with PTT state machine
- PTT key binding via `QShortcut` in the client
- Walkie-talkie indicator in input bar (glow while held — visual only, no audio indicator)
- Reuse of `WhisperTranscriber.transcribe()` and `convert_audio()`
- Action sent via `connection.send_action(text)` after release

**Out of scope:**
- Aside/secret note during PTT (text-only note field; PTT submits the spoken action as the public action)
- Push-to-talk for non-voice input (mic not available) — log warning, no crash
- Continuous STT without PTT (not the walkie-talkie model)
- Audio playback to player of their own transcript (text display is sufficient)

## AC Context

1. **PTT pressed → mic muted:** Calling `mic_router.on_ptt_pressed()` calls `voice_chat.mute_local_mic()` exactly once and sets `_is_ptt_held = True`. `_audio_buffer` is cleared.

2. **Audio captured while held:** `feed_audio(pcm_bytes)` appends bytes to `_audio_buffer` only when `_is_ptt_held` is True. Audio fed before PTT press or after release is ignored.

3. **PTT released → unmute + transcribe + send:** Calling `mic_router.on_ptt_released()` (with buffer containing 2 seconds of mock audio):
   - Calls `voice_chat.unmute_local_mic()`.
   - Calls `convert_audio(bytes(_audio_buffer))` to produce a numpy array.
   - Calls `transcriber.transcribe(audio)` and awaits the result.
   - If `transcript.text` is non-empty, calls `connection.send_action(transcript.text)`.

4. **Empty transcript not sent:** If `transcript.text.strip()` is empty (silence, noise), `send_action()` is NOT called. No empty action submitted to the server.

5. **PTT key wired:** In the client app, the configured PTT key triggers `on_ptt_pressed()` on key-down and `on_ptt_released()` on key-up. Holding the key does not repeat-fire `on_ptt_pressed()`.

6. **Walkie-talkie indicator:** The input bar's PTT icon/button changes visual state (e.g., glowing or highlighted) while PTT is held. Returns to normal state on release.

7. **No crash if voice chat unavailable:** If `VoiceChat` is not connected (voice peers not established), `on_ptt_pressed()` still proceeds with mic capture and STT. The action is still sent via WebSocket. Voice mute/unmute calls are no-ops if not connected.

## Assumptions

- `VoiceChat.mute_local_mic()` and `unmute_local_mic()` are synchronous and non-blocking (they pause/resume an audio track, not close a connection).
- The mic capture callback in `VoiceChat` (or `sounddevice`) can be wired to call `mic_router.feed_audio()` while PTT is held.
- `WhisperTranscriber.transcribe()` on macOS uses Metal and meets the < 3-second target for typical 5-10 second utterances. On Windows, `faster-whisper` on a gaming CPU (from Story 48-1) also meets the target.
- `convert_audio()` from `sidequest/discord/whisper_transcriber.py` works with the `sounddevice` mic capture format (48kHz stereo int16 PCM) unchanged.
