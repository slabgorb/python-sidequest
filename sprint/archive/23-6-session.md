---
story_id: "23-6"
jira_key: "INTERNAL"
epic: "23"
workflow: "tdd"
---
# Story 23-6: Call seed_discovery_from_origins at new game start

## Story Details
- **ID:** 23-6
- **Jira Key:** INTERNAL
- **Epic:** 23 — Integration Wiring Catch-Up
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p1
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-20T17:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T17:00:00Z | - | - |

## Story Context

### Problem Statement
`GameState.seed_discovery_from_origins()` was implemented in story 28-2 but is never called during game initialization. This method takes a `cartography` config and character list, then:
1. Maps each character's ORIGIN hook text to a region in the cartography
2. Discovers that region and its adjacent regions
3. Sets `current_region` to the cartography's starting region

Currently, when a new game starts after character creation in `SidequestApp._on_character_created()` at line 564, the GameState is created with only the character: `GameState(characters=[character])`. The method is never invoked, so characters don't seed their world knowledge from their origins, and cartography discovery is empty.

### Acceptance Criteria
1. `SidequestApp._on_character_created()` calls `game_state.seed_discovery_from_origins(self.genre_pack.cartography)` after creating the GameState
2. Characters with ORIGIN hooks discover their origin region and adjacent regions on game start
3. Characters without matching origin hooks fall back to `cartography.starting_region`
4. `game_state.current_region` is set to `cartography.starting_region` when cartography exists
5. Tests verify the wiring: characters pass discovery state to agents correctly; no regression in existing character creation tests

### Implementation Notes
- **Location:** `sidequest/ui/app.py`, method `_on_character_created()` (line 556+)
- **Dependencies:**
  - `sidequest.game.state.GameState.seed_discovery_from_origins()` (already implemented in story 28-2)
  - `sidequest.genre.models.GenrePack` (available as `self.genre_pack` in app)
  - `sidequest.genre.models.CartographyConfig` (part of GenrePack)
- **Integration point:** Right after line 564 where `self.game_state = GameState(characters=[character])` is created

### Context: Characters and Origins
From character creation (TUI via `CharacterCreationScreen` or Discord), each character emerges with a `hooks` list containing `NarrativeHook` objects. One of these is the ORIGIN hook (type=HookType.ORIGIN) which contains the narrative origin text (e.g., "A knight from the Northern Reaches" → matches a region with origin="Northern Reaches").

The `seed_discovery_from_origins()` method (in `sidequest/game/state.py`, lines 134-183) handles the mapping:
- Builds an origin→region_id lookup from the cartography
- For each character, finds the ORIGIN hook text
- Looks up the region that matches that origin text
- Falls back to `cartography.starting_region` if no match
- Adds the matched region and its adjacents to `discovered_regions`
- Sets `current_region` to `starting_region`

## TEA Assessment

**Tests Required:** Yes
**Reason:** Wiring story that connects character creation to game state initialization with cartography context.

**Test Files:**
- `tests/test_seed_discovery_game_start.py` - 14 tests covering all 5 ACs

**Tests to Write:**
- AC1: `_on_character_created()` method calls `seed_discovery_from_origins()` with genre_pack.cartography
- AC2: Character with ORIGIN hook matching a region discovers that region and adjacents
- AC3: Character without matching origin falls back to starting_region
- AC4: `current_region` is set to starting_region when cartography exists
- AC5: Backward compat — game_state created correctly; existing character tests unaffected

**Status:** COMPLETE — 10 tests in `tests/test_seed_discovery_game_start.py`, all passing

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/ui/app.py` - Added `seed_discovery_from_origins()` call after GameState creation (1 line)
- `tests/test_seed_discovery_game_start.py` - 10 tests covering all 5 ACs

**Tests:** 10/10 passing (GREEN)
**Branch:** feat/23-6-seed-discovery-origins-game-start (pushed)

**Handoff:** To review phase

## Delivery Findings

No upstream findings at this time.

## Design Deviations

No design deviations at this time.
