# Genre Pack Audio Guide

How to create, manage, and generate audio for SideQuest genre packs.

## Architecture

The audio pipeline runs during gameplay without any runtime generation cost:

```
AudioInterpreter → AudioQueue → LibraryBackend → AudioMixer → AudioStatus widget
     (reads narrative)   (priority queue)  (resolves files)   (pygame.mixer)   (TUI display)
```

The **AudioInterpreter** reads each narrator response and detects mood shifts and SFX triggers. The **LibraryBackend** maps those to pre-generated OGG files in the genre pack. Everything is pre-baked — no AI generation happens during play.

## Directory Structure

```
genre_packs/<pack_name>/
├── audio.yaml                 # Audio configuration (moods, SFX, mixer settings)
└── audio/
    ├── music/                 # Background mood tracks (OGG, 60-240s each)
    │   ├── exploration.ogg
    │   ├── exploration_3.ogg
    │   ├── combat.ogg
    │   └── ...
    ├── sfx/                   # Sound effects (OGG, 0.2-2s each)
    │   ├── sword_clash.ogg
    │   ├── door_creak.ogg
    │   └── ...
    └── ambience/              # Ambient loops (OGG, 3-10s, looped)
        ├── forest_loop.ogg
        ├── rain.ogg
        └── ...
```

## audio.yaml Reference

```yaml
# Mood tracks — background music matched to narrative mood
mood_tracks:
  exploration:                         # Mood name (matched by AudioInterpreter)
    - path: audio/music/exploration.ogg  # Relative to genre pack dir
      title: "Wanderer's Path"           # Display name in AudioStatus widget
      bpm: 90                            # Tempo (used for crossfade timing)
    - path: audio/music/exploration_3.ogg
      title: "Open Road"
      bpm: 85

  combat:
    - path: audio/music/combat.ogg
      title: "Steel and Mud"
      bpm: 140

# SFX library — triggered by narrative keywords
sfx_library:
  sword_clash:                         # SFX ID (matched by AudioInterpreter)
    - audio/sfx/sword_clash.ogg        # Multiple variants = random selection
    - audio/sfx/sword_slash.ogg
    - audio/sfx/sword_slash_2.ogg

  footsteps:
    - audio/sfx/footsteps.ogg
    - audio/sfx/footsteps_2.ogg

# Mixer defaults
mixer:
  music_volume: 0.4
  sfx_volume: 0.7
  voice_volume: 1.0
  duck_music_for_voice: true
  duck_amount_db: -12.0
  crossfade_default_ms: 3000
```

### Supported Moods

The AudioInterpreter detects these mood categories from narrator text:

| Mood | Triggers |
|------|----------|
| `exploration` | Travel, wandering, open spaces, discovery |
| `combat` | Fighting, battle, weapons drawn |
| `tension` | Danger, suspense, dungeon, creeping dread |
| `tavern` | Inn, drinks, social gatherings, festivities |
| `mystery` | Puzzles, magic, enchantment, the unknown |
| `sorrow` | Loss, death, mourning, melancholy |
| `rest` | Camping, sleeping, peaceful moments |

You can define any mood name — the AudioInterpreter maps narrative tone to whatever moods exist in your `audio.yaml`. More moods = more nuanced soundtrack.

### Multiple Variants

When a mood or SFX has multiple entries, the LibraryBackend picks one at random. This prevents repetition:

```yaml
# 3 combat tracks — player won't hear the same one every fight
combat:
  - path: audio/music/combat.ogg
  - path: audio/music/combat_3.ogg
  - path: audio/music/combat_4.ogg
```

## Generating Music with ACE-Step

### Setup (One Time)

ACE-Step is installed at `/Users/keithavery/Projects/ACE-Step` with a Python 3.12 venv.

```bash
cd /Users/keithavery/Projects/ACE-Step
source .venv/bin/activate

# First run downloads the model (~3.5GB) to ~/.cache/ace-step/
python generate_sidequest_tracks.py --output_dir /path/to/genre_pack/audio/music
```

### Generation Script

`generate_sidequest_tracks.py` defines moods as prompt/duration/count tuples:

```python
MOODS = [
    ("exploration", "medieval fantasy, orchestral, ambient, lute, flute, gentle", 60, 3),
    ("combat", "epic battle music, drums, brass, intense, fast tempo", 60, 3),
    # ...
]
```

Each entry generates instrumental tracks (`[inst]` lyrics = no vocals).

### Usage

```bash
# Generate all moods
python generate_sidequest_tracks.py \
  --output_dir /path/to/genre_packs/low_fantasy/audio/music

# Generate just one mood
python generate_sidequest_tracks.py \
  --output_dir /path/to/output \
  --mood combat

# Use CPU offloading if memory is tight
python generate_sidequest_tracks.py \
  --output_dir /path/to/output \
  --cpu_offload true
```

### Performance (M3 Max 128GB)

| Track Length | Inference Steps | Generation Time |
|-------------|----------------|-----------------|
| 10 seconds | 30 | ~6 seconds |
| 60 seconds | 60 | ~50 seconds |
| 180 seconds | 60 | ~2.5 minutes |
| 240 seconds | 60 | ~3.5 minutes |

A full genre pack (16 tracks × 60s) takes about 10 minutes. Production length (16 × 240s) takes about an hour.

### Crafting Good Prompts

The prompt describes the musical style. ACE-Step responds well to:

- **Instruments:** lute, flute, cello, piano, drums, brass, harp, fiddle
- **Mood words:** gentle, intense, ominous, cheerful, melancholic, ethereal
- **Genre tags:** medieval fantasy, orchestral, ambient, folk, dark ambient
- **Tempo hints:** fast tempo, slow, moderate

**Examples by genre pack:**

| Genre | Exploration Prompt |
|-------|--------------------|
| Low Fantasy | `medieval fantasy, orchestral, ambient, lute, flute, gentle, wandering` |
| Sci-Fi | `ambient electronic, synthesizer, space, vast, futuristic, pulsing` |
| Horror | `dark ambient, dissonant strings, creaking, whispers, dread, atonal` |
| Steampunk | `brass band, clockwork, industrial, Victorian, adventurous, mechanical` |

### Output Format

ACE-Step outputs WAV files. The generation script automatically converts to OGG via ffmpeg and cleans up the WAV. It also saves `*_input_params.json` files with the exact generation parameters for reproducibility.

## SFX Sources

### Kenney RPG Audio (CC0)

51 sounds, all CC0 (no attribution required). Downloaded from [kenney.nl/assets/rpg-audio](https://kenney.nl/assets/rpg-audio).

Includes: footsteps, door sounds, knife/sword draws, book handling, coins, cloth, metal, leather.

### Other CC0 Sources

| Source | URL | Notes |
|--------|-----|-------|
| OpenGameArt | opengameart.org | Filter by CC0 license |
| Kenney | kenney.nl/assets | All assets CC0 |
| HZSMITH | hzsmith.itch.io | SFX packs, CC0, OGG included |
| Freesound | freesound.org | Filter by CC0, huge library |

### Synthetic Placeholders

For effects that don't have real recordings (magic, healing), generate synthetic sounds with ffmpeg:

```bash
# Magic cast — high sine burst
ffmpeg -y -f lavfi -i "sine=frequency=1200:duration=0.3" \
  -c:a libvorbis -q:a 2 magic_cast.ogg

# Ambience — pink noise loop
ffmpeg -y -f lavfi -i "anoisesrc=d=3:c=pink:a=0.3" \
  -c:a libvorbis -q:a 2 forest_loop.ogg
```

## Creating a New Genre Pack's Audio

1. **Define moods** — What emotional states does this genre need? A horror pack might add `dread`, `chase`, `false_safety`. A comedy pack might add `slapstick`, `awkward_silence`.

2. **Write prompts** — Edit `MOODS` in `generate_sidequest_tracks.py` or create a genre-specific copy. Describe the instruments and feel for each mood.

3. **Generate music** — Run the script. Listen to the results. Regenerate any tracks that don't fit by changing the seed or tweaking the prompt.

4. **Gather SFX** — Start with Kenney's CC0 packs as a base. Add genre-specific effects from OpenGameArt or Freesound. Fill gaps with ffmpeg synthesis.

5. **Write audio.yaml** — Map moods to files, SFX IDs to files, set mixer defaults.

6. **Test** — Run the game with `python -m sidequest --genre your_pack` and play through different scenes. Verify mood transitions feel right and SFX trigger at appropriate moments.

## File Format Notes

- **Music:** OGG Vorbis, 44.1kHz, mono or stereo. Quality 4 (`-q:a 4`) is a good balance of size and quality.
- **SFX:** OGG Vorbis, short clips. Quality 2 is fine for effects.
- **Ambience:** OGG Vorbis, designed to loop seamlessly. Keep under 10 seconds — the mixer loops them.
- **Avoid MP3** — pygame.mixer handles OGG natively; MP3 support varies by platform.
