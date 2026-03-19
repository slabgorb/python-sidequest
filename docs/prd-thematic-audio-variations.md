# PRD: Thematic Audio Variations

*The same track twice in one encounter breaks immersion harder than silence.*

## Problem Statement

SideQuest's audio pipeline works — mood detection, playback, crossfade, ducking — but the content it plays is too thin and too random. Three problems compound during a 2-hour session:

1. **Repetition.** `LibraryBackend._resolve_music()` calls `random.choice()` with no memory. With 2-3 tracks per mood (sorrow and rest have *one* each), players hear the same track twice within minutes. The exploration mood — by far the most common — has only 3 tracks for what may be 60+ minutes of play. Players stop hearing the world and start hearing the software.

2. **Monotony.** Even with more tracks, each is a self-contained 60-second piece. A combat track sounds the same on its first play and its fifth. Real game soundtracks use *variations* — the same melodic identity arranged differently for ambient, tension, and resolution moments. Our tracks share a mood but not a musical identity.

3. **Volume inconsistency.** Tracks generated in different ACE-Step runs arrive at different loudness levels. No normalization pipeline exists. Volume jumps between tracks are jarring and break the "invisible software" promise.

### The Alternative is Worse

If these problems aren't solved before the Sunday playthrough, the music gets turned off entirely. Silence is a better experience than repetitive, inconsistent audio — but it's a significant atmosphere loss.

### SOUL.md Alignment

> **Cost Scales with Drama.** Computational effort should follow narrative weight. A quiet walk through town is cheap. [...] Don't spend cycles on nothing; don't skimp when the story demands it.

This PRD follows that principle: quiet scenes get ambient/sparse variations (cheap, unobtrusive). Boss fights get the full orchestral treatment (expensive, earned). The variation budget scales with drama.

## Target User

Same as the main PRD: a technically savvy operator running a session for friends over Discord. The operator never interacts with the audio system directly during play — it's fully automated. The only player-facing control is a volume command.

## Current Architecture

```
Narrator response
    ↓
AudioInterpreter.interpret(text, audio_config) → list[AudioCue]
    ↓                                              (mood, intensity, lane)
AudioQueue.enqueue(cue)
    ↓
LibraryBackend.resolve(cue) → Path | None        ← random.choice() lives here
    ↓
AudioMixer.crossfade(channel, path, duration_ms)  ← pygame.mixer, 3 channels
    ↓
DiscordVoiceAdapter._encode_opus()                ← FFmpeg → Discord voice
```

Key data:
- `AudioCue` carries `mood` (MoodCategory enum, 8 values) and `intensity` (0.0–1.0)
- `AudioConfig.mood_tracks` maps mood → list of `MoodTrack(path, title, bpm)`
- `LibraryBackend` picks with `random.choice()`, no history, no weighting
- `AudioMixer` has 3 channels (music, sfx, ambience), crossfade, ducking
- Genre packs define everything in `audio.yaml`

### What We Have Today (low_fantasy)

| Mood | Tracks | Notes |
|------|--------|-------|
| exploration | 3 | Most-played mood. 3 tracks for potentially 60+ minutes |
| combat | 3 | Adequate for short encounters |
| tension | 3 | Often precedes combat — small pool for a common transition |
| tavern | 2 | Social scenes are long — repetition is very noticeable |
| mystery | 2 | |
| sorrow | 1 | A single track. If the scene is sad, you hear this. Every time. |
| rest | 2 | |
| **Total** | **16** | **16 tracks for an entire genre pack** |

## Solution: Theme Families

### Core Concept

A **theme** is a named musical identity — a melody, key, and instrumentation palette. Each theme produces a **family** of pre-generated variations that share the identity but differ in arrangement and energy. Instead of 3 independent exploration tracks, you have 1 exploration theme with 4-6 variations that sound *related but different*.

This is how real game soundtracks work. Skyrim's exploration music isn't 3 random tracks — it's theme families arranged for day/night, combat proximity, and location type.

### Theme Family Structure

```yaml
# audio.yaml — new schema (additive, backward compatible)
themes:
  wanderers_path:
    base_prompt: "medieval fantasy, orchestral, ambient, lute, flute, gentle"
    mood: exploration
    variations:
      - type: full
        path: audio/music/exploration_wanderers_full.ogg
      - type: ambient
        path: audio/music/exploration_wanderers_ambient.ogg
      - type: sparse
        path: audio/music/exploration_wanderers_sparse.ogg

  steel_and_mud:
    base_prompt: "epic battle, drums, brass, intense, fast tempo"
    mood: combat
    variations:
      - type: full
        path: audio/music/combat_steel_full.ogg
      - type: tension_build
        path: audio/music/combat_steel_tension.ogg
      - type: resolution
        path: audio/music/combat_steel_resolution.ogg
      - type: ambient
        path: audio/music/combat_steel_ambient.ogg
```

### Variation Types

| Type | Character | When Selected |
|------|-----------|---------------|
| `full` | Complete arrangement, all instruments | High-drama moments, scene openers |
| `ambient` | Pads, reverb, stripped melody | Quiet exploration, dialogue, rest |
| `sparse` | Solo instrument + light backing | Transitions, travel, low-stakes |
| `tension_build` | Rising intensity, unresolved | Pre-combat, suspense, approaching danger |
| `resolution` | Triumphant/cathartic, resolves tension | Victory, quest completion, reunion |
| `overture` | Bold statement of the theme | Location arrival, act opener |

Genre packs choose which types to generate per theme. A tavern theme might only need `full` and `sparse`. A boss battle theme might have all six.

### Backward Compatibility

The existing `mood_tracks` key continues to work unchanged. If both `themes` and `mood_tracks` exist for a mood, themes take priority. A minimal genre pack can ignore themes entirely.

## Anti-Repetition: ThemeRotator

Replace `random.choice()` with a **cooldown shuffle weighted by intensity**.

### Behavior

1. **Cooldown window** (default 3) — a track won't repeat until 3 others have played
2. **Intensity-weighted selection** — the `AudioCue.intensity` field (already populated by `AudioInterpreter`) drives which variation types are preferred:

| Intensity | Favored Types | Scene Character |
|-----------|---------------|-----------------|
| 0.0–0.3 | `ambient`, `sparse` | Quiet — minimal audio footprint |
| 0.3–0.6 | `ambient`, `sparse`, `full` | Standard — moderate variety |
| 0.6–0.8 | `full`, `tension_build`, `overture` | High drama — earn the big arrangements |
| 0.8–1.0 | All types eligible | Climax — full orchestral treatment |

3. **Mood transition reset** — when `AudioInterpreter` detects a mood *change*, cooldown resets for the new mood (fresh pool)
4. **Resolution trigger** — when mood transitions *from* combat to anything else, prefer `resolution` type for the first post-combat track

### Fallback

If `themes` is empty or undefined for a mood, fall back to `mood_tracks` with the same cooldown shuffle (no more `random.choice()`). Even without theme families, the anti-repetition logic improves the existing track pool.

## Volume Normalization

### Build-Time (Primary)

Two-pass EBU R128 normalization to -16 LUFS during genre pack audio generation:

```bash
# Pass 1: analyze
ffmpeg -i input.ogg -af loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json -f null /dev/null
# Pass 2: normalize with measured stats
ffmpeg -i input.ogg -af loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=...  output.ogg
```

All tracks in a genre pack are normalized to the same target. Tracks from different generation runs match.

### Runtime Safety Net

Add `-af loudnorm=I=-16:TP=-1.5` to the FFmpeg pipeline in `DiscordVoiceAdapter._encode_opus()`. Catches any tracks that weren't build-time normalized.

### Player-Facing Volume

Expose `/volume` Discord slash command — per-guild, stored in session state. Maps to existing `AudioMixer` per-channel volume controls.

## Generation Approach

All variations are **pre-generated at genre pack build time** using ACE-Step. No runtime generation.

### Prompt Engineering for Variations

Each variation type appends a suffix to the theme's `base_prompt`:

| Type | Prompt Suffix |
|------|---------------|
| `full` | *(base prompt as-is)* |
| `ambient` | `ambient, reverb, pads, stripped, minimal, atmospheric, slow` |
| `sparse` | `solo instrument, minimal accompaniment, gentle, space, breathing room` |
| `tension_build` | `building tension, rising, crescendo, suspenseful, unresolved` |
| `resolution` | `triumphant, resolution, cathartic, victorious, brass, full orchestra` |
| `overture` | `bold, opening, statement, fanfare, majestic, establishing` |

### Generation Budget

| Per Theme | Files | Time (60s tracks, M3 Max) |
|-----------|-------|---------------------------|
| Minimal (full + ambient + sparse) | 3 | ~2.5 min |
| Standard (+ tension_build + resolution) | 5 | ~4 min |
| Full (all 6 types) | 6 | ~5 min |

| Per Genre Pack | Themes | Variations | Files | Time |
|----------------|--------|------------|-------|------|
| low_fantasy (8 moods × 2 themes) | 16 | ~4 avg | ~64 | ~50 min |
| Minimum viable (8 moods × 1 theme) | 8 | 3 | 24 | ~20 min |

Generation is a one-time cost. Storage is ~1-3 MB per 60s OGG track, so a full pack adds ~64-192 MB.

### Deterministic Seeding

The generation script seeds each variation from `hash(theme_name + variation_type)`. Regenerating a specific variation produces the same result. Changing the theme name or type generates something new.

### Loudnorm in Generation Pipeline

The generation script applies the two-pass EBU R128 normalization as a post-processing step on every generated file. All output is volume-matched before it enters the genre pack.

## Functional Requirements

### FR-1: Theme Family Data Model
Add `ThemeFamily` and `Variation` Pydantic models to `sidequest/genre/models.py`. Add `themes` key to `AudioConfig`. Extend `GenrePackLoader` to read the `themes` block from `audio.yaml`. Validate variation paths exist at load time.

### FR-2: ThemeRotator
Implement `ThemeRotator` class in `sidequest/audio/rotator.py`. Cooldown-based shuffle with intensity weighting. Mood transition reset. Resolution trigger on combat exit. Integrate into `LibraryBackend.resolve()` to replace `random.choice()`.

### FR-3: LibraryBackend Theme Resolution
Extend `LibraryBackend._resolve_music()` to check themes before falling back to `mood_tracks`. When themes are available for the requested mood, delegate to `ThemeRotator`. When not, use `ThemeRotator` with the flat track list (still gets anti-repetition).

### FR-4: Build-Time Volume Normalization
Add `--loudnorm` flag (default on) to `generate_sidequest_tracks.py`. Two-pass EBU R128 to -16 LUFS. Add `loudnorm_target_lufs` to `MixerSettings` model for per-pack override.

### FR-5: Runtime Loudnorm Safety Net
Add loudnorm filter to `DiscordVoiceAdapter._encode_opus()` FFmpeg pipeline. Configurable via `MixerSettings.loudnorm_target_lufs`.

### FR-6: Variation Generation in ACE-Step
Extend `generate_sidequest_tracks.py` with `--variations` flag. When set, generate all variation types for each mood using prompt suffix table. Deterministic seeding. Apply loudnorm post-processing.

### FR-7: Low Fantasy Theme Families
Create `themes` block in `low_fantasy/audio.yaml` with at least 2 themes per mood (16 themes total). Generate variation audio files. This is the reference implementation for other genre packs.

### FR-8: `/volume` Discord Command
Slash command: `/volume [music|sfx|voice] [0-100]`. Per-guild, stored in session. Maps to `AudioMixer` per-channel volume. Display current levels when called with no args.

## Story Breakdown

Stories are ordered by dependency and value. Each can be developed and shipped independently.

| # | Story | Points | Deps | Sunday? |
|---|-------|--------|------|---------|
| 1 | **ThemeRotator + anti-repetition** — cooldown shuffle, intensity weighting, integrate into LibraryBackend. Works with existing `mood_tracks` — no new schema needed. | 5 | None | **Yes** |
| 2 | **Build-time loudnorm** — FFmpeg normalization in generation script, re-normalize existing low_fantasy tracks | 2 | None | **Yes** |
| 3 | **Theme family data model** — `ThemeFamily`, `Variation` models, loader extension, validation | 3 | None | No |
| 4 | **Variation generation in ACE-Step** — `--variations` flag, prompt suffix table, deterministic seeding | 3 | 3 | No |
| 5 | **Low fantasy theme families** — generate variation audio, write themes block in audio.yaml | 5 | 3, 4 | No |
| 6 | **LibraryBackend theme resolution** — prefer themes over mood_tracks, delegate to ThemeRotator | 3 | 3, 1 | No |
| 7 | **Runtime loudnorm safety net** — FFmpeg filter in DiscordVoiceAdapter | 1 | None | No |
| 8 | **`/volume` Discord command** — per-guild volume control | 2 | None | No |

### Sunday Critical Path: Stories 1 + 2 (7 points)

**Story 1** alone eliminates the worst symptom — hearing the same track twice in a row. With 3 exploration tracks, cooldown=3 guarantees you cycle through all of them before any repeats. Intensity weighting means combat gets the energetic tracks and quiet scenes get the mellow ones, even within the existing flat pool.

**Story 2** ensures the tracks you do hear are volume-matched. Jarring volume jumps between tracks won't pull players out of the experience.

Together, these two stories transform the audio from "annoying enough to turn off" to "good enough to leave on" — using the 16 tracks we already have.

### Post-Sunday: Stories 3-8 (17 points)

The theme family infrastructure (stories 3-6) takes audio from "good enough" to "genuinely impressive" — but it requires generating new audio files, which is a build-time investment. Story 7 is cheap insurance. Story 8 is a nice-to-have.

## Non-Goals

- **Runtime music generation.** ~50s per 60s track on M3 Max. Players would wait a full minute for background music. Pre-bake everything.
- **Per-character audio themes.** Massive complexity for marginal value. Themes are session-wide mood, not character-specific.
- **FFmpeg-based variation.** Pitch-shifting or filtering a full mix sounds processed, not composed. Prompt engineering produces genuinely different arrangements.
- **Axis integration.** Genre alignment axes (separate exploration) modify narrative voice, not audio. Axes and themes are orthogonal — they can compose later without coupling now.

## Success Metrics

- **Zero same-track repeats** within a 15-minute window during a 2-hour session
- **Volume variation < 3 dB** between any two tracks in the same genre pack
- **Music stays on** for the full Sunday session without the operator reaching for the mute
- **No player comments** about repetitive music (the best audio is invisible audio)

## Open Questions

1. **How many themes per mood is enough?** The ADR suggests 2 per mood (16 total). That's 64-96 variation files. Is that overkill for v1, or should we start with 1 theme per mood (8 themes, 24-48 files)?

2. **Track length for variations.** Full tracks are 60s today. Should ambient/sparse variations be shorter (30s loops) to reduce storage and generation time?

3. **Crossfade between variations of the same theme.** Should the mixer crossfade more aggressively (shorter duration) when switching between variations of the same theme family, since they share a musical identity?
