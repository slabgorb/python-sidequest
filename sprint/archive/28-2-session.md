---
story_id: "28-2"
jira_key: ""
epic: "28"
workflow: "tdd"
---

# Story 28-2: GameState integration and origin seeding

## Story Details

- **ID:** 28-2
- **Jira Key:** (none)
- **Epic:** 28 (World Cartography)
- **Workflow:** tdd
- **Stack Parent:** 28-1 (feat/28-1-cartography-data-model)
- **Points:** 3
- **Status:** ready

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-20T12:49:00Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T12:49:00Z | - | - |

## Acceptance Criteria

- GameState loads and hydrates the cartography model on init
- Origin location is seeded in GameState as starting position
- World graph is accessible from game state
- Region discovery state is tracked (discovered/undiscovered)

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core state integration — fields, patch handlers, origin seeding, serialization

**Test Files:**
- `tests/game/test_state_cartography.py` - All cartography integration tests

**Tests Written:** 27 tests covering 6 ACs
**Status:** RED (failing - ready for Dev)

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/state.py` - Added current_region, discovered_regions, discovered_routes fields; apply_patch handlers; seed_discovery_from_origins method

**Tests:** 27/27 passing (GREEN)
**Branch:** feat/28-2-gamestate-integration-origin-seeding (pushed)

**Handoff:** To review phase

## Delivery Findings

No upstream findings.

## Design Deviations

### TEA (test design)
- **Origin extraction via hooks:** Spec pseudo-code uses `char.origin` but Character stores origin as `NarrativeHook(type=ORIGIN)`. Tests use hook-based character construction; `seed_discovery_from_origins` must extract origin from `char.hooks`. Reason: Character model has no direct `origin` field.
- **Origin values differ from cartography YAML:** The actual `cartography.yaml` uses `origin: origins` (scene ID) for all regions, but the story context examples use per-region origins (hearthlands, stone_halls, etc.). Tests follow the story context spec with distinct per-region origins. The real cartography data may need updating or the seeding logic needs to handle scene-level vs choice-level matching.
