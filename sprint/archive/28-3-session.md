---
story_id: "28-3"
jira_key: ""
epic: "epic-28"
workflow: "tdd"
---
# Story 28-3: World state agent graph awareness

## Story Details
- **ID:** 28-3
- **Title:** World state agent graph awareness
- **Workflow:** tdd
- **Stack Parent:** 28-2 (feat/28-2-gamestate-integration-origin-seeding)
- **Repo:** sidequest

## Workflow Tracking
**Workflow:** tdd (phased)
**Phase:** setup
**Phase Started:** 2026-03-20T13:30:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T13:30:00Z | - | - |

## Story Context

### Business Context

The world state agent currently updates `location` as a bare string. Travel has no structure — the narrator says "you arrive somewhere" and the agent records the destination with no validation, no discovery tracking, no sense of routes or distance.

This story wires the world state agent into the cartography graph. The agent becomes topology-aware: it reads route definitions, validates travel requests against the world graph, and patches game state to track the party's current region and discovered places. Distance and danger levels flow to the narrator as dramatic weight signals.

### What Ships

- Agent reads `CartographyConfig` from loaded genre pack
- `format_cartography_context()` function provides party position, adjacent regions, available routes with distance/danger labels
- Agent handles travel intent: validates route existence, patches `current_region` and `discovered_regions`/`discovered_routes` via `WorldStatePatch`
- No pathfinding — agent reads the route list and makes decisions like a tabletop DM reading a hand-drawn map

### Technical Guardrails

1. **Reading Cartography Data**: Agent receives cartography via context system. Genre pack loading (story 28-1) adds `cartography: CartographyConfig` to the loaded `GenrePack`. This flows into the prompt context as structured data.

2. **Composing Cartography Context**: Write `format_cartography_context(state: GameState, pack: GenrePack) -> str` in `sidequest/agents/world_state.py`. Provides party's current region, adjacent regions and their origin links, all routes from current region with name/distance/danger/description, known regions and routes.

3. **Extending WorldStatePatch**: The existing `WorldStatePatch` model in `sidequest/agents/world_state.py` already allows extra fields via `extra="allow"`. The agent can include `current_region`, `discover_regions`, `discover_routes` fields.

4. **Travel Intent Recognition**: Agent recognizes travel language ("Let's head west", "We travel to the Iron Hills", "Can we reach the coast?", "Travel along the River Road") and validates against route graph before patching state.

5. **No Pathfinding**: The world graph is ~5 regions in low_fantasy. Agent reads the adjacency list and route definitions without algorithms.

## Acceptance Criteria

- [ ] `format_cartography_context(state, pack) -> str` implemented and tested
- [ ] WorldStatePatch accepts `current_region`, `discover_regions`, `discover_routes` (via `extra="allow"` — already there)
- [ ] Agent system prompt updated with `[CARTOGRAPHY]` section documenting graph structure
- [ ] Agent recognizes travel intent and validates routes
- [ ] Travel patch includes region update + discovery
- [ ] Distance/danger fields present in context (for narrator use in 28-4)
- [ ] All 5 low_fantasy routes + regions loaded and available
- [ ] Tests pass; no regressions in existing world state tests

## Test Scenarios

**Test 1: Format cartography context**
- Load low_fantasy genre pack with cartography
- Create GameState with `current_region=heartland`, `discovered_regions=[heartland]`
- Call `format_cartography_context(state, pack)`
- Assert output contains current region, adjacent regions, all routes, discovered regions marked, missing regions marked unknown

**Test 2: Valid travel patch**
- Agent receives: party at heartland, wants to travel to iron_hills
- Validate: route exists (The Old King's Road)
- Assert patch contains `current_region`, `discover_regions`, `discover_routes`, distance/danger in context

**Test 3: Invalid travel (no route)**
- Agent receives: party at heartland, wants to travel to drowned_marches (requires path through eastern_coast)
- Validate: no direct route
- Assert patch contains no region or discovery changes, note explaining no direct route

**Test 4: Backward compatibility**
- Genre pack without cartography (old-style)
- Agent receives empty cartography context
- `format_cartography_context()` returns empty string
- Agent ignores travel requests or handles gracefully

**Test 5: Already-discovered route**
- Agent repeats travel on a known route
- `discover_routes` patch deduplicates
- No duplicate entries in state

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story introduces new function (format_cartography_context), system prompt changes, and travel validation logic

**Test Files:**
- `tests/test_world_state_cartography.py` - 48 tests covering all 8 ACs

**Tests Written:** 48 tests covering 8 ACs
**Status:** RED (27 failing, 21 passing — ready for Dev)

**Failing tests by category:**
- `TestFormatCartographyContext` (16 tests) — function doesn't exist yet (ImportError)
- `TestSystemPromptCartography` (6 tests) — [CARTOGRAPHY] section missing from prompt
- `TestCartographyContextBackwardCompat` (2 tests) — function doesn't exist yet
- `TestCartographyContextEdgeCases` (4 tests) — function doesn't exist yet

**Passing tests (already green from 28-2):**
- `TestWorldStatePatchCartographyFields` (5 tests) — extra="allow" works
- `TestTravelPatchIntegration` (7 tests) — apply_patch handles travel fields
- `TestLowFantasyCartographyCompleteness` (8 tests) — data model validates
- `TestSystemPromptCartography::test_prompt_mentions_discover` (1 test) — "discover" not in prompt yet (FAILS)

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/world_state.py` - Added `format_cartography_context()`, cartography fields to `WorldStatePatch`, `[CARTOGRAPHY]` section to system prompt

**Tests:** 48/48 passing (GREEN), 151/151 world state tests passing, 6254/6255 full suite (1 pre-existing failure unrelated)
**Branch:** feat/28-3-world-state-agent-graph-awareness (pushed)

**Handoff:** To review phase

## Delivery Findings

No upstream findings

## Design Deviations

### Dev (implementation)
- **Bidirectional route display:** Routes defined as `from→to` are shown when the party is at either endpoint. TEA's tests expected this and it matches the session spec ("Routes are bidirectional").
- **Enum `.value` access:** `TravelDistance` and `DangerLevel` are `str` enums that Pydantic deserializes to plain strings. Used `hasattr` guard for `.value` access to handle both forms.
