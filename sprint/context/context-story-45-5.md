---
parent: 45-context.md
workflow: tdd
---
# Story 45-5: Audio ducking design for three-stream mixing (voice chat + TTS + music)

## Business Context

The custom client runs three independent audio streams that were never designed to coexist. `AudioMixer` ducks music during SFX — good. But it knows nothing about TTS synthesis events or WebRTC voice chat. The result without intervention: the Narrator's voice competes with background music at full volume; a friend talking on WebRTC competes with a simultaneously playing TTS narration; holding push-to-talk while TTS is mid-sentence creates chaos. This story designs and implements a coherent ducking policy for all three streams so the audio experience is clean and prioritized correctly.

## Technical Guardrails

- **Design first, implement second.** Write a short design note (in `docs/` or inline in the code as a docstring on `ThreeStreamMixer`) before implementing. Get the policy right before coding it. The policy decisions below are recommendations — validate against the play experience.
- **Create:** `sidequest/client/audio_coordinator.py` — `AudioCoordinator` class. It sits above `AudioMixer` and `LocalVoiceAdapter`, listening for state change events and applying the ducking policy.
- **Events `AudioCoordinator` listens for:**
  - `LocalVoiceAdapter.tts_state` changes: `"idle"` → `"streaming"` (TTS starting) and `"streaming"` → `"idle"` (TTS ending)
  - Push-to-talk key down/up events from `sidequest/client/mic_router.py` (E46)
  - WebRTC voice activity detection events from `sidequest/client/voice_chat.py` (E49) — stub in E49; design for now
- **Recommended ducking policy:**
  | Event | Action |
  |---|---|
  | TTS narration starts | Duck music to 30% (`mixer.set_ducking(True)`) |
  | TTS narration ends | Restore music (`mixer.set_ducking(False)`) with 500ms release |
  | PTT key held | Pause TTS if playing (can't listen and record simultaneously); do not duck music |
  | PTT key released | Resume TTS if it was paused |
  | Friend speaking on WebRTC (E49) | No ducking — casual chat should not interrupt the soundtrack |
  | SFX plays | Existing `AudioMixer` ducking applies (unchanged) |
- **`AudioMixer.set_ducking(bool)` already exists** — `notify_channel_done("sfx")` clears the duck. Wire TTS events to `set_ducking()` the same way.
- **Do not modify:** `AudioMixer`. Add the coordinator layer on top.
- **Pattern:** Observer pattern. `AudioCoordinator` subscribes to events; does not poll. Use callbacks or asyncio events.

## Scope Boundaries

**In scope:**
- `AudioCoordinator` class with TTS-triggered music ducking
- PTT → TTS pause/resume
- Design document covering all three streams and the policy rationale
- Tests for TTS start/stop triggering duck/unduck

**Out of scope:**
- WebRTC voice activity detection (E49 — stub the interface but don't implement)
- Per-player ducking preferences (future)
- Dynamic ducking depth based on voice volume (future)

## AC Context

1. **TTS start ducks music:** When `LocalVoiceAdapter.tts_state` transitions to `"streaming"`, `AudioCoordinator` calls `mixer.set_ducking(True)` within one event loop tick. The effective music volume drops to `duck_level` (0.3 by default).

2. **TTS end unucks music with release delay:** When `LocalVoiceAdapter.tts_state` transitions to `"idle"`, `AudioCoordinator` schedules `mixer.set_ducking(False)` after 500ms. Music volume smoothly restores (using `AudioMixer`'s existing duck release timing).

3. **PTT pauses active TTS:** When the push-to-talk key is pressed while TTS is playing (`tts_state == "streaming"`), `AudioCoordinator` signals `LocalVoiceAdapter` to pause playback. Music is not additionally ducked.

4. **PTT release resumes TTS:** When the push-to-talk key is released and TTS was paused, `AudioCoordinator` signals `LocalVoiceAdapter` to resume from where it paused (or restart the segment if resume is not practical).

5. **WebRTC voice does not duck music:** The `AudioCoordinator` does not subscribe to any WebRTC voice activity events for the purposes of ducking music. Friends chatting does not interrupt the soundtrack. (The interface for WebRTC events is defined but the subscription is a no-op until E49.)

6. **Design document exists:** `docs/audio-ducking-policy.md` (or equivalent) documents the three-stream policy, the rationale for each decision, and the event-to-action table. Reviewers can understand the policy without reading the code.

## Assumptions

- Story 45-2 (TTS wiring) and Story 45-3 (AudioMixer wiring) are complete — both streams are active
- `LocalVoiceAdapter.tts_state` property is already implemented (it is — returns `"idle"`, `"buffering"`, or `"streaming"`)
- `LocalVoiceAdapter` needs a `pause()` / `resume()` method added for the PTT interaction; if not feasible, an alternative (restart synthesis after PTT release) is acceptable
- The push-to-talk event interface from E46 exists or is stubbed at a known location
- WebRTC voice activity events from E49 are stubbed — the coordinator has the interface but no real event source yet
