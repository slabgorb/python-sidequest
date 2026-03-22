# Audio Generation Guide

Generate background music tracks for genre packs using ACE-Step.

## Prerequisites

- **ACE-Step** cloned at `/Users/keithavery/Projects/ACE-Step` with its own `.venv`
- **ffmpeg**: `brew install ffmpeg`

## Quick Start (Unified Script)

The unified `generate_tracks.py` supports all genre packs with a single command.

### Generate base tracks (2-3 per mood)

```bash
cd /Users/keithavery/Projects/ACE-Step
source .venv/bin/activate
python generate_tracks.py --config low_fantasy --output_dir /path/to/audio/music
python generate_tracks.py --config mutant_wasteland --output_dir /path/to/audio/music
python generate_tracks.py --config elemental_harmony --output_dir /path/to/audio/music
```

### Generate all 6 variations per mood

```bash
python generate_tracks.py --config mutant_wasteland --output_dir /path/to/audio/music/set-2 --variations
```

Variation types: `full`, `ambient`, `sparse`, `tension_build`, `resolution`, `overture`

### Parallel generation

Run in two terminal tabs. M3 Max 128GB can handle both simultaneously.

```bash
# Tab 1
python generate_tracks.py --config mutant_wasteland --output_dir .../set-2 --variations

# Tab 2
python generate_tracks.py --config elemental_harmony --output_dir .../set-2 --variations
```

## Options

| Flag | Effect |
|------|--------|
| `--config <genre>` | Genre config: `low_fantasy`, `mutant_wasteland`, `elemental_harmony` |
| `--mood <name>` | Generate tracks for a single mood only |
| `--variations` | Generate all 6 variation types per mood |
| `--cpu_offload` | Reduce memory usage on low-RAM machines |
| `--dry_run` | Print plan without generating |

Each track takes ~2-5 minutes on Apple Silicon.

## Available Moods

| Genre Pack | Moods |
|------------|-------|
| low_fantasy | exploration, combat, tension, tavern, mystery, sorrow, rest |
| mutant_wasteland | exploration, combat, tension, settlement, mystery, ruins, rest |
| elemental_harmony | exploration, combat, tension, teahouse, spirit, sorrow, rest, triumph |

## Directory Structure

```
genre_packs/<genre>/audio/
├── music/
│   ├── set-1/          # Base tracks + variations (first generation run)
│   ├── set-2/          # Second generation run (--variations)
│   ├── *.ogg           # Original base tracks (pre-set-1 organization)
│   └── *_input_params.json  # Generation parameters for reproducibility
├── sfx/                # Sound effects (Kenney CC0)
└── ambience/           # Background ambient loops
```

## After Generation

1. Verify tracks exist in the set-2 directory
2. Update `audio.yaml` themes section to reference new set-2 paths
3. Commit the `.ogg` files to the genre pack's `audio/` directory

## Legacy Scripts

The per-genre scripts (`generate_sidequest_tracks.py`, `generate_wasteland_tracks.py`,
`generate_elemental_tracks.py`) still work but lack the `--variations` and `--dry_run` flags.
Prefer `generate_tracks.py` for new generation runs.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `acestep` import fails | Make sure you activated the ACE-Step `.venv`, not the sidequest one |
| `ffmpeg` not found | `brew install ffmpeg` |
| MPS/dtype errors | The script uses float32 for Apple Silicon compatibility |
