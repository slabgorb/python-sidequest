# PRD: World Cartography

*The Greyvein River bisects the region, its tributaries forming natural borders between territories. The player has never seen it — and has no way to get there.*

## Problem Statement

The Shattered Reach has detailed geography — river valleys, mountain ranges, marshland, silver mines, fishing villages, fortified ports. The lore describes it. The narrator references it. But `GameState.location` is a bare string. There is no world topology — no adjacency, no routes, no distances, no fog of war, no world map.

This creates three problems:

1. **No spatial sense.** The player can't answer "where am I in the world?" or "how far is the eastern coast?" The narrator mentions places but they exist in a void — disconnected names with no relationships.

2. **No travel.** Moving between locations is purely narrative — the narrator says you arrive somewhere. There's no concept of routes, travel time, or danger en route. The world state agent can't reason about geography because there's no geography data to reason about.

3. **No discovery.** There's no fog of war, no progressive reveal, no sense that the world extends beyond what you've seen. Tabletop RPGs thrive on the map gradually filling in — the blank edges that invite exploration. SideQuest has no map to fill in.

### SOUL.md Alignment

> **Tabletop First, Then Better.** Design as a tabletop DM would — then leverage the medium.

A tabletop DM has a world map at session zero. Players reference it constantly. The DM knows that the Iron Hills are three days west and the road is dangerous. SideQuest should too — and can do better by making the map a living, progressively revealed system rather than a static handout.

> **Cost Scales with Drama.** Computational effort should follow narrative weight.

Travel cost scales with drama, not distance. A routine trip is a narrative smash cut. A dramatic journey gets encounters, weather, character moments. The topology gives the narrator the signal; the narrator decides the weight.

> **Living World.** NPCs act on their own goals. The world doesn't pause.

A world graph means NPCs exist *somewhere* in the world. The world state agent can reason about faction territories, trade routes, and who controls which region. Geography becomes a character in the story.

## Target User

**Primary:** The session operator and players who want to inhabit a world with shape — where "we head west" has a destination, a route, and a journey.

**Secondary:** Genre pack authors who define world topology alongside lore, making their settings navigable out of the box.

## Current Architecture

### What exists

| Component | Status | What it does |
|-----------|--------|-------------|
| `GameState.location: str` | Built | Bare string — no structure |
| `lore.yaml` geography | Built | Prose description of world geography |
| `lore_established: list[str]` | Built | Append-only fact tracking — reusable for discovery |
| `NPC.location: str` | Built | NPC location as string |
| `points_of_interest: list[dict]` | Built | Scene-level landmarks |
| `visual_tag_overrides` | Built | 14 location types → visual prompt fragments |
| `char_creation.yaml` origins | Built | Hearthlands, Stone Halls, Old Forest, River Towns |
| Flux Dev CARTOGRAPHY tier | Built | 1024x1024, 28 steps, FluxWorker wired |
| `/map` Discord command | Built | On-demand current location map |
| Audio pre-generation pattern | Built | Build-time asset creation from genre pack data |

### What doesn't exist

| Component | What's needed |
|-----------|--------------|
| World topology | Location graph with regions, routes, distances, danger |
| Travel mechanics | World state agent reasoning about routes and travel |
| Progressive reveal | Discovery tracking, origin seeding, fog of war |
| World map | Pre-generated map image from topology data |
| Map display | TUI/Discord rendering of known world |

## Solution: Navigable World Graph with Progressive Reveal

A `cartography.yaml` file in the genre pack defines world topology (regions, routes, distances, danger levels). The graph is the truth; the map image is a view. Character origin seeds starting knowledge. Discovery expands through play. Travel follows narrative beats — cost scales with drama.

### `cartography.yaml` — One File, Both Topology and Visual

```yaml
world:
  name: "The Shattered Reach"
  starting_region: heartland
  map_style: "fantasy world map, ink and parchment, hand-drawn cartography"
  map_resolution: [1024, 1024]

regions:
  heartland:
    name: "The Heartland"
    description: "Rolling farmland scarred by old battlefields"
    origin: "hearthlands"
    adjacent: [iron_hills, eastern_coast, drowned_marches, northern_mountains]

  iron_hills:
    name: "The Iron Hills"
    description: "Western hills with played-out silver mines and bandit warrens"
    origin: "stone_halls"
    adjacent: [heartland, northern_mountains]

  eastern_coast:
    name: "The Eastern Coast"
    description: "Fishing villages and fortified port towns"
    origin: "river_towns"
    adjacent: [heartland, drowned_marches]

  northern_mountains:
    name: "The Northern Mountains"
    description: "Cold peaks, Ashen Veil monastery, few passes"
    adjacent: [iron_hills, heartland]

  drowned_marches:
    name: "The Drowned Marches"
    description: "Southern marshland, dangerous, avoided by most"
    origin: "old_forest"
    adjacent: [heartland, eastern_coast]

routes:
  - from: heartland
    to: iron_hills
    name: "The Old King's Road"
    distance: medium
    danger: moderate
    description: "A decayed highway, once paved, now rutted mud"

  - from: heartland
    to: eastern_coast
    name: "River Road"
    distance: short
    danger: safe

  - from: heartland
    to: drowned_marches
    name: "South Track"
    distance: medium
    danger: dangerous

  - from: heartland
    to: northern_mountains
    name: "Mountain Pass"
    distance: long
    danger: dangerous

  - from: iron_hills
    to: northern_mountains
    name: "Miners' Trail"
    distance: medium
    danger: moderate

  - from: eastern_coast
    to: drowned_marches
    name: "Marsh Road"
    distance: medium
    danger: dangerous
```

### Travel via Narrative Beats

Distance maps to narrative weight, not mechanical time:

| Distance | Narrative Treatment | Example |
|----------|-------------------|---------|
| `short` | Smash cut — brief transition | "Two days later, you arrive at the coast." |
| `medium` | One scene — encounter opportunity | Narrator describes the journey, danger field signals weight |
| `long` | Multiple scenes — full journey arc | Encounters, weather, character moments over several exchanges |

**No travel penalty.** Routine travel is cheap. Dramatic journeys earn screen time. The danger field signals encounter weight — not a random roll, but context for the narrator's judgment. Like in movies: you don't spend 20 minutes in a taxi from the airport unless the taxi ride IS the scene.

### Progressive Reveal

**Session start:** Character picks origin → seeds `discovered_regions` with home region + adjacent regions they'd know about. A Hearthlands local knows the Heartland well and has heard of the Iron Hills to the west. A Stone Halls local knows the Iron Hills and the northern passes.

**During play:**
- Arriving at a region auto-discovers it
- NPC mentions a distant region → world state patches `discover_regions`
- Finding a map/journal → batch discovery
- All flows through existing `apply_patch` (same pattern as `lore_established`)

**Player visibility (`/map`):**
```
═══ The Shattered Reach ═══
★ The Heartland (you are here)
  → Iron Hills via Old King's Road (medium, moderate)
  → Eastern Coast via River Road (short, safe)
  → Drowned Marches via South Track (medium, dangerous)
  ○ Northern Mountains (heard rumors)
```

Plus the pre-generated world map image in terminals that support it.

## Functional Requirements

### FR-1: Cartography Data Model
Add `RegionDef`, `RouteDef`, and `CartographyConfig` Pydantic models to `sidequest/genre/models.py`. Add `cartography` field to `GenrePack`. Extend `_FILE_MAP` in `loader.py` to discover `cartography.yaml` (optional). Cross-validate region references, route endpoints, and origin links.

### FR-2: GameState Integration
Add `current_region`, `discovered_regions`, `discovered_routes` to `GameState`. Extend `apply_patch()` with auto-discovery on arrival. Seed discovery from character origin at game start. Save/load round-trip.

### FR-3: World State Agent Graph Awareness
World state agent reads cartography data. Handles travel requests — checks route existence, patches region and discovery state. Distance and danger provided as narrator context via `format_cartography_context()`.

### FR-4: Narrator Topology Context
`format_topology_context()` gives narrator party position, known regions, route descriptions. Narrator references geography naturally. Narrative beats contract: short=cut, medium=scene, long=multi-scene. Danger signals encounter weight.

### FR-5: World Map Generation and Display
`generate_maps.py` script generates world map from cartography + visual_style via Flux Dev. Deterministic seeding. Stored in `genre_packs/{pack}/maps/`. `/map` command shows image + Rich table of known regions/routes. TUI image panel at session start.

## Non-Functional Requirements

NFR-1: **Backward Compatible** — Genre packs without `cartography.yaml` work unchanged. All new GameState fields default to empty.

NFR-2: **No Pathfinding** — Graph is ~5 regions. World state agent reads the route list. No algorithms needed.

NFR-3: **Build-Time Map Generation** — World map pre-generated at 1024x1024 via Flux Dev. No runtime map generation for world maps.

NFR-4: **Reproducible** — Deterministic seeding from `hash(pack_name + region)`. Same inputs produce same map.

NFR-5: **Party-Level Discovery** — `discovered_regions` and `discovered_routes` are shared across all characters. No per-character fog of war.

## Story Breakdown

| # | Story | Points | Deps | What Ships |
|---|-------|--------|------|-----------|
| 1 | **Cartography data model + loader** | 3 | None | `RegionDef`, `RouteDef`, `CartographyConfig` models. `_FILE_MAP` entry. Cross-validation. `cartography.yaml` for low_fantasy with 5 regions and 6 routes. |
| 2 | **GameState integration + origin seeding** | 3 | 1 | `current_region`, `discovered_*` fields. `apply_patch()` extensions. Origin seeding from char_creation. Save/load round-trip. |
| 3 | **World state agent graph awareness** | 3 | 2 | Agent reads cartography, handles travel, patches region + discovery. `format_cartography_context()` for prompt. |
| 4 | **Narrator topology context** | 3 | 2 | `format_topology_context()` for narrator. Narrative beats contract. Narrator references geography naturally. |
| 5 | **World map generation + display** | 3 | 1 | `generate_maps.py`, Flux Dev prompt composition, `/map` with Rich table + image, TUI session-start display. |

**Total: 15 points across 5 stories.**

### Critical Path

```
Story 1 (model) → Story 2 (state) → Story 3 (world state agent)
                                   → Story 4 (narrator)
                → Story 5 (map gen + display)
```

Stories 3, 4, and 5 can run in parallel after story 2.

## Non-Goals

- **Per-character fog of war.** Party-level discovery only.
- **Sub-location graphs.** Rooms, dungeons stay as freeform `location` strings.
- **Pathfinding algorithms.** LLM reads the graph.
- **Time/calendar system.** Narrator narrates duration.
- **Random encounter tables.** Narrator decides based on danger level.
- **Procedural world generation.** Authored YAML.
- **Interactive/zoomable maps.** Static image + text table.
- **Region maps.** One world map only in MVP.
- **Discord map integration.** TUI only in MVP.
- **NPC position tracking on graph.** NPCs keep existing `location: str`.

## Success Metrics

- **World graph loads for low_fantasy** — 5 regions, 6 routes, validated cross-references
- **Origin seeds discovery** — Hearthlands origin starts knowing heartland + adjacent regions
- **Travel works** — "head west" results in region change + discovery update + narrator journey description
- **Narrative beats respected** — short travel is a cut, medium is a scene, long is multi-scene
- **World map displayed** — 1024x1024 map shown at session start in TUI
- **`/map` shows known world** — Rich table with party position, known routes, danger levels

## Open Questions

1. **Text rendering on world map.** Flux handles text well at 1024x1024 for title cards. At world map scale with 5 region labels + river name, text may be illegible. May need post-process text overlay.

2. **Map style.** Ink and parchment (map as world artifact) vs watercolor (matching scene art). Leaning ink/parchment — maps should look like something a character would carry.

3. **Multi-party origin knowledge.** If one character is from the Hearthlands and another from the Stone Halls, the party's combined starting knowledge is larger. Is this the union of both origins' known regions? (Probably yes — the party shares what they know.)
