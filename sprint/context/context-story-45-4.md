---
parent: 45-context.md
workflow: tdd
---
# Story 45-4: Volume control UI (music, SFX, TTS sliders)

## Business Context

Per-player volume control is one of the core wins over Discord — everyone can set their own levels without affecting anyone else. Keith's son can crank the narrator TTS while his father keeps music low. A player with sensitive hearing can mute SFX entirely. This story adds the three-slider audio status bar at the bottom of the client window: music, SFX/ambience, and TTS narration volume. Small story; high impact on comfort.

## Technical Guardrails

- **Modify:** `sidequest/client/audio_status.py` — `AudioStatusBar` widget. Add three `QSlider` widgets (Qt.Horizontal, range 0-100, default 80/80/100). Label them "Music", "SFX", "Narrator". Connect `valueChanged` signal to `LocalAudioClient` volume setters.
- **Volume callbacks:**
  - Music slider → `self._audio.mixer.set_volume("music", value / 100.0)`
  - SFX slider → `self._audio.mixer.set_volume("sfx", value / 100.0)`
  - TTS slider → `self._audio.set_tts_volume(value / 100.0)` (new method on `LocalAudioClient` that scales `LocalVoiceAdapter` output volume)
- **Debounce slider signals:** Connect to a debounced handler (50ms) to avoid calling `set_volume()` on every pixel of drag. Use `QTimer.singleShot(50, ...)` pattern.
- **Persistence:** Save slider values to a local config file (`~/.sidequest/client_prefs.json`) on change, restore at next launch. Use `json` stdlib — no additional dependency.
- **Layout:** Sliders live in the existing `AudioStatusBar` widget at the bottom of the main window. The "Now Playing" track label remains visible. Sliders are compact (width ~120px each) and sit to the right of the track label.
- **Do not modify:** `AudioMixer.set_volume()`, `LocalVoiceAdapter`. This story adds UI wiring only.
- **Pattern:** Follow Qt widget patterns in the existing client (E42). Use `QSlider`, `QLabel`, `QHBoxLayout`.

## Scope Boundaries

**In scope:**
- Three `QSlider` widgets in `AudioStatusBar`
- Slider-to-volume wiring for music, SFX, and TTS channels
- Debounce (50ms)
- Persistence to `~/.sidequest/client_prefs.json` (volume values only)
- Restore saved values at startup

**Out of scope:**
- Master volume control (future)
- Mute buttons (future — sliders can be dragged to 0 for now)
- Per-character TTS voice volume (future)
- Ducking policy interaction (Story 45-5)
- Visual waveform or VU meter display (future)

## AC Context

1. **Three sliders render:** The `AudioStatusBar` widget displays three labeled `QSlider` widgets: "Music", "SFX", and "Narrator", initialized to their default values (80, 80, 100 out of 100).

2. **Music slider adjusts `AudioMixer`:** Dragging the Music slider to 40 calls `AudioMixer.set_volume("music", 0.4)`. The `AudioMixer.get_effective_volume("music")` returns 0.4 (or the ducked value if currently ducked).

3. **SFX slider adjusts `AudioMixer`:** Dragging the SFX slider to 0 effectively silences SFX. `AudioMixer.get_volume("sfx")` returns 0.0.

4. **Narrator slider adjusts TTS volume:** Dragging the Narrator slider to 60 calls `LocalAudioClient.set_tts_volume(0.6)`. Subsequent TTS playback is at 60% volume.

5. **Values persist between sessions:** After setting Music to 50, quitting and relaunching the client, the Music slider is initialized to 50 (loaded from `client_prefs.json`).

6. **Debounce prevents excessive calls:** Rapidly moving a slider fires `set_volume()` at most once per 50ms, not once per pixel.

## Assumptions

- Story 45-2 (TTS wiring) and Story 45-3 (AudioMixer wiring) are complete — the volume targets exist
- `LocalAudioClient.set_tts_volume(float)` is easy to add (scales the volume passed to `LocalVoiceAdapter`)
- The `AudioStatusBar` widget exists from E42 but may be minimal; this story adds sliders to it
- `~/.sidequest/` directory is created at first run by the client startup code
