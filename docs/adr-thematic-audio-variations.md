# ADR: Thematic Audio Variations

## Status

Proposed

## Context

The audio pipeline (AudioInterpreter → AudioQueue → LibraryBackend → AudioMixer) works but has three problems observed during playtesting:

1. **Repetition.** LibraryBackend picks tracks via `random.choice()` from a small pool per mood. With 2-3 tracks per mood and scenes lasting 5-15 minutes, players hear the same track twice in a single encounter. This breaks immersion harder than silence would.

2. **Volume.** No audio normalization — tracks from different generation runs or sources arrive at inconsistent loudness. No master volume control exposed to players. The pygame mixer and Discord voice adapter have per-channel volume but no loudnorm pipeline stage.

3. **Monotony.** Even with more tracks, each is a complete, self-contained piece. A 60-second exploration loop is recognizably the same on every repeat. Real game soundtracks use *variations* — the same melodic theme arranged differently for ambient, tension, and resolution moments.

### Current architecture

- **AudioInterpreter** detects mood from narrative text, emits one `AudioCue` per turn
- **LibraryBackend** resolves cues to pre-generated OGG files via `audio.yaml` mood → file mapping
- **MusicGenBackend** can generate music at runtime via Meta's MusicGen model (not used in production — too slow)
- **AudioMixer** plays via pygame.mixer with 3 channels (music, sfx, ambience), crossfade, ducking
- **DiscordVoiceAdapter** streams to Discord voice via FFmpeg Opus encoding
- **AudioQueue** is an async priority queue bridging interpreter → backend → mixer
- Genre packs define `mood_tracks` (mood → list of files) and `sfx_library` (id → list of variants) in `audio.yaml`

### SOUL.md constraint

> **Cost Scales with Drama.** Computational effort should follow narrative weight. A quiet walk through town is cheap. A charmed player perceiving a false reality [...] these earn the extra work.

This directly governs how we allocate variation generation budget.

## Decision

### 1. Theme families replace flat track lists

A **theme** is a named musical identity (melody, key, instrumentation palette). Each theme produces a **family** of pre-generated variations. Instead of `mood_tracks` mapping moods to independent files, themes map to families of cues.

```yaml
# audio.yaml — new schema
themes:
  wanderers_path:
    base_prompt: "medieval fantasy, orchestral, ambient, lute, flute, gentle"
    mood: exploration
    variations:
      - type: full          # Original arrangement
        path: audio/music/exploration_wanderers_full.ogg
      - type: ambient       # Stripped to pads + reverb, low energy
        path: audio/music/exploration_wanderers_ambient.ogg
      - type: sparse        # Solo instrument + light accompaniment
        path: audio/music/exploration_wanderers_sparse.ogg

  steel_and_mud:
    base_prompt: "epic battle, drums, brass, intense, fast tempo"
    mood: combat
    variations:
      - type: full
        path: audio/music/combat_steel_full.ogg
      - type: tension_build # Rising intensity, no resolution
        path: audio/music/combat_steel_tension.ogg
      - type: resolution    # Triumphant outro / wind-down
        path: audio/music/combat_steel_resolution.ogg
      - type: ambient       # Low drone version for post-combat lull
        path: audio/music/combat_steel_ambient.ogg
```

Backward compatibility: the existing `mood_tracks` key continues to work. Themes are additive. If both exist, themes take priority for moods they cover.

### 2. Variation types

| Type | Character | When to use |
|------|-----------|-------------|
| `full` | Complete arrangement, all instruments | High-drama moments, scene openers |
| `ambient` | Pads, reverb, stripped melody | Quiet exploration, dialogue, rest |
| `sparse` | Solo instrument + light backing | Transition, travel, low-stakes |
| `tension_build` | Rising intensity, unresolved | Pre-combat, suspense, approaching danger |
| `resolution` | Triumphant/cathartic, resolves tension | Victory, quest completion, reunion |
| `overture` | Bold statement of the theme | Scene entry, location arrival, act opener |

Genre packs choose which variation types to generate per theme. Not every theme needs all six. A tavern theme might only need `full` and `sparse`. A boss battle theme might have all six.

### 3. Generation approach: pre-bake with prompt engineering

Variations are generated at genre pack build time using ACE-Step (existing tooling), not at runtime. Each variation type gets a prompt modifier appended to the theme's `base_prompt`:

| Type | Prompt suffix |
|------|---------------|
| `full` | *(base prompt as-is)* |
| `ambient` | `ambient, reverb, pads, stripped, minimal, atmospheric, slow` |
| `sparse` | `solo instrument, minimal accompaniment, gentle, space, breathing room` |
| `tension_build` | `building tension, rising, crescendo, suspenseful, unresolved` |
| `resolution` | `triumphant, resolution, cathartic, victorious, brass, full orchestra` |
| `overture` | `bold, opening, statement, fanfare, majestic, establishing` |

The generation script seeds each variation deterministically from the theme name + variation type, so regenerating produces consistent results.

**Why not runtime generation?** MusicGen inference is ~50s per 60-second track on M3 Max. Players would wait a full minute for background music. Pre-baking costs nothing at play time. Per SOUL.md, the computational work happens at build time, not during the session.

**Why not FFmpeg transforms?** Pitch-shifting, tempo-changing, or filtering a full mix produces artifacts that sound processed, not composed. The prompt-engineering approach generates genuinely different arrangements that share a mood rather than being the same audio mangled differently. FFmpeg loudnorm *is* used — but for normalization, not artistic variation.

### 4. Rotation and anti-repetition

Replace `random.choice()` in LibraryBackend with a **cooldown shuffle**:

```python
class ThemeRotator:
    """Weighted shuffle with cooldown — no track repeats within cooldown window."""

    def __init__(self, cooldown_tracks: int = 3):
        self._history: deque[str] = deque(maxlen=cooldown_tracks)
        self._rng = random.Random()

    def pick(self, candidates: list[Variation], intensity: float) -> Variation:
        # Filter out recently played
        eligible = [v for v in candidates if v.path not in self._history]
        if not eligible:
            eligible = candidates  # All on cooldown — reset

        # Weight by intensity match
        weights = [self._weight(v, intensity) for v in eligible]
        chosen = self._rng.choices(eligible, weights=weights, k=1)[0]

        self._history.append(chosen.path)
        return chosen

    def _weight(self, v: Variation, intensity: float) -> float:
        """Higher weight when variation type matches current intensity."""
        type_intensity = {
            "ambient": 0.2, "sparse": 0.3, "full": 0.6,
            "tension_build": 0.7, "overture": 0.8, "resolution": 0.5,
        }
        target = type_intensity.get(v.type, 0.5)
        distance = abs(intensity - target)
        return max(0.1, 1.0 - distance)
```

Key behaviors:
- **Cooldown window** of 3 tracks — a variation won't repeat until 3 others have played
- **Intensity-weighted selection** — high-intensity scenes favor `full`/`tension_build`/`overture`; low-intensity favors `ambient`/`sparse`
- **Scene-aware**: when AudioInterpreter detects a mood *change*, the rotator resets cooldown for the new mood (fresh pool)
- **Resolution trigger**: when combat ends (mood transitions from `combat` to anything else), prefer `resolution` type for the first post-combat track

### 5. Volume normalization

Add an FFmpeg loudnorm pass at two points:

**Build time (genre pack generation):**
```bash
# Two-pass EBU R128 normalization to -16 LUFS
ffmpeg -i input.ogg -af loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json -f null /dev/null
# Parse stats, then:
ffmpeg -i input.ogg -af loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=...  output.ogg
```

All tracks in a genre pack are normalized to the same loudness target (-16 LUFS) during the build step. This is the primary normalization — it ensures tracks from different generation runs are volume-matched.

**Runtime (Discord voice adapter):**
Add `-af loudnorm=I=-16:TP=-1.5` to the FFmpeg Opus encoding pipeline in `DiscordVoiceAdapter._encode_opus()`. This catches any tracks that weren't build-time normalized and provides a safety net.

**Per-lane volume controls** (already exist in AudioMixer):
- `music_volume`, `sfx_volume`, `voice_volume` in `audio.yaml` mixer settings
- Master volume property on AudioMixer
- Duck music when voice is active (already implemented)

**New: player-facing volume command** — expose `!volume music 0.5` via Discord slash command, stored per-guild in session state.

### 6. Genre pack integration

Genre packs control their audio personality through `audio.yaml`:

```yaml
# Theme definitions (new)
themes:
  wanderers_path:
    base_prompt: "medieval fantasy, orchestral, ambient, lute, flute, gentle"
    mood: exploration
    variations: [...]

# Which variation types this genre uses (new)
variation_types:
  - full
  - ambient
  - sparse
  - tension_build
  - resolution

# Existing — still works
mood_tracks:
  exploration:
    - path: audio/music/exploration.ogg
      title: "Wanderer's Path"
      bpm: 90

# Mixer settings (existing, extended)
mixer:
  music_volume: 0.4
  sfx_volume: 0.7
  voice_volume: 1.0
  duck_music_for_voice: true
  duck_amount_db: -12.0
  crossfade_default_ms: 3000
  loudnorm_target_lufs: -16    # New — build-time normalization target
```

A minimal genre pack can ignore themes entirely and use the flat `mood_tracks` format. Themes are opt-in complexity.

### 7. Cost scales with drama — variation budget

Not every scene deserves the full theme family. The AudioInterpreter's `intensity` field (0.0–1.0) already exists and maps to drama level:

| Intensity | Variation pool | Rationale |
|-----------|---------------|-----------|
| 0.0–0.3 | `ambient`, `sparse` only | Quiet scene — minimal audio footprint |
| 0.3–0.6 | `ambient`, `sparse`, `full` | Standard play — moderate variety |
| 0.6–0.8 | `full`, `tension_build`, `overture` | High drama — earn the big arrangements |
| 0.8–1.0 | All variations eligible | Boss fight / climax — the full orchestral treatment |

This means a quiet walk through town plays the same ambient loop (cheap, unobtrusive) while a dragon encounter pulls from the entire family of combat variations (expensive, immersive). The cost/complexity follows the narrative weight.

## Consequences

### Positive

- **Repetition eliminated** — with 4-6 variations per theme × 3+ themes per mood, the same exact track won't repeat in a typical session
- **Thematic coherence** — all variations within a family share mood/key/feel, so transitions between them are seamless
- **Genre pack expressiveness** — pack authors can define exactly which variation types suit their genre
- **Backward compatible** — existing `mood_tracks` format works unchanged; themes are additive
- **No runtime cost** — all variations are pre-generated; the only new runtime work is the weighted shuffle (negligible)
- **Volume consistency** — EBU R128 normalization at build time + runtime safety net

### Negative

- **Larger genre packs** — 4-6 variations per theme × 60-240s each = significantly more audio storage per pack. Mitigation: ambient/sparse variants can be shorter (30s loops)
- **Longer build times** — generating a full variation family takes ~5× longer than a single track. Mitigation: generation is a one-time cost, and ACE-Step supports parallel generation
- **Prompt engineering fragility** — variation prompt suffixes may not produce meaningfully different results for all base prompts. Mitigation: listen and regenerate; the deterministic seeding makes this reproducible
- **Schema complexity** — the themes schema is more complex than flat mood_tracks. Mitigation: themes are optional; simple packs use the existing format

## Implementation Notes

1. Add `ThemeFamily` and `Variation` Pydantic models to `sidequest/genre/models.py`
2. Add `ThemeRotator` to `sidequest/audio/` — extracted from LibraryBackend
3. Extend `LibraryBackend.resolve()` to check themes before falling back to `mood_tracks`
4. Add loudnorm pass to `DiscordVoiceAdapter._encode_opus()` FFmpeg pipeline
5. Extend `generate_sidequest_tracks.py` with `--variations` flag to generate full families
6. Add `!volume` slash command in Discord bot
7. Update `docs/genre-pack-audio.md` with theme family documentation
