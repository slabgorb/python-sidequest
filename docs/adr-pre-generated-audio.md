# ADR: Pre-Generated Audio at Genre Pack Build Time, Not Runtime

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

The game needs background music and sound effects. Two approaches:

1. **Runtime generation** — generate music on-the-fly using MusicGen or ACE-Step based on the current scene
2. **Pre-generation** — generate all audio during genre pack creation, store as .ogg files, play from a library

MusicGen inference takes ~50 seconds per 60-second track on M3 Max. ACE-Step produces higher quality 3-4 minute tracks but takes even longer. Players cannot wait a minute for background music.

## Decision

**All audio is pre-generated at genre pack build time using ACE-Step. Runtime audio is library playback only — selecting and crossfading between pre-existing tracks.**

### Build-Time Generation

Genre pack audio is created using ACE-Step (at `/Projects/ACE-Step`):
- Each mood (exploration, combat, tavern, tension, mystery) gets a theme family
- Each theme family has 4-6 variations (full, ambient, sparse, overture, tension_build, resolution)
- Tracks are 3-4 minutes of production-quality audio
- Generation uses deterministic seeding for reproducibility
- Output is EBU R128 normalized to -16 LUFS

The current low_fantasy pack has ~30 tracks across 5 moods × 6 variation types.

### SFX Source

Sound effects use CC0-licensed assets from Kenney (kenney.nl), not AI-generated. These are categorized in `audio.yaml`:

```yaml
sfx_library:
  sword_clash:
    - path: audio/sfx/sword_clash_1.ogg
    - path: audio/sfx/sword_clash_2.ogg
  door_open:
    - path: audio/sfx/door_open_1.ogg
```

### Runtime: Library Backend Only

The `LibraryBackend` resolves audio cues to file paths:

```python
class LibraryBackend:
    def resolve(self, cue: AudioCue) -> Path:
        # 1. Check theme families for the mood
        # 2. Use ThemeRotator to select variation (intensity-weighted, cooldown)
        # 3. Fall back to flat mood_tracks if no themes defined
        # 4. Return path to .ogg file
```

No model loading, no inference, no GPU usage for audio at runtime. The only runtime cost is file I/O and pygame/FFmpeg playback.

### Why Not Runtime MusicGen

The `MusicGenBackend` exists in the codebase but is NOT used in production:
- 50+ seconds per track is unacceptable for background music
- Competes with SDXL/Flux for GPU memory
- Unpredictable quality — some generations sound wrong
- Players hear silence for a full minute before music starts

Pre-generation costs nothing at play time. Per SOUL.md "Cost Scales with Drama" — the computational work happens at genre pack build time, not during the session.

### ACE-Step Over MusicGen for Build-Time

ACE-Step produces 3-4 minute production tracks (vs MusicGen's 30-60 second loops). Longer tracks mean:
- Less repetition per session
- More natural musical structure (intro, development, outro)
- Variation types feel genuinely different, not just the same loop filtered

## Consequences

**Positive:**
- Zero runtime cost for audio — purely file playback
- No GPU competition with image generation
- Consistent quality — pre-generated tracks can be curated and replaced
- Deterministic seeding makes regeneration reproducible
- Genre packs are self-contained (audio assets included)

**Negative:**
- Larger genre pack size — ~30 tracks × 700KB each = ~21MB per pack
- Longer genre pack build time — full generation takes hours
- Audio can't respond to exact scene details — it responds to mood categories only
- Binary .ogg files bloat git history
- MusicGenBackend code is maintained but unused — potential maintenance burden
