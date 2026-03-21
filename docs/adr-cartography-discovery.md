# ADR: Cartography — Graph-Based World Topology with Origin-Seeded Discovery

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Players need a sense of geography — where they are, what's nearby, how far away things are. Tabletop DMs track this with maps. SideQuest needs a data structure that:
1. Represents the world as connected regions
2. Supports fog-of-war (undiscovered regions)
3. Seeds starting knowledge from character backstory
4. Feeds geography context into agent prompts

## Decision

**The world is a directed graph of `RegionDef` nodes connected by `RouteDef` edges, defined in the genre pack's `topology.yaml`. Discovery state is tracked in GameState. Character origins auto-seed starting region knowledge.**

### Graph Structure

```yaml
# topology.yaml
world_name: "The Shattered Reach"
starting_region: heartland

regions:
  heartland:
    name: "The Heartland"
    description: "Fertile river-valley farmland scarred by old battlefields"
    origin: origin_soldier    # Links to char_creation scene ID
    adjacent: [borderlands, coast]

  borderlands:
    name: "The Borderlands"
    description: "Lawless frontier between civilization and wilderness"
    origin: origin_ranger
    adjacent: [heartland, wilds]

  coast:
    name: "The Sundered Coast"
    description: "Trading ports and fishing villages along a rocky shore"
    origin: origin_merchant
    adjacent: [heartland]

routes:
  - from_id: heartland
    to_id: borderlands
    name: "The King's Road"
    distance: medium       # short/medium/long
    danger: moderate       # safe/moderate/dangerous/deadly
```

### Origin-Seeded Discovery

When a character is created, their origin hook links to a region's `origin` field:

```python
def seed_discovery_from_origins(game_state, cartography_config):
    for character in game_state.characters:
        for hook in character.hooks:
            if hook.type == HookType.ORIGIN:
                # Find region where origin field matches
                for region_id, region in cartography_config.regions.items():
                    if region.origin == hook.source_scene:
                        game_state.discovered_regions.add(region_id)
                        # Also discover adjacent regions
                        for adj in region.adjacent:
                            game_state.discovered_regions.add(adj)

    # Always discover starting region
    game_state.current_region = cartography_config.starting_region
    game_state.discovered_regions.add(cartography_config.starting_region)
```

A soldier's character knows the heartland and its neighbors. A merchant knows the coast. This means different characters start with different geographic knowledge — the world map is personal.

### Agent Integration

**Narrator:** Receives `format_topology_context()` — a text description of the current region, adjacent regions, and available routes. This grounds movement narration in actual geography.

**World State:** Receives the topology graph for validating location changes. Can discover new regions when the player travels.

**NPC Agent:** Knows which NPCs are associated with which regions, grounding NPC knowledge in geography.

### Validation

`CartographyConfig.validate_references()` checks at load time:
- All adjacency references point to existing regions
- All route endpoints exist
- All origin references match char_creation scene IDs
- Starting region exists

## Consequences

**Positive:**
- World feels connected and navigable, not random
- Origin-seeded discovery personalizes the map to the character
- Graph structure supports pathfinding, travel time, and danger assessment
- Validation catches topology errors at genre pack load time
- Agent prompts are grounded in actual geography

**Negative:**
- Topology authoring requires thinking about the world as a graph
- Discovery state adds to GameState serialization size
- Route attributes (distance, danger) need to be narratively incorporated — not just mechanical
- Undiscovered regions are invisible — the player doesn't know what they're missing
