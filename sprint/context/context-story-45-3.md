---
parent: 45-context.md
workflow: tdd
---
# Story 45-3: Wire AudioMixer to client for local music and SFX playback

## Business Context

Music sets the tone for every scene. SFX punctuate combat moments. Both are already in the genre pack audio files and `AudioMixer` already handles crossfade, ducking, and looping. The custom client just needs to receive the `AUDIO_CUE` message from the server (delivered by Story 45-1) and hand it off to `AudioMixer`. This story is the client-side half of the audio cue protocol: `AUDIO_CUE` in → `AudioMixer` calls out.

## Technical Guardrails

- **Modify:** `sidequest/client/local_audio.py` — `LocalAudioClient`. Add an `AudioMixer` instance (`self._mixer`). Initialize it at startup (`LocalAudioClient.__init__()` or `start()` method).
- **Add `handle_audio_cue(payload)` method:**
  1. If `payload["mood"]` is not null and differs from current mood: call `self._mixer.crossfade(channel="music", path=_resolve_track(payload["music_track"]), duration_ms=3000)`
  2. For each SFX ID in `payload["sfx_triggers"]`: call `self._mixer.play(channel="sfx", path=_resolve_sfx(sfx_id))`
  3. If `payload["mood"]` is null: do not change the current track (let existing music continue)
- **Track resolution:** `_resolve_track(track_name)` and `_resolve_sfx(sfx_id)` look up the local file path from the genre pack's `AudioConfig`. If a file is missing, log a warning and skip that cue. Do not raise.
- **`AudioMixer` initialization:** `AudioMixer(ducking_enabled=True, duck_level=0.3)` — same parameters as TUI usage.
- **Startup music:** On client connect, the server sends an initial `AUDIO_CUE` (or the client synthesizes one from the genre pack's default track). `handle_audio_cue()` must be safe to call before any music is playing (crossfade to an empty channel plays the new track immediately — this is already `AudioMixer`'s behavior when `duration_ms > 0` but nothing is playing).
- **Do not modify:** `AudioMixer`. This story is wiring only.
- **Pattern:** `AudioMixer.crossfade()` for music transitions; `AudioMixer.play(channel="sfx", ...)` for one-shot sounds; `AudioMixer.play(channel="music", loop=True)` for background tracks.

## Scope Boundaries

**In scope:**
- `LocalAudioClient.handle_audio_cue()` calling `AudioMixer` in response to server messages
- `AudioMixer` instantiation in the client
- Local file path resolution for music tracks and SFX
- Missing file graceful skip
- Tests verifying `mixer.crossfade()` is called when mood changes and `mixer.play()` for SFX

**Out of scope:**
- Volume sliders (Story 45-4)
- Three-stream ducking policy (Story 45-5)
- Genre pack audio file distribution (E48)
- Server-side `AUDIO_CUE` emission (Story 45-1 — must be completed first)

## AC Context

1. **Music crossfade on mood change:** When the client receives `AUDIO_CUE` with `{"mood": "combat", "music_track": "battle_drums.ogg", "sfx_triggers": []}` and the resolved path exists locally, `AudioMixer.crossfade(channel="music", path=..., duration_ms=3000)` is called.

2. **SFX plays on SFX trigger:** When `sfx_triggers` contains `"sword_clash"` and the resolved path exists, `AudioMixer.play(channel="sfx", path=...)` is called with `loop=False`.

3. **Null mood does not interrupt music:** When `AUDIO_CUE` payload contains `"mood": null`, the currently playing music track continues uninterrupted. `crossfade` is not called.

4. **Missing audio file skipped gracefully:** When `music_track` resolves to a path that does not exist on disk, `handle_audio_cue()` logs a warning (`"Audio file not found: ..."`) and skips the crossfade. No `FileNotFoundError` propagates to the caller.

5. **Startup music begins on first cue:** When the first `AUDIO_CUE` arrives and no music is currently playing, `AudioMixer.crossfade()` is called. Since `AudioMixer` handles the "nothing playing" case by doing a hard cut, the track begins immediately.

## Assumptions

- Story 45-1 is complete: the server emits `AUDIO_CUE` messages after each turn
- Genre pack audio files are available at a known local path (distributed via E48; for development, assume they exist on the dev machine)
- `AudioConfig.mood_tracks` maps `MoodCategory` values to file names; the client resolves these against a local `genre_pack_dir / "audio" / filename` path
- `pygame.mixer` is initialized by `AudioMixer.__init__()` — no separate initialization needed
