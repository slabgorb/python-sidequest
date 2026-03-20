---
parent: context-epic-28.md
workflow: tdd
---

# Story 28-5: World map generation and display

## Business Context

The World Cartography epic needs visual grounding — a pre-generated world map that players can see at session start and reference via `/map`. The cartography data defined in 28-1 (regions, routes, topology) describes the world *logically*. This story makes it *visible*.

Players need a moment of "oh, here's where we are in the world" — a map to orient themselves. The `/map` command should evolve from a bare location string into a rich view: current region, known routes, party position, and a visual map image. The TUI should display the map at session start, reinforcing the world's shape before play begins.

**Key alignment:**
- **Tabletop First:** A tabletop DM shows the map at session zero. SideQuest should too.
- **Cost Scales with Drama:** Map generation happens at build-time (genre pack creation), not runtime. Deterministic, repeatable, no latency at session start.
- **Living World:** The map reflects the authored topology from `cartography.yaml`, so world shape is consistent and intentional.

## Technical Guardrails

### Pattern: Build-Time Generation (Audio Model)

Reuse the audio generation pattern from `sidequest/audio/generate.py`:
- **Entry point:** `generate_maps.py` script in `sidequest/tools/`
- **Trigger:** Manual run at genre pack creation, not gameplay
- **Deterministic seeding:** `hash(pack_name + region)` for reproducibility
- **Output:** PNG stored in `genre_packs/{pack}/maps/world_map.png`
- **CLI structure:** Click-based, with `--dry-run`, `--output-dir`, optional flags

### Flux Tier Configuration

The `CARTOGRAPHY` tier is already defined in `sidequest/media/flux_config.py`:
- Model: Flux Dev (not Schnell)
- Resolution: 1024×1024
- Steps: 28
- Guidance scale: 3.5

Reuse this config — do not create a new tier.

### Prompt Composition

`generate_maps.py` composes a Flux prompt from:
1. **Base style:** `world.map_style` from `cartography.yaml` (e.g., "fantasy world map, ink and parchment, hand-drawn cartography")
2. **Regions:** Region names, descriptions, and visual tags from regions list
3. **Routes:** Route descriptions and danger levels for narrative grounding
4. **Visual style:** Fields from `visual_style.yaml` (if present in genre pack)

Prompt should weave these into a single cohesive Flux prompt that describes a cohesive map image.

### ImagePanel Integration

The TUI `ImagePanel` widget (in `sidequest/ui/image_panel.py`) already:
- Displays images via iTerm2 imgcat protocol
- Falls back to text descriptions on non-iTerm2 terminals
- Handles path loading and validation

Reuse the existing `display_image()` or `display_render_result()` interface — do not reimplement image display.

### Genre Pack Loader Pattern

Extend the `_FILE_MAP` pattern used in `sidequest/genre/loader.py`:
- Add `"maps"` as a directory (optional) to `_FILE_MAP`
- Loader discovers `genre_packs/{pack}/maps/world_map.png` if it exists
- Store path in `GenrePack` as `world_map_path: Path | None`
- No validation required — map existence is optional

### Reuse Inventory Pattern

Cross-validation and optional file patterns from 28-1 (`sidequest/genre/models.py`):
- Region/route references are valid (enforced by 28-1)
- Visual style references (if used) follow existing tag patterns

## Scope Boundaries

### In Scope

1. **`generate_maps.py` script**
   - Reads `cartography.yaml` from a genre pack directory
   - Composes Flux Dev prompt from regions, routes, map style, and visual style
   - Uses deterministic seeding: `int(hashlib.sha256(f"{pack_name}+world_map".encode()).hexdigest()[:8], 16)`
   - Calls Flux worker via existing renderer infrastructure
   - Saves 1024×1024 PNG to `genre_packs/{pack}/maps/world_map.png`
   - Supports `--dry-run`, `--output-dir`, and optional `--pack` flag (defaults to `low_fantasy`)

2. **`/map` command enhancement**
   - Extend existing `sidequest/discord/commands/map.py`
   - Output a Rich table with:
     - Column 1: Region name (★ for current region)
     - Column 2: Known routes (name, distance, danger)
     - Column 3: Discovery status (visited, heard rumors, unknown)
   - Include party position indicator (current region marked with ★)
   - Append world map image (if available and render queue is ready)
   - Text fallback when map unavailable

3. **TUI session-start display**
   - After `GameState` loads at session start, display world map in `ImagePanel`
   - Use `GenrePack.world_map_path` (from loader) to locate image
   - Pass image to `ImagePanel.display_image()` with description
   - Example description: "The Shattered Reach — your world awaits"
   - No blocking — display in background if image load is slow

4. **Genre pack loader integration**
   - Extend `_FILE_MAP` to discover `maps/world_map.png` (optional file)
   - Store path in `GenrePack.world_map_path: Path | None`
   - Loader validates file exists at discovered path (no other validation needed)

### Out of Scope

- **Interactive/zoomable maps** — Static PNG only
- **Region-level maps** — One world map per genre pack (no sub-regions or local maps)
- **Per-character fog of war** — Party-level discovery only (enforced by 28-2)
- **NPC position tracking** — NPCs keep existing `location: str` field
- **Procedural map generation** — Maps are pre-generated, not runtime-generated
- **Text overlay on maps** — Flux handles text in prompt; post-processing text overlay is future work
- **Discord native map embed** — TUI and text fallback only; Discord image upload is future work

## Acceptance Criteria

### AC-1: Map Generation Script
- [ ] `generate_maps.py` reads `cartography.yaml` from genre pack directory
- [ ] Script composes Flux Dev prompt from regions + routes + map style + visual style
- [ ] Deterministic seeding: same pack always produces same map (reproducible)
- [ ] Outputs PNG to `genre_packs/{pack}/maps/world_map.png`
- [ ] Supports `--dry-run` (print generation plan without running Flux)
- [ ] Supports `--output-dir` override (default: genre pack root)
- [ ] Supports `--pack` flag (default: `low_fantasy`)
- [ ] Script runs successfully for `low_fantasy` with existing `cartography.yaml`

### AC-2: Genre Pack Loader Integration
- [ ] `_FILE_MAP` discovers `maps/world_map.png` as optional file
- [ ] `GenrePack` gains `world_map_path: Path | None` field
- [ ] Loader validates PNG file exists at discovered path
- [ ] `low_fantasy` genre pack loader reads world map successfully

### AC-3: `/map` Command Enhancement
- [ ] `/map` outputs Rich table with region names, routes, and discovery status
- [ ] Current region marked with ★ (party position)
- [ ] Routes show distance (short/medium/long) and danger (safe/moderate/dangerous/deadly)
- [ ] Text fallback when no image available
- [ ] Image appended (if available and render queue ready)
- [ ] Command works with and without active `GameState`

### AC-4: TUI Session-Start Display
- [ ] On session load, `ImagePanel` displays world map from `GenrePack.world_map_path`
- [ ] Description shown: "The {world_name} — your world awaits"
- [ ] Image loads asynchronously (no session blocking)
- [ ] Falls back gracefully if map missing (shows text fallback)
- [ ] Works on iTerm2 and non-iTerm2 terminals

### AC-5: Test Coverage (TDD)
- [ ] Unit tests for `generate_maps.py` prompt composition logic
- [ ] Test deterministic seeding (same inputs → same seed)
- [ ] Test genre pack loader discovers `world_map.png`
- [ ] Test `/map` command with and without world map
- [ ] Test `ImagePanel` displays map at session start
- [ ] Integration test: full flow from `cartography.yaml` → map generation → `/map` display

## Dependencies

### Hard Dependency
- **Story 28-1:** Cartography data model and loader must ship first (provides `cartography.yaml` structure and validation)

### Soft Dependencies
- **Story 28-2:** GameState integration provides `current_region` and `discovered_regions` for `/map` table (but story can develop in parallel once 28-1 ships)
- **Existing infrastructure:** Flux CARTOGRAPHY tier, ImagePanel widget, genre pack loader, Click CLI patterns

## Technical Notes

### Prompt Composition Example

```
Generate a fantasy world map based on this world topology:

World: The Shattered Reach
Map Style: fantasy world map, ink and parchment, hand-drawn cartography

Regions (marked on map):
- The Heartland (center): Rolling farmland scarred by old battlefields
- The Iron Hills (west): Western hills with played-out silver mines
- The Eastern Coast (east): Fishing villages and fortified port towns
- The Northern Mountains (north): Cold peaks, few passes
- The Drowned Marches (south): Marshland, dangerous and avoided

Routes (drawn on map):
- Heartland ↔ Iron Hills: "The Old King's Road" (medium distance, moderate danger)
- Heartland ↔ Eastern Coast: "River Road" (short distance, safe)
- Heartland ↔ Drowned Marches: "South Track" (medium distance, dangerous)
- Heartland ↔ Northern Mountains: "Mountain Pass" (long distance, dangerous)
- Iron Hills ↔ Northern Mountains: "Miners' Trail" (medium distance, moderate danger)
- Eastern Coast ↔ Drowned Marches: "Marsh Road" (medium distance, dangerous)

Visual style: hand-drawn, fantasy cartography, aged parchment, river rendered in blue, mountain peaks in gray, forests in green, settled areas in tan, dangerous regions darker.

Create a cohesive, beautiful map showing all regions and routes.
```

### Seeding Strategy

```python
import hashlib

def compute_seed(pack_name: str) -> int:
    """Deterministic seed from genre pack name."""
    key = f"{pack_name}+world_map"
    digest = hashlib.sha256(key.encode()).hexdigest()
    return int(digest[:8], 16)
```

Same pack, same seed → Flux produces identical output (with same Flux version).

## Implementation Notes

- **Audio pattern reuse:** Closely mirror `audio/generate.py` structure (CLI, dry-run, seed computation)
- **Flux wiring:** Use existing `render_queue` and `RenderTier.CARTOGRAPHY` — no new infrastructure needed
- **No TravelState:** Map generation is separate from travel mechanics (which come in 28-3, 28-4)
- **Backward compat:** Genre packs without `cartography.yaml` skip map generation (no error, no map displayed)
