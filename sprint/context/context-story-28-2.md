---
parent: context-epic-28.md
workflow: tdd
---

# Story 28-2: GameState integration and origin seeding

## Business Context

Epic 28 introduces a navigable world graph to break SideQuest free from location-as-string isolation. Story 28-1 built the data model and loader; 28-2 integrates that topology into `GameState` and establishes the discovery tracking system.

**Why this matters:** Without GameState integration, the cartography data floats disconnected from gameplay. This story wires the graph into the game's source of truth, enabling:
- Party position tracking (`current_region`)
- Progressive discovery (`discovered_regions`, `discovered_routes`)
- Origin-seeded starting knowledge (a Hearthlands local knows home + neighbors)
- Foundation for agents to reason about travel (28-3) and narrator to describe journeys (28-4)

**Dependency:** Requires 28-1 (models exist, genre pack loads valid cartography).

## Technical Guardrails

### Reusable Patterns

**Append-only dedup pattern:** `state.py:225-228` shows the model:
```python
if "lore_established" in patch:
    for entry in patch["lore_established"]:
        if entry not in self.lore_established:
            self.lore_established.append(entry)
```

Apply this exact pattern to `discovered_regions` and `discovered_routes` — no set, no sorting, append-only with duplication check.

**apply_patch architecture:** The method is a straightforward if/elif tree (state.py:175-462). New handlers for `current_region`, `discover_regions`, `discover_routes` fit cleanly into this pattern.

**Auto-discovery rule:** When `current_region` is patched, immediately append to `discovered_regions` if not present. Treat this as a side effect of arrival, not a separate patch operation.

### Constraints

- **No per-character discovery.** Discovery is party-level, shared across all characters. No per-character fog of war (design decision in PRD).
- **Game start only.** Origin seeding happens once at session start when character(s) are created. No runtime re-seeding.
- **Cartography must exist.** Origin seeding reads from `GenrePack.cartography`. If cartography is None (backward compat for genre packs without world data), seed is empty — not an error.
- **Origin field validation.** Character origin (e.g., `"hearthlands"`) must match a region's `origin` field in cartography. If no match found, seed only the starting region (via `world.starting_region`).

## Scope Boundaries

### In Scope — 28-2

**GameState fields (new):**
- `current_region: str = ""` — party's current region ID (e.g., `"heartland"`)
- `discovered_regions: list[str] = Field(default_factory=list)` — IDs of regions the party has visited or learned about
- `discovered_routes: list[str] = Field(default_factory=list)` — route names the party knows (e.g., `"The Old King's Road"`)

**apply_patch() extensions:**
- `patch["current_region"]` → set `self.current_region`, auto-append to `discovered_regions` if not present
- `patch["discover_regions"]` → append each region ID to `discovered_regions` (append-only dedup)
- `patch["discover_routes"]` → append each route name to `discovered_routes` (append-only dedup)

**Origin seeding (session start):**
- Called once after character creation, before first agent prompt
- For each character in `GameState.characters`:
  - Read character's `origin` field (e.g., `"hearthlands"`)
  - Find region(s) in `GenrePack.cartography.regions` with matching `origin` field
  - Add that region + all adjacent regions to `discovered_regions`
  - If no origin-match found, add only `world.starting_region` (safe fallback)

**Save/load round-trip:**
- Pydantic fields serialize/deserialize automatically in `save()` and `load()`
- No custom serialization needed

**Test coverage:**
- GameState has the three new fields
- apply_patch auto-discovers on current_region arrival
- apply_patch discover_regions/routes are append-only dedup
- Origin seeding seeds correct regions based on character origin
- Save/load preserves all fields

### Out of Scope — 28-2

- **Agent integration** (28-3) — world_state agent will read/patch these fields; story 28-2 just wires the fields
- **Narrator topology context** (28-4) — narrator will reference known regions; 28-2 just tracks them
- **World map generation** (28-5) — map display reads discovered state; 28-2 doesn't generate images
- **Per-character discovery** — no fog of war per character
- **Travel command/action** — agents handle travel via patches; 28-2 just tracks state

## Acceptance Criteria Context

### AC-1: GameState fields exist and default correctly
```python
state = GameState()
assert state.current_region == ""
assert state.discovered_regions == []
assert state.discovered_routes == []
```

### AC-2: current_region auto-discovers on patch
```python
state = GameState()
state.apply_patch({"current_region": "iron_hills"})
assert state.current_region == "iron_hills"
assert "iron_hills" in state.discovered_regions

# Arriving at same region twice doesn't duplicate
state.apply_patch({"current_region": "iron_hills"})
assert state.discovered_regions.count("iron_hills") == 1
```

### AC-3: discover_regions and discover_routes are append-only dedup
```python
state = GameState()
state.apply_patch({"discover_regions": ["eastern_coast", "northern_mountains"]})
assert state.discovered_regions == ["eastern_coast", "northern_mountains"]

# Second patch appends new, skips duplicates
state.apply_patch({"discover_regions": ["northern_mountains", "drowned_marches"]})
assert state.discovered_regions == ["eastern_coast", "northern_mountains", "drowned_marches"]

# Same for routes
state.apply_patch({"discover_routes": ["The Old King's Road"]})
state.apply_patch({"discover_routes": ["The Old King's Road", "River Road"]})
assert state.discovered_routes == ["The Old King's Road", "River Road"]
```

### AC-4: Origin seeding populates starting knowledge
Given a character with `origin="hearthlands"` and cartography:
```yaml
regions:
  heartland:
    origin: hearthlands
    adjacent: [iron_hills, eastern_coast, ...]
  iron_hills:
    origin: stone_halls
    adjacent: [heartland, ...]
```

After origin seeding, Hearthlands origin should know:
- The heartland (origin match)
- Iron Hills (adjacent to heartland)
- Eastern Coast (adjacent to heartland)
- Northern Mountains (adjacent to heartland)
- Drowned Marches (adjacent to heartland)

(i.e., home region + all adjacent regions via cartography.regions[region_id].adjacent)

**Multi-character rule:** If party has two characters (one Hearthlands, one Stone Halls), `discovered_regions` is the union of both origins' starting knowledge.

### AC-5: Save/load preserves discovery state
```python
state = GameState()
state.current_region = "iron_hills"
state.discovered_regions = ["heartland", "iron_hills", "eastern_coast"]
state.discovered_routes = ["The Old King's Road", "River Road"]

path = Path("test_state.json")
state.save(path)
loaded = GameState.load(path)

assert loaded.current_region == "iron_hills"
assert loaded.discovered_regions == ["heartland", "iron_hills", "eastern_coast"]
assert loaded.discovered_routes == ["The Old King's Road", "River Road"]
```

### AC-6: Backward compatibility
Genre packs without `cartography.yaml` load correctly:
```python
# GenrePack.cartography is None
state = GameState()
# Origin seeding gracefully handles None cartography (no crash, empty seed)
```

## Implementation Notes

### Origin Seeding Algorithm

Pseudo-code for clarity:
```python
def seed_discovery_from_origins(state: GameState, cartography: CartographyConfig | None):
    if cartography is None:
        return  # No cartography data, empty discovery

    all_discovered = set()
    for char in state.characters:
        origin_value = char.origin  # e.g., "hearthlands"

        # Find region(s) matching this origin
        for region_id, region_def in cartography.regions.items():
            if region_def.origin == origin_value:
                all_discovered.add(region_id)
                # Add adjacent regions
                for adjacent_id in region_def.adjacent:
                    all_discovered.add(adjacent_id)

        # Fallback: if no origin match, add starting region
        if not any(r.origin == origin_value for r in cartography.regions.values()):
            all_discovered.add(cartography.world.starting_region)

    state.discovered_regions = list(all_discovered)
```

### Where It Lives

- New fields: `sidequest/game/state.py:GameState` (~line 50-75)
- apply_patch extensions: `sidequest/game/state.py:apply_patch()` (~line 225-229 vicinity)
- Origin seeding function: `sidequest/game/state.py` (new method or session startup hook)
  - Called from orchestrator/session startup after characters are created

### Test File Structure

Tests belong in `tests/game/test_state.py`:
- `test_gamestate_discovery_fields_default_to_empty()`
- `test_apply_patch_current_region_auto_discovers()`
- `test_apply_patch_discover_regions_append_only_dedup()`
- `test_apply_patch_discover_routes_append_only_dedup()`
- `test_origin_seeding_hearthlands_origin()`
- `test_origin_seeding_stone_halls_origin()`
- `test_origin_seeding_multi_character_union()`
- `test_origin_seeding_graceful_null_cartography()`
- `test_save_load_preserves_discovery_state()`

## Cross-Story Handoff

### To 28-3 (World State Agent)
- GameState now tracks `current_region` and discovery state
- Agent can read these fields and patch them via `apply_patch()`
- `format_cartography_context()` will use these fields to tell narrator what the party knows

### To 28-4 (Narrator)
- `format_topology_context()` will read `discovered_regions` and `discovered_routes` to know what to mention
- Party's current region is available for narrative framing

### Soft Interaction with 27 (Prompt Composer)
- If Epic 27 ships first, origin seeding context could become a prompt section
- Not a dependency — works independently either way
