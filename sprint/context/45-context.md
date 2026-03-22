# E45: Custom Client: Audio Experience -- Epic Context

## 1. Epic Overview

E45 wires the existing audio infrastructure into the custom client. The headline: **this is mostly wiring, not building**. `LocalVoiceAdapter`, `AudioMixer`, all three TTS engines (Piper, XTTS, Kokoro), `VoiceRouter`, `SynthesisStream`, `AudioInterpreter`, and `MusicDirector` are all production-ready. The Discord bot was using `DiscordVoiceAdapter` (which resampled to Opus and streamed into Discord's voice channel). The custom client replaces that one adapter with the existing `LocalVoiceAdapter` that already plays audio locally.

The only genuinely new work is: (1) a WebSocket audio cue protocol so the server can tell clients when to change music or play SFX, and (2) a design decision for three-stream audio mixing — the custom client runs WebRTC group voice (E49), Narrator TTS, and music/SFX simultaneously, and `AudioMixer` was designed for two-stream ducking, not three.

**The non-negotiable experience goal:** Music is playing when the client connects. The Narrator's voice speaks through the player's headphones. SFX punctuate combat. Players control their own volume. No Discord voice channel to join. It just works.

### What "Done" Looks Like

- Server runs `AudioInterpreter` on each narration result and sends `AUDIO_CUE` messages over WebSocket
- Client receives `AUDIO_CUE` and triggers `AudioMixer` music/crossfade and SFX playback locally
- Client receives `VOICE_TEXT` and synthesizes TTS narration locally via `LocalVoiceAdapter` + genre voice presets
- Music, SFX, and TTS all play through the local audio device with no double-playback
- Volume sliders for music, SFX, and TTS appear in the audio status bar (bottom of client window)
- A documented and implemented strategy for three-stream ducking (group voice + TTS + music) is in place

## 2. Dependencies

### Hard Dependencies

| Dependency | File | Status | Why |
|---|---|---|---|
| `AudioMixer` | `sidequest/audio/mixer.py` | Done | 3-channel pygame.mixer backend; used directly in client |
| `AudioInterpreter` | `sidequest/audio/interpreter.py` | Done | Extracts `AudioCue` objects from narrative text |
| `LocalVoiceAdapter` | `sidequest/voice/local_adapter.py` | Done | Plays TTS PCM audio through local pygame.mixer |
| `VoiceRouter` | `sidequest/voice/router.py` | Done | Routes narration text to `(text, VoicePreset)` pairs |
| `SynthesisStream` | `sidequest/voice/stream.py` | Done | Async streaming TTS synthesis |
| Piper / XTTS / Kokoro engines | `sidequest/voice/piper.py`, `xtts.py`, `kokoro.py` | Done | TTS backends |
| `GameServer` + message protocol | `sidequest/server/app.py`, `protocol.py` | E41 | Server must exist to send `AUDIO_CUE` messages |
| `NarrativeView` + client shell | `sidequest/client/app.py` | E42 | Client must exist to receive and act on audio cue messages |

### Downstream Dependents

| Epic | What It Needs from E45 |
|---|---|
| E44 (Asymmetric Information) | Whisper TTS (Story 44-4) uses the same TTS pipeline wired in Story 45-2 |
| E46 (Voice Input) | Push-to-talk ducking behavior interacts with the three-stream mixing design from Story 45-5 |
| E49 (WebRTC Voice Chat) | WebRTC group voice is the third stream in the ducking design from Story 45-5 |

### External Dependencies

| Dependency | Why |
|---|---|
| `pygame.mixer` | `AudioMixer` and `LocalVoiceAdapter` both use pygame; bundled with client |
| Genre pack audio files (MP3/OGG) | Must be available on the client machine; distributed via HTTP on first connect (E43/E48) |
| TTS model files | Piper models bundled with client; XTTS/Kokoro downloaded on first use |

## 3. Design Decisions

### 3.1. Server Sends Audio Cues, Not Audio Data

The server runs `AudioInterpreter.interpret(narration_text, audio_config)` after each turn and sends `AUDIO_CUE` messages over WebSocket. The payload contains `mood`, `sfx_triggers`, and `music_track` — not audio bytes. Each client receives the same audio cue message and resolves it locally against its local genre pack audio files. This eliminates bandwidth concerns and allows per-player volume control.

### 3.2. AudioMixer is Used Unchanged

`AudioMixer` is instantiated in the client process, not on the server. The client's `LocalAudioClient` holds an `AudioMixer` instance and calls `mixer.crossfade()`, `mixer.play()`, and `mixer.set_volume()` in response to `AUDIO_CUE` messages. No changes to `AudioMixer` itself.

### 3.3. LocalVoiceAdapter + pygame for TTS

`LocalVoiceAdapter.stream_voice()` receives an async iterator of `AudioSegment` objects from `SynthesisStream` and plays each through `pygame.mixer`. The client must call `LocalVoiceAdapter.warm_up()` at startup to initialize the pygame mixer. This is the same path the TUI already uses — zero new code in the voice pipeline.

### 3.4. Three-Stream Ducking Design (Story 45-5 Must Resolve)

The PRD identifies this as an open design problem. The custom client runs three independent audio streams:
- **Stream 1:** WebRTC group voice (E49) — friends chatting, always-on
- **Stream 2:** Narrator TTS — local synthesis, triggered by turn results
- **Stream 3:** Music + SFX — local `AudioMixer`

The existing `AudioMixer` ducks music/ambience when SFX plays (`duck_level=0.3`). It does not know about WebRTC voice or TTS. Story 45-5 must design the full policy:
- Does music duck when a friend talks on WebRTC? (Recommendation: no — casual chat should not interrupt the soundtrack)
- Does TTS pause during PTT? (Recommendation: yes — you cannot listen and speak simultaneously)
- Does music duck during TTS? (Recommendation: yes — existing `AudioMixer` behavior; trigger on TTS start/stop events from `LocalVoiceAdapter.tts_state`)

### 3.5. Volume Controls are Per-Stream

Three sliders in the audio status bar: music, SFX/ambience, and TTS (narration voice). These map directly to `AudioMixer.set_volume("music", v)`, `AudioMixer.set_volume("sfx", v)`, and a new `tts_volume` property on `LocalVoiceAdapter`. Master volume is a fourth optional control.

## 4. Story Breakdown

| Story | Pts | Priority | Description |
|---|---|---|---|
| 45-1 | 2 | P1 | Audio cue protocol — server sends `AUDIO_CUE` messages after each turn via `AudioInterpreter` |
| 45-2 | 2 | P1 | Wire `LocalVoiceAdapter` + TTS pipeline to client — `VOICE_TEXT` triggers local narration synthesis |
| 45-3 | 2 | P1 | Wire `AudioMixer` to client — `AUDIO_CUE` triggers music crossfade and SFX playback locally |
| 45-4 | 1 | P1 | Volume control UI — music/SFX/TTS sliders in audio status bar |
| 45-5 | 2 | P1 | Three-stream ducking design — policy and implementation for voice + TTS + music coexistence |

**Total: 9 points**

## 5. Risk & Mitigation

| Risk | Severity | Mitigation |
|---|---|---|
| pygame.mixer conflicts between TTS and music channels | Medium | `LocalVoiceAdapter` plays TTS on a `find_channel()` channel; `AudioMixer` uses named channels 0-2. Use `pygame.mixer.set_num_channels(8)` at init to avoid collision. |
| Genre pack audio files missing on client at playback time | Medium | Client checks for local files before playing; on missing file, skips that cue with a warning. Audio distribution (E43/E48) is a prerequisite for reliable playback. |
| TTS synthesis latency blocks the asyncio loop | Low | `SynthesisStream` already runs synthesis in a thread executor. `LocalVoiceAdapter.stream_voice()` is an async generator consumer — non-blocking by design. |
| Three-stream ducking policy incorrect on first pass | Medium | Story 45-5 is explicitly a design story — write a design doc, get feedback, implement. Audio policy can be tuned in a follow-up without breaking other stories. |
| WebRTC stream (E49) not available during E45 | Low | Stories 45-1 through 45-4 do not depend on WebRTC. Story 45-5 designs the policy but can stub out the WebRTC stream until E49 delivers it. |

## 6. Testing Strategy

- **Unit tests for `AUDIO_CUE` protocol:** Mock `AudioInterpreter`. Verify server calls it after each turn result and emits `AUDIO_CUE` messages with correct `mood`, `sfx_triggers`, and `music_track` fields.
- **Unit tests for client audio dispatch:** Mock `AudioMixer` and `LocalVoiceAdapter`. Verify that receiving an `AUDIO_CUE` message calls `mixer.crossfade()` for mood changes and `mixer.play(channel="sfx", ...)` for SFX triggers.
- **Unit tests for TTS wiring:** Mock `SynthesisStream`. Verify that receiving a `VOICE_TEXT` message calls `LocalVoiceAdapter.stream_voice()` with the synthesized segments.
- **Volume slider tests:** Verify that adjusting a slider emits the correct `mixer.set_volume()` call. Sliders should be debounced (not fire on every pixel drag).
- **Ducking policy tests:** Verify that TTS start/stop events trigger `mixer.set_ducking(True/False)` on music channels per the policy decided in Story 45-5.
- **No double-playback regression:** With `LocalVoiceAdapter` wired, verify that TTS audio plays once (locally) and is not simultaneously emitted to any Discord or network stream.
