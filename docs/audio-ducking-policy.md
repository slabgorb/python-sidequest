# Audio Ducking Policy

## Three-Stream Architecture

The custom client runs three independent audio streams:

1. **Music/SFX** — Background music and sound effects via `AudioMixer`
2. **TTS Narration** — Synthesized narrator voice via `LocalVoiceAdapter`
3. **Voice Chat** — WebRTC peer mesh for player conversation (E49)

## Ducking Policy

| Event | Action | Rationale |
|-------|--------|-----------|
| TTS narration starts | Duck music to 30% | Narrator voice must be clearly audible over soundtrack |
| TTS narration ends | Restore music after 500ms release | Smooth transition; brief gap prevents jarring volume swings between segments |
| PTT key held | Pause TTS playback | Can't listen and record simultaneously; avoids echo/feedback |
| PTT key released | Resume TTS from pause point | Player doesn't miss narration content |
| Friend speaking (WebRTC) | No action | Casual voice chat should not interrupt the musical atmosphere |
| SFX plays | Existing AudioMixer duck (unchanged) | Short punctuation sounds don't need policy changes |

## Priority Order

When multiple streams compete:

1. **Voice Chat** (highest) — Player communication always takes priority
2. **TTS Narration** — Game narration is the core experience
3. **Music/SFX** (lowest) — Atmosphere is important but sacrificeable

## Implementation

`AudioCoordinator` in `sidequest/client/audio_coordinator.py` implements the observer pattern:
- Subscribes to `LocalVoiceAdapter.tts_state` changes
- Subscribes to PTT key events from `MicRouter`
- Defines (but does not subscribe to) WebRTC voice activity events

The coordinator sits above `AudioMixer` and `LocalVoiceAdapter` — it never modifies their internals, only calls their public APIs.

## Volume Levels by State

| State | Music | SFX | TTS |
|-------|-------|-----|-----|
| Music only | 100% (user slider) | 100% | — |
| TTS playing | 30% (ducked) | 100% | 100% |
| PTT held | 100% | 100% | paused |
| Voice chat | 100% | 100% | 100% |
