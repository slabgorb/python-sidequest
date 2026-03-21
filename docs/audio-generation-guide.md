# Audio Generation Guide

Generate background music tracks for genre packs using ACE-Step.

## Prerequisites

- **ACE-Step** cloned at `/Users/keithavery/Projects/ACE-Step` with its own `.venv`
- **ffmpeg**: `brew install ffmpeg`

## Quick Start

### low_fantasy

```bash
cd /Users/keithavery/Projects/ACE-Step
source .venv/bin/activate
python generate_sidequest_tracks.py --output_dir /Users/keithavery/Projects/sq-2/genre_packs/low_fantasy/audio/music
```

### mutant_wasteland

```bash
cd /Users/keithavery/Projects/ACE-Step
source .venv/bin/activate
python generate_wasteland_tracks.py --output_dir /Users/keithavery/Projects/sq-2/genre_packs/mutant_wasteland/audio/music
```

### Both in parallel

Run in two terminal tabs. Mac can handle both simultaneously if you have enough RAM (each takes ~4-6GB).

**Tab 1:** low_fantasy generation (command above)
**Tab 2:** mutant_wasteland generation (command above)

## Options

| Flag | Effect |
|------|--------|
| `--mood exploration` | Generate tracks for a single mood only |
| `--cpu_offload True` | Reduce memory usage on low-RAM machines |

Each track takes ~2-5 minutes on Apple Silicon.

## Available Moods

| Genre Pack | Moods |
|------------|-------|
| low_fantasy | exploration, combat, tension, tavern, mystery, sorrow, rest |
| mutant_wasteland | exploration, combat, tension, settlement, mystery, ruins, rest |

## After Generation

Commit the `.ogg` files to the genre pack's `audio/music/` directory.

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `acestep` import fails | Make sure you activated the ACE-Step `.venv`, not the sidequest one |
| `ffmpeg` not found | `brew install ffmpeg` |
| MPS/dtype errors | The script uses float32 for Apple Silicon compatibility — check you're on the latest version of the generate script |
