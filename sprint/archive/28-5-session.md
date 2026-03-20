---
story_id: "28-5"
jira_key: "MSSCI-28-5"
epic: "28"
workflow: "tdd"
---
# Story 28-5: World map generation and display

## Story Details
- **ID:** 28-5
- **Epic:** 28 — World Cartography
- **Jira Key:** MSSCI-28-5
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p2
- **Branch:** feat/28-5-world-map-generation-display
- **Stack Parent:** 28-1 (cartography data model — complete)

## Acceptance Criteria
1. World map generator: Python script using Flux Dev API to generate 1024x1024 map PNG based on cartography.yaml lore
2. Map file storage: low_fantasy/maps/world_map.png persisted and tracked in git
3. Session start integration: SidequestApp displays world map in image panel at game start
4. Map command: `/map` Discord command shows table of discovered regions and routes with distance/danger levels

## Story Context

**Epic 28: World Cartography** builds navigable world topology. 28-1 through 28-4 define the data model, GameState integration, agent awareness, and narrator context. **28-5 completes the epic** by generating and displaying the visual artifact — the world map — which provides game-grounding for players.

The map is a **view** of the graph (not the truth). It should:
- Reflect geography defined in cartography.yaml (regions, routes)
- Capture lore tone from low_fantasy/lore.yaml
- Be generated once per genre pack via Flux Dev (batch operation)
- Display at session start (visual hook for players)
- Update dynamically via `/map` command to show discovered regions/routes

## Workflow Tracking

**Workflow:** tdd (Test-Driven Development)
**Phase:** red
**Phase Started:** 2026-03-20

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20 | 2026-03-20 | - |
| red | 2026-03-20 | - | - |

## Delivery Findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings at setup stage.

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No deviations at setup stage.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story adds new module (generate_maps.py), extends GenrePack model, enhances /map command, and wires ImagePanel display

**Test Files:**
- `tests/test_world_map_generation.py` — 43 tests covering all 4 ACs + integration + edge cases

**Tests Written:** 43 tests covering 4 ACs
**Status:** RED (39 failing, 4 passing on existing ImagePanel behavior)

**Failure Categories:**
- 26 tests: `ModuleNotFoundError: No module named 'sidequest.tools'` — generate_maps.py doesn't exist yet
- 5 tests: `GenrePack` missing `world_map_path` field
- 8 tests: `map_command` doesn't accept `cartography` parameter yet
- 4 tests pass (existing ImagePanel fallback behavior — validates wiring)

**Handoff:** To Dev for implementation
