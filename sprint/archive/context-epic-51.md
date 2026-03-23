# Epic 51: Visual Polish & Pre-Generated Assets

## Overview

Pre-generate high-quality visual and audio assets for genre packs. Landmark art for world locations, production-quality music renders, cinematic scene illustrations. Assets downloaded with genre pack, not generated at runtime.

**Priority:** P2
**Repo:** sidequest (standalone)
**Stories:** 4 (12 points)

## Background

### The Runtime Generation Problem

The current pipeline generates images and music on demand during gameplay. This works for the M3 Max dev machine but creates three problems:

1. **Latency.** Even with speculative pre-rendering (`ImagePreRenderTask`), scene illustrations take 3-7 seconds. Players on lower hardware wait longer. Music generation via ACE-Step is 15-60 seconds — too slow for runtime.
2. **Quality ceiling.** Runtime generation uses fast inference settings (`infer_step=60` for ACE-Step, `schnell` variant for Flux) to keep latency acceptable. Higher-quality settings (`infer_step=100+`, Flux `dev` variant) produce dramatically better results but are too slow for real-time.
3. **Inconsistency.** Each playthrough generates different art for the same location. A tavern looks different every session. Pre-generated landmark art creates visual anchors — the Solenne market always looks the same, building location memory and world consistency.

### What Already Exists

**Image pipeline:** Fully operational. `SceneInterpreter` → `StageCue` → `PromptComposer` (genre `visual_style.yaml`) → Flux/SDXL workers → `SceneCache`. The daemon (`sidequest/media/daemon.py`) manages worker pools. Cartography rendering (`sidequest/tools/render_map.py`) already pre-generates world maps with Flux dev and LoRA presets.

**Audio pipeline:** Fully operational. `AudioInterpreter` → `AudioCue` → `LibraryBackend` (genre `audio.yaml`) → `AudioMixer`. Genre packs already store pre-generated music (`.ogg` files) alongside ACE-Step `input_params.json` metadata. The generation CLI (`sidequest/audio/generate.py`) produces tracks per mood. Low fantasy has 83 tracks, mutant wasteland has 112.

**Genre pack structure:** Each pack has `audio/music/`, `audio/sfx/`, `audio/ambience/`, `visual_style.yaml`, `audio.yaml`, and per-world `cartography.yaml` with region/landmark definitions. Worlds store optional `maps/` directories for pre-generated cartography PNGs.

### What's Missing

- **Landmark art:** World cartography defines POIs (settlements, monuments, ruins) with names and descriptions, but no pre-generated images exist for them. When a player visits Solenne for the first time, the image is generated on the fly.
- **Production music quality:** Existing tracks were generated at `infer_step=60` (fast). The `input_params.json` files are preserved, so re-rendering at `infer_step=100+` is straightforward — the prompts and seeds are already locked in.
- **Public domain sourcing:** The neon_dystopia (Pulp Noir) genre pack would benefit from real 1920s jazz recordings rather than AI-generated approximations of the style. Public domain sources exist but haven't been curated.
- **SFX coverage:** Low fantasy and mutant wasteland have SFX libraries (Kenney CC0). Newer genre packs (elemental_harmony, neon_dystopia) have empty or minimal SFX directories.

## Technical Architecture

### Asset Generation Pipeline

```
Genre Pack Definition
  ├── cartography.yaml (regions, landmarks, descriptions)
  ├── visual_style.yaml (positive/negative prompts, preferred model)
  └── audio.yaml (mood_tracks, themes, variation_types)
         │
         ▼
  Generation Tools (offline, not runtime)
  ├── render_map.py          → maps/*.png (Flux dev, LoRA presets)
  ├── render_landmarks.py    → landmarks/*.png (NEW — Flux dev, per-POI)
  ├── audio/generate.py      → audio/music/*.ogg (ACE-Step, high infer_step)
  └── manual curation         → audio/sfx/*.ogg (Kenney CC0 + sourced)
         │
         ▼
  Genre Pack Directory (committed or downloaded)
  ├── audio/music/           # .ogg + input_params.json
  ├── audio/sfx/             # .ogg (Kenney CC0 licensed)
  ├── audio/ambience/        # .ogg
  ├── worlds/{world}/maps/   # .png (cartography)
  └── worlds/{world}/landmarks/  # .png (NEW)
```

### Key Files

| File | Status | Purpose |
|------|--------|---------|
| `genre_packs/*/worlds/*/cartography.yaml` | Existing | Region/landmark definitions — source data for landmark art |
| `genre_packs/*/visual_style.yaml` | Existing | Image generation style — prompts, model choice, tag overrides |
| `genre_packs/*/audio.yaml` | Existing | Mood tracks, SFX library, mixer settings |
| `genre_packs/*/audio/music/*_input_params.json` | Existing | ACE-Step parameters — re-usable for higher quality renders |
| `sidequest/tools/render_map.py` | Existing | Cartography generation CLI — pattern for landmark tool |
| `sidequest/audio/generate.py` | Existing | ACE-Step music generation CLI |
| `sidequest/media/daemon.py` | Existing | Worker pool — Flux/SDXL/ACE-Step workers |
| `sidequest/media/prompt_composer.py` | Existing | StageCue → prompts with genre visual_style |
| `sidequest/tools/render_landmarks.py` | **New (51-1)** | Landmark art generation CLI |

### Landmark Art Design

Each POI in `cartography.yaml` has a `name`, `description`, and `type` (settlement, monument, ruin, natural, etc.). The landmark renderer:

1. Reads all regions → extracts landmarks with descriptions
2. Composes Flux dev prompts using `visual_style.yaml` positive/negative suffixes
3. Applies tier-specific prefix: settlements get "wide establishing shot", monuments get "dramatic low-angle", ruins get "atmospheric decay"
4. Generates at high quality (Flux dev variant, 1024px)
5. Stores as `worlds/{world}/landmarks/{landmark_slug}.png`
6. The runtime image pipeline checks for pre-generated landmarks before generating on the fly

### Music Quality Pipeline

Re-render existing tracks at higher quality:

1. Read `input_params.json` for each existing track
2. Override `infer_step` to 100+ (was 60)
3. Override `audio_duration` to 120s (was 60s) for production-length tracks
4. Run through ACE-Step worker
5. Apply loudnorm (`-16 LUFS` target, matching existing tracks)
6. Replace `.ogg` files in genre pack, preserve `input_params.json` with updated values

## Cross-Epic Dependencies

**Depends on:**
- Genre pack system (complete) — `GenrePackLoader`, `visual_style.yaml`, `audio.yaml`
- Render pipeline (complete) — Flux/SDXL workers, `PromptComposer`
- Audio pipeline (complete) — ACE-Step worker, `generate.py`
- Cartography system (complete) — `render_map.py` pattern

**Depended on by:**
- Any new genre pack — benefits from the landmark art pipeline and production music tooling
- Cross-genre debugging sessions — higher quality assets make visual issues more apparent

## Stories

| ID | Title | Points | Priority | Workflow |
|----|-------|--------|----------|----------|
| 51-1 | Landmark art pipeline — pre-generate cinematic images for world POIs | 5 | P2 | tdd |
| 51-2 | Production music renders — high-quality 120s tracks at infer_step 100+ | 3 | P2 | trivial |
| 51-3 | Public domain jazz sourcing — real 1920s recordings for Pulp Noir | 2 | P2 | trivial |
| 51-4 | SFX library per genre — Kenney CC0 + sourced effects for new packs | 2 | P3 | trivial |
