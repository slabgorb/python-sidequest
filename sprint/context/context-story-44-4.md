---
parent: 44-context.md
workflow: tdd
---
# Story 44-4: Whisper TTS — private narration audio to one client only

## Business Context

The charm-break moment from the PRD's Journey 3 requires this story: "The Narrator's voice whispers to the charmed player alone — TTS that only plays in their headphones: 'The fog lifts from your mind. You see her clearly now.' The other players hear nothing." Text-only whispers are powerful; audio whispers are unforgettable. This story wires the server's whisper routing into per-client `VOICE_TEXT` delivery so only the target player's local TTS engine synthesizes and plays the audio.

## Technical Guardrails

- **Modify:** `sidequest/server/app.py` — `deliver_turn_result()`. After sending `NARRATION` messages, iterate over whisper segments in the `segments` list. For each whisper segment (where `audience` is a non-None list), send a `VOICE_TEXT` message to each `player_id` in `audience` only. Non-audience players do not receive `VOICE_TEXT` for that segment.
- **`VOICE_TEXT` payload structure** (from ADR `protocol.py`): `{"segments": [{"text": "...", "preset_name": "narrator"}]}`. The TTS segment for a whisper uses the narrator voice preset — the Narrator is whispering to the player.
- **Modify:** `sidequest/client/local_audio.py` — `LocalAudioClient.handle_voice_text()`. When a `VOICE_TEXT` message arrives from the server, pass each segment's text through the local TTS pipeline: `VoiceRouter.route(text)` → `SynthesisStream` → `LocalVoiceAdapter.stream_voice()`. This is the same path used for regular narration TTS (Story 45-2), just triggered by `VOICE_TEXT` message type.
- **Do not modify:** `LocalVoiceAdapter`, `VoiceRouter`, `SynthesisStream`, `PerceptionRewriter`. All TTS infrastructure is unchanged; this story is routing only.
- **Pattern:** The server `send(player_id, msg_type, payload)` helper is already used for per-player routing. Whisper `VOICE_TEXT` is sent with the same call, targeted to the whisper recipient's `player_id`.
- **Silence on non-recipients:** Non-recipient clients do not receive a `VOICE_TEXT` message for whisper segments. Their audio experience is entirely unaffected — no mute, no duck, no gap.

## Scope Boundaries

**In scope:**
- Server routing: `VOICE_TEXT` sent only to whisper audience player_ids
- Client handling: `VOICE_TEXT` triggers local TTS synthesis and playback
- Test: two-player session, whisper targeted to player A — only player A's client receives `VOICE_TEXT`

**Out of scope:**
- Regular (non-whisper) narration TTS routing (Story 45-2)
- Volume control or ducking during whisper playback (Story 45-5)
- Whisper text rendering in the narrative panel (Story 44-3 — completed first)
- Changing TTS voice for whispers to a different preset (narrator voice is sufficient)

## AC Context

1. **Targeted `VOICE_TEXT` delivery:** Given a narration response containing one whisper segment with `audience=["player_kael"]` and two connected players (`player_kael` and `player_theron`), the server sends a `VOICE_TEXT` message to `player_kael`'s WebSocket and does not send any `VOICE_TEXT` to `player_theron`'s WebSocket for that segment.

2. **Non-whisper segments do not trigger `VOICE_TEXT` on the whisper path:** `VOICE_TEXT` for shared narration segments is handled by the regular TTS pipeline (Story 45-2). This story only handles the whisper-targeted routing. The two paths do not interfere.

3. **Client plays whisper audio:** When `player_kael`'s client receives a `VOICE_TEXT` message, `LocalAudioClient.handle_voice_text()` passes the text to the local TTS pipeline. The resulting audio plays through the local audio device. No exception is raised if TTS synthesis takes time (async, non-blocking).

4. **TTS failure is graceful:** If the TTS engine fails to synthesize (engine error, model not loaded), the whisper audio is silently skipped. The whisper text block is already visible in the narrative panel (Story 44-3) — the player still has the written version. Log a warning, do not crash the client.

5. **No audio bleed:** Player Theron's client receives no `VOICE_TEXT` for the whisper segment, produces no audio, and is not aware that any private audio was delivered to another player.

## Assumptions

- Story 44-3 is complete: whisper text blocks render before this story attempts whisper audio
- Story 45-2 is complete or in progress: `LocalVoiceAdapter` and TTS pipeline are wired to the client (the same code path is reused)
- `LocalVoiceAdapter.warm_up()` has been called at client startup — the audio device is open
- `VoiceRouter` and `SynthesisStream` are accessible from `local_audio.py` in the client package
