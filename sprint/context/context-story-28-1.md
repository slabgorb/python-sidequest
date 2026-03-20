---
parent: context-epic-28.md
workflow: tdd
---

# Story 28-1: Cartography data model and loader

## Business Context

Currently, `GameState.location` is a bare string with no world topology. The narrator mentions the Iron Hills but there's no data defining where they are, what route connects them, or how dangerous the journey is. Travel is purely narrative — no spatial sense, no routes, no discovery mechanics.

This story provides the data foundation for a navigable world. `cartography.yaml` will define regions connected by routes with distance and danger levels. The graph becomes the source of truth for the world; the map image is a view of that truth.

**Key Design**: This is a build-time data model for genre packs. We're not building a world generator — authors hand-author YAML. We're not building algorithms — the LLM reads the graph like a tabletop DM with a map.

**Success**: low_fantasy genre pack loads with 5 regions, 6 routes, validated cross-references. The data model is ready for GameState integration (28-2) and agent consumption (28-3, 28-4, 28-5).

## Technical Guardrails

### Must:
- **TDD workflow**: Red-Green-Refactor. Write failing tests first. Models must be testable; loaders must validate on load, not at runtime.
- **Pydantic v2**: Match existing patterns in `sidequest/genre/models.py` — `BaseModel` with `ConfigDict(extra="allow")`, use `@model_validator`, field validation via `Field()`.
- **Cross-validation after assembly**: Validate region adjacency refs, route endpoints, and origin links *after* the full pack is loaded, not during model construction. Pattern: `InventoryConfig.validate_references()` called by loader (models.py:333, loader.py:150-156).
- **Optional file in loader**: `cartography.yaml` is optional in `_FILE_MAP`. Genre packs without cartography work unchanged.
- **Enum values stored as strings**: `TravelDistance` and `DangerLevel` enums use string values for YAML readability — use `use_enum_values=True` in `ConfigDict`.
- **Origin field links to char_creation**: Each region's `origin` field must reference a valid `char_creation` scene ID. This gets seeded into discovery in 28-2.

### Must NOT:
- **No pathfinding logic**: Routes are a list, not a graph algorithm. Agent reads the list.
- **No bidirectional route deduplication**: Store routes as written in YAML. Agent/narrator reads both directions if needed.
- **No nested Pydantic recursion**: Keep models flat — RegionDef is a dict value, not nested objects with backlinks.
- **No async or runtime generation**: All data is static YAML. No async validation, no dynamic discovery at load time.

## Scope Boundaries

### In:
- **RegionDef model**: `id` (inferred from dict key), `name`, `description`, `origin` (links to char_creation), `adjacent` (list of region IDs)
- **RouteDef model**: `from_id`, `to_id`, `name`, `distance` (enum), `danger` (enum), `description`, optional `bidirectional` field (ignored for now — routes stored as written)
- **CartographyConfig model**: `world_name`, `starting_region`, `map_style` (prompt fragment for Flux), `map_resolution` ([width, height]), `regions` (dict[str, RegionDef]), `routes` (list[RouteDef])
- **TravelDistance enum**: `short`, `medium`, `long` (string values for YAML)
- **DangerLevel enum**: `safe`, `moderate`, `dangerous`, `deadly` (string values for YAML)
- **Cross-validation**: After loader assembles pack, validate:
  - Region `adjacent` list contains only valid region IDs
  - Route `from_id` and `to_id` reference valid regions
  - Region `origin` field references a valid char_creation scene ID (only if origin is set, optional field)
  - No duplicate routes (same from_id + to_id pair)
- **_FILE_MAP entry**: Add `"cartography.yaml": (None, "cartography", False, False, CartographyConfig)` to loader.py (optional, not a list, no item_cls)
- **Add `cartography` field to GenrePack** in models.py: `cartography: CartographyConfig | None = None`
- **low_fantasy cartography.yaml**: 5 regions (heartland, iron_hills, eastern_coast, northern_mountains, drowned_marches) with 6 routes as shown in PRD. Origins seed from existing char_creation scenes (hearthlands, stone_halls, river_towns, old_forest).

### Out:
- **Serialization/deserialization of routes**: Not handled here. Routes stay in-memory.
- **Auto-detection of bidirectional routes**: YAML explicitly lists both directions if needed.
- **Map generation**: 28-5 handles that.
- **GameState integration**: 28-2 handles current_region and discovery tracking.
- **Adjacency algorithms**: Just store and validate the lists.
- **Sub-region topology**: Only top-level regions; interior location strings stay as freeform text.

## AC Context

### Acceptance Criteria

**AC1: Data models load and validate from YAML**
- RegionDef, RouteDef, CartographyConfig Pydantic models exist in `sidequest/genre/models.py`
- Models support ConfigDict(extra="allow") for extensibility
- TravelDistance and DangerLevel enums exist with correct string values
- GenrePack gains optional `cartography: CartographyConfig | None = None` field

**AC2: Loader discovers and loads cartography.yaml**
- _FILE_MAP in loader.py has entry for cartography.yaml as optional (not required)
- GenrePackLoader.load() reads cartography.yaml if present, returns GenrePack with cartography populated
- Genre packs without cartography.yaml load unchanged (backward compatible)

**AC3: Cross-validation catches bad data**
- Validator checks region `adjacent` lists contain only valid region IDs; raises clear error if not
- Validator checks route endpoints (from_id, to_id) reference valid regions; raises clear error if not
- Validator checks region `origin` fields reference valid char_creation scene IDs (if origin is set); raises clear error if not
- Validator detects duplicate routes and raises error
- Validation runs in GenrePackLoader after assembly, following InventoryConfig pattern

**AC4: low_fantasy cartography.yaml ships with 5 regions and 6 routes**
- Heartland, Iron Hills, Eastern Coast, Northern Mountains, Drowned Marches
- Origins: hearthlands, stone_halls, river_towns, old_forest (links to existing char_creation)
- Routes: Old King's Road (heartland→iron_hills, medium/moderate), River Road (heartland→eastern_coast, short/safe), South Track (heartland→drowned_marches, medium/dangerous), Mountain Pass (heartland→northern_mountains, long/dangerous), Miners' Trail (iron_hills→northern_mountains, medium/moderate), Marsh Road (eastern_coast→drowned_marches, medium/dangerous)

### Test Cases

**Model Tests (red first):**
1. RegionDef loads from YAML dict with all fields
2. RegionDef with missing origin field loads (origin optional)
3. RouteDef loads with all required fields
4. CartographyConfig loads with regions dict and routes list
5. TravelDistance enum has correct string values (short, medium, long)
6. DangerLevel enum has correct string values (safe, moderate, dangerous, deadly)

**Loader Tests:**
1. GenrePackLoader.load("low_fantasy") returns GenrePack with populated cartography
2. GenrePackLoader.load() on pack without cartography returns GenrePack with cartography=None
3. Loader raises ValueError if region adjacent contains invalid region ID
4. Loader raises ValueError if route from_id or to_id doesn't exist
5. Loader raises ValueError if region origin references non-existent char_creation scene
6. Loader raises ValueError if routes contain duplicate (from_id, to_id) pairs
7. _FILE_MAP correctly registers cartography.yaml as optional

**Integration Tests:**
1. low_fantasy loads without error
2. low_fantasy cartography has 5 regions, 6 routes
3. All regions in low_fantasy are reachable (no isolated subgraph)
4. All origins in low_fantasy reference valid char_creation scenes

### Edge Cases & Validation

**Edge Case**: Region with no adjacent regions (island)
- Should load without error. World state agent (28-3) will handle unreachable regions.

**Edge Case**: Route with from_id == to_id (self-loop)
- Should fail validation — routes must connect different regions.

**Edge Case**: Empty regions dict
- Should fail validation or at minimum warn — world with no regions is not useful.

**Edge Case**: Origin field references non-existent char_creation
- Should fail validation with clear error message naming the bad origin and listing valid options.

**Edge Case**: Malformed YAML (unparseable)
- Existing loader error handling catches this. Test that error message is clear.

### Non-Functional Requirements

**NFR-1: Backward Compatible** — Genre packs without cartography.yaml work unchanged.

**NFR-2: Error Messages** — All validation errors include context: which file, which region/route, what went wrong, what's valid.

**NFR-3: No Runtime Generation** — All data is static. No lazy loading, no discovery expansion here (28-2 handles that).

## Implementation Notes

### Reusable Patterns

From existing codebase:
- **Enum with string values**: `use_enum_values=True` in ConfigDict (see StatGenMethod)
- **Optional YAML file in _FILE_MAP**: Visual_style, audio, etc. are all optional (loader.py:34-40)
- **Cross-validation after assembly**: InventoryConfig.validate_references() called post-load (loader.py:150-156)
- **Clear validation errors**: InventoryConfig raises with full context (models.py:343-347)
- **Dict-keyed model values**: Inventory starting_equipment uses dict[str, list[str]] pattern (loader structure)

### File Locations

- **Models**: `sidequest/genre/models.py` (add RegionDef, RouteDef, CartographyConfig, enums; add cartography field to GenrePack)
- **Loader**: `sidequest/genre/loader.py` (add _FILE_MAP entry, import CartographyConfig, wire up cross-validation)
- **Data**: `genre_packs/low_fantasy/cartography.yaml` (new file)
- **Tests**: `tests/test_genre_cartography.py` (new file)

### Related Files (for context, don't modify yet)

- `sidequest/game/state.py` — GameState will gain current_region, discovered_regions, discovered_routes (28-2)
- `sidequest/agents/world_state.py` — Will read cartography context (28-3)
- `sidequest/agents/narrator.py` — Will use topology context (28-4)
- `docs/prd-world-cartography.md` — Full PRD with examples

