---
story_id: "28-1"
jira_key: ""
epic: "28"
workflow: "tdd"
---
# Story 28-1: Cartography data model and loader

## Story Details
- **ID:** 28-1
- **Epic:** 28 — World Cartography
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p1
- **Branch:** feat/28-1-cartography-data-model

## Acceptance Criteria
1. Cartography data model defined (regions, routes, connections)
2. YAML loader parses genre pack cartography definitions
3. Cross-validation catches bad data
4. low_fantasy cartography.yaml ships with 5 regions and 6 routes

## Workflow Tracking

**Workflow:** tdd (Test-Driven Development)
**Phase:** red
**Phase Started:** 2026-03-20

## TEA Assessment

**Tests Required:** Yes
**Test Files:**
- `tests/test_genre_cartography.py` — 53 tests covering all 4 ACs

**Tests Written:** 53 tests covering 4 ACs
**Status:** RED (failing - ready for Dev)

### Test Coverage by AC

| AC | Tests | What They Cover |
|----|-------|-----------------|
| AC1: Data models | 25 | TravelDistance (5), DangerLevel (6), RegionDef (5), RouteDef (5), CartographyConfig (4) |
| AC2: Loader | 5 | _FILE_MAP entry, optional flag, low_fantasy loads, backward compat, cartography=None |
| AC3: Cross-validation | 10 | Invalid adjacent, bad route endpoints, duplicate routes, self-loop, invalid origin, empty regions |
| AC4: low_fantasy data | 10 | 5 regions, 6 routes, correct IDs, origins valid, all reachable, route attributes |
| GenrePack field | 2 | Field exists, defaults to None |
| Edge cases | 1 | Region with no adjacents (island) |

**Self-check:** 0 vacuous tests found. All assertions check meaningful values.

**Handoff:** To Dev for implementation

## Design Deviations

### TEA (test design)
- **Origin field references char_creation scene IDs, not choice labels**
  - Spec source: context-story-28-1.md, AC3/AC4
  - Spec text: "region origin references valid char_creation scene ID"
  - Implementation: Tests validate origin against scene IDs (e.g., "origins"), not choice labels (e.g., "The Hearthlands"). The actual char_creation data uses scene IDs like "origins", "crucible" etc.
  - Rationale: Scene IDs are the programmatic identifiers; choice labels are display text. Cross-referencing by scene ID is more robust.
  - Severity: minor
  - Forward impact: 28-2 origin seeding will need to map from region→scene→choices for starting knowledge

## Delivery Findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Question** (non-blocking): Origin field semantics — the context doc says origins like "hearthlands, stone_halls" but the actual char_creation.yaml has scene IDs like "origins", "crucible". The origin choices (Hearthlands, Stone Halls, etc.) are *choices within* the "origins" scene, not separate scene IDs. Tests validate against scene IDs. Dev and 28-2 should clarify which level of granularity origin links to.
  Affects `genre_packs/low_fantasy/cartography.yaml` (origin field values).
  *Found by TEA during test design.*

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/genre/models.py` — TravelDistance, DangerLevel enums; RegionDef, RouteDef, CartographyConfig models; validate_references(); cartography field on GenrePack
- `sidequest/genre/loader.py` — _FILE_MAP entry, CartographyConfig import, cross-validation call
- `genre_packs/low_fantasy/cartography.yaml` — 5 regions, 6 routes, The Shattered Realm
- `tests/test_genre_cartography.py` — Fixed test fixture fields (version, world_name, regex case)

**Tests:** 53/53 passing (GREEN)
**Branch:** feat/28-1-cartography-data-model (pushed)

**Handoff:** To Reviewer for code review

### Dev (implementation)
- No deviations from spec.

### Dev (implementation)
- No upstream findings during implementation.
