# Epic 28: World Cartography

## Overview

The World Cartography epic builds a navigable world graph for SideQuest genre packs. A new `cartography.yaml` file defines regions, routes with distance and danger levels, and map generation hints. GameState tracks the party's current region and discovered locations. Character creation origins seed starting knowledge. The world state agent handles travel by reading the graph. The narrator uses topology context to describe journeys with weight proportional to drama. A pre-generated world map image provides visual grounding.

The graph is the truth; the map is a view.

**Priority:** P1
**Repo:** sidequest
**Stories:** 5 (15 points)

| Story | Title | Points | Status | Workflow |
|-------|-------|--------|--------|----------|
| 28-1 | Cartography data model and loader | 3 | backlog | tdd |
| 28-2 | GameState integration and origin seeding | 3 | backlog | tdd |
| 28-3 | World state agent graph awareness | 3 | backlog | tdd |
| 28-4 | Narrator topology context | 3 | backlog | tdd |
| 28-5 | World map generation and display | 3 | backlog | tdd |

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **PRD: World Cartography** (`docs/prd-world-cartography.md`) | All — problem statement, data model, travel mechanics, progressive reveal, FRs, story breakdown |
| **Plan file** (`~/.claude/plans/soft-baking-snowglobe.md`) | Approved implementation plan with data models, apply_patch extensions, travel flow, reuse patterns |
| **Architecture** (`docs/architecture.md`) | Orchestrator, agents, genre system, GameState |
| **Lore** (`genre_packs/low_fantasy/lore.yaml`) | Geography prose — source for region descriptions |
| **Character Creation** (`genre_packs/low_fantasy/char_creation.yaml`) | Origins scene — Hearthlands, Stone Halls, Old Forest, River Towns |

## Background

### The Problem: A World Without Shape

`GameState.location` is a bare string. The narrator mentions the Iron Hills but there's no data defining where they are relative to the Heartland, what route connects them, or how dangerous the journey is. Travel is purely narrative — "you arrive somewhere" with no topology behind it. There's no fog of war, no progressive reveal, no sense that the world extends beyond the current scene.

### What This Epic Provides

A `cartography.yaml` file in each genre pack defines world topology: 5 regions connected by 6 routes, each with distance (short/medium/long) and danger (safe/moderate/dangerous/deadly) levels. GameState gains `current_region`, `discovered_regions`, and `discovered_routes` fields following the `lore_established` append-only dedup pattern. Character origins seed starting knowledge — a Hearthlands local knows the Heartland and has heard of neighboring regions. Travel uses narrative beats: short = smash cut, medium = one scene, long = multi-scene journey. A pre-generated 1024x1024 world map provides visual grounding.

### Key Design Decisions

1. **Travel via narrative beats** — distance maps to narrative weight, not mechanical time. Cost scales with drama. No travel penalty like video games.
2. **No TravelState model** — world state agent patches `current_region` directly. Distance/danger fields are prompt context for the narrator, not inputs to a state machine.
3. **No pathfinding** — graph is ~5 regions. The LLM reads the route list, same as a tabletop DM with a map.
4. **Party-level discovery** — shared `discovered_regions`, not per-character fog of war.
5. **Origin seeding** — each region has an `origin` field linking to char_creation choices. Starting knowledge varies by character background.

## Technical Architecture

### Component Structure

```
sidequest/
├── genre/
│   ├── models.py           # RegionDef, RouteDef, CartographyConfig (NEW - 28-1)
│   └── loader.py           # _FILE_MAP entry for cartography.yaml (UPDATE - 28-1)
├── game/
│   └── state.py            # current_region, discovered_* fields (UPDATE - 28-2)
├── agents/
│   ├── world_state.py      # format_cartography_context(), travel handling (UPDATE - 28-3)
│   └── narrator.py         # format_topology_context(), narrative beats (UPDATE - 28-4)
├── tools/
│   └── generate_maps.py    # Flux Dev map generation script (NEW - 28-5)
├── discord/commands/
│   └── map.py              # Rich table of known regions/routes (UPDATE - 28-5)
└── ui/
    └── image_panel.py      # World map at session start (UPDATE - 28-5)

genre_packs/
└── low_fantasy/
    ├── cartography.yaml    # NEW — 5 regions, 6 routes, map config
    └── maps/
        └── world_map.png   # NEW — pre-generated 1024x1024
```

### Data Flow

```
Genre Pack (YAML)                    Session Start
    │                                       │
    ├── cartography.yaml ──> GenrePack ────>│ origin seeding
    │     regions                           │ discovered_regions from char origin
    │     routes                            v
    │     map config                 GameState
    │                                  current_region
    │                                  discovered_regions
    │                                  discovered_routes
    │                                       │
    │                              ┌────────┴────────┐
    │                              v                  v
    │                     World State Agent    Narrator Agent
    │                     reads graph          reads topology
    │                     handles travel       describes journey
    │                     patches discovery    narrative beats
    │                         28-3                28-4
    │                              │
    │                              v
    │                     apply_patch()
    │                     current_region
    │                     discover_regions
    │                     discover_routes
    │
    └── maps/world_map.png
        displayed at session start (28-5)
```

### Key Interfaces

**Cartography loader (28-1):** `_FILE_MAP` gains entry for `cartography.yaml` as optional file. Cross-validation: region adjacency references valid region IDs, route endpoints reference valid regions, origin fields reference valid char_creation choices.

**GameState patch (28-2):** `apply_patch()` gains `current_region`, `discover_regions`, `discover_routes` handlers. Auto-discovery on region arrival. Origin seeding at game start reads cartography regions with matching `origin` field.

**World state agent (28-3):** `format_cartography_context()` provides party position, adjacent regions, available routes with distance/danger. Agent handles travel by checking route existence and patching region + discovery state.

**Narrator (28-4):** `format_topology_context()` provides party position, known regions, route descriptions. Narrative beats contract: short=cut, medium=scene, long=multi-scene. Danger signals encounter weight.

### Reusable Patterns

| Pattern | Source | Reuse |
|---------|--------|-------|
| `lore_established` append-only dedup | `state.py:225-228` | `discovered_regions`, `discovered_routes` |
| `_FILE_MAP` optional file | `loader.py:27-41` | `cartography.yaml` |
| Cross-validation | `models.py:333` (inventory) | Region/route/origin validation |
| `format_trope_context()` | `narrator.py:184-224` | `format_topology_context()` |
| Audio `generate.py` | `audio/generate.py` | `generate_maps.py` structure |
| Flux CARTOGRAPHY tier | `flux_config.py:33` | Map generation |

## Cross-Epic Dependencies

**Depends on:**
- None. All integration points (GameState, agents, loader) are existing infrastructure.

**Depended on by:**
- RAG Lore Retrieval (future) — location-aware lore retrieval could use region context to pull relevant fragments.
- NPC graph positioning (future) — NPCs could be placed at graph regions instead of string locations.
- Calendar/time system (future) — travel duration could feed a game calendar if one is built.

**Soft interaction with:**
- Epic 27 (Prompt Composer) — topology context sections would slot cleanly into the composer's section taxonomy if Epic 27 ships first. Not a dependency — works with or without.
- Epic 26 (Alignment Axes) — tone axes could influence how the narrator describes travel (comedic journey vs grimdark march). Orthogonal — no code dependency.
