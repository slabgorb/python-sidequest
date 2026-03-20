---
parent: context-epic-28.md
workflow: tdd
---

# Story 28-3: World State Agent Graph Awareness

## Business Context

The world state agent currently updates `location` as a bare string. Travel has no structure — the narrator says "you arrive somewhere" and the agent records the destination with no validation, no discovery tracking, no sense of routes or distance.

This story wires the world state agent into the cartography graph. The agent becomes topology-aware: it reads route definitions, validates travel requests against the world graph, and patches game state to track the party's current region and discovered places. Distance and danger levels flow to the narrator as dramatic weight signals, not mechanical inputs.

**What ships:**
- Agent reads `CartographyConfig` from loaded genre pack
- `format_cartography_context()` function provides party position, adjacent regions, available routes with distance/danger labels
- Agent handles travel intent: validates route existence, patches `current_region` and `discovered_regions`/`discovered_routes` via `WorldStatePatch`
- No pathfinding — agent reads the route list and makes decisions like a tabletop DM reading a hand-drawn map

## Technical Guardrails

### Reading Cartography Data

The agent receives cartography via the context system. Genre pack loading (story 28-1) adds `cartography: CartographyConfig` to the loaded `GenrePack`. This flows into the prompt context as structured data.

Agent system prompt gains a `[CARTOGRAPHY]` section documenting:
- Current region ID and name
- List of adjacent regions (by ID, name, origin)
- Available routes: `from` → `to`, `name`, `distance`, `danger`, `description`
- Discovered regions and routes (from `GameState.discovered_regions`, `GameState.discovered_routes`)

### Composing Cartography Context

Write `format_cartography_context(state: GameState, pack: GenrePack) -> str` in `sidequest/agents/world_state.py`:

```python
def format_cartography_context(state: GameState, pack: GenrePack) -> str:
    """Format cartography data for the world state agent prompt.

    Provides:
    - Party's current region (or "unknown" if not set)
    - Adjacent regions and their origin links
    - All routes from current region: name, distance, danger, description
    - Known regions and routes (from discovered_* lists)

    Returns formatted markdown section or empty string if no cartography.
    """
```

Output format (inline in world state context):
```
<!-- START: cartography -->
## Cartography

**Current Region:** The Heartland (heartland)
[prose description from region def]

**Adjacent Regions:**
- The Iron Hills (iron_hills) — local origin: stone_halls
- The Eastern Coast (eastern_coast) — local origin: river_towns
- The Northern Mountains (northern_mountains)
- The Drowned Marches (drowned_marches) — local origin: old_forest

**Available Routes:**
1. The Old King's Road → iron_hills | distance: medium | danger: moderate
   "A decayed highway, once paved, now rutted mud"
2. River Road → eastern_coast | distance: short | danger: safe
   [description]
[... more routes ...]

**Known Regions:** heartland, iron_hills, drowned_marches (3/5)
**Discovered Routes:** heartland→iron_hills, heartland→eastern_coast (2/6)
<!-- END: cartography -->
```

### Extending WorldStatePatch

The existing `WorldStatePatch` model in `sidequest/agents/world_state.py` already allows extra fields via `extra="allow"`. The agent can include:

```json
{
  "current_region": "iron_hills",
  "discover_regions": ["iron_hills"],
  "discover_routes": [{"from": "heartland", "to": "iron_hills"}],
  ...
}
```

These patch fields are new; story 28-2 extends `GameState.apply_patch()` to handle them.

**Do not** create `TravelState` or mechanical travel models. Distance/danger are context signals, not game mechanics.

### Travel Intent Recognition

The agent should recognize travel language in game context:
- "Let's head west"
- "We travel to the Iron Hills"
- "Can we reach the coast?"
- "Travel along the River Road"

When travel is requested:
1. **Parse intent:** What region is the party trying to reach?
2. **Validate route:** Does a route from `current_region` to target exist?
3. **Patch state:** Include in WorldStatePatch:
   - `current_region: target_id`
   - `discover_regions: [target_id, ...]` (auto-discovery on arrival)
   - `discover_routes: [{"from": current, "to": target}]` (if not already known)
4. **Include distance/danger as context notes** for the narrator (e.g., in `notes` field) — narrator decides narrative weight, not the agent.

If route doesn't exist, the agent patches nothing and raises a note that travel is impossible ("no direct route").

### No Pathfinding

The world graph is ~5 regions in low_fantasy. The agent reads the adjacency list and route definitions. No algorithms. If the party wants to go somewhere without a direct route, the agent says so and the narrator narrates finding an alternate path or deciding not to travel.

## Scope Boundaries

### In Scope
- Read cartography config from genre pack
- `format_cartography_context()` function
- Extend agent system prompt with `[CARTOGRAPHY]` section
- Recognize travel intents in game context
- Validate travel against route graph
- Patch `current_region`, `discover_regions`, `discover_routes`

### Out of Scope
- Narrator narration of journeys (story 28-4)
- Map display or generation (story 28-5)
- Dialog or flavor text for travel — agent only patches state
- Pathfinding algorithms
- Time/mechanical cost system
- NPC position tracking on graph

## AC Context

### Definition of Done

✓ **Agent reads cartography:** `format_cartography_context()` outputs party position, adjacent regions, available routes (distance + danger labels), discovered places
✓ **Agent handles travel:** Recognizes travel intent, validates route exists, patches `current_region` + discovery fields
✓ **TDD coverage:** All new functions have tests; agent behavior tested against mock genre pack and game state
✓ **No regressions:** Existing world state tests pass; agent handles cases where cartography is absent (backward compat)
✓ **Integration:** Agent receives cartography from composed prompt; patches flow through `GameState.apply_patch()`

### Test Scenarios

**Test 1: Format cartography context**
- Load low_fantasy genre pack with cartography
- Create GameState with `current_region=heartland`, `discovered_regions=[heartland]`
- Call `format_cartography_context(state, pack)`
- Assert output contains:
  - "The Heartland" as current region
  - All 4 adjacent regions listed
  - All 6 routes enumerated
  - Discovered regions marked as known
  - Missing regions marked as unknown

**Test 2: Valid travel patch**
- Agent receives: party at heartland, wants to travel to iron_hills
- Validate: route exists (The Old King's Road)
- Assert patch contains:
  - `current_region: "iron_hills"`
  - `discover_regions: ["iron_hills"]`
  - `discover_routes: [{"from": "heartland", "to": "iron_hills"}]`
  - Distance/danger in notes or narrative context

**Test 3: Invalid travel (no route)**
- Agent receives: party at heartland, wants to travel to drowned_marches (requires path through eastern_coast)
- Validate: no direct route
- Assert patch contains:
  - No region or discovery changes
  - Note explaining no direct route available

**Test 4: Backward compatibility**
- Genre pack without cartography (old-style)
- Agent receives empty cartography context
- `format_cartography_context()` returns empty string
- Agent ignores travel requests or handles gracefully

**Test 5: Already-discovered route**
- Agent repeats travel on a known route
- `discover_routes` patch deduplicates (story 28-2 applies `lore_established` pattern)
- No duplicate entries in state

### Acceptance Criteria

- [ ] `format_cartography_context(state, pack) -> str` implemented and tested
- [ ] WorldStatePatch accepts `current_region`, `discover_regions`, `discover_routes` (via `extra="allow"` — already there)
- [ ] Agent system prompt updated with `[CARTOGRAPHY]` section documenting graph structure
- [ ] Agent recognizes travel intent and validates routes
- [ ] Travel patch includes region update + discovery
- [ ] Distance/danger fields present in context (for narrator use in 28-4)
- [ ] All 5 low_fantasy routes + regions loaded and available
- [ ] Tests pass; no regressions in existing world state tests
