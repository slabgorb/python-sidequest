---
story_id: "7-9"
jira_key: "MSSCI-7-9"
epic: "MSSCI-7"
workflow: "tdd"
---
# Story 7-9: Lore injection — pass genre lore and factions into agent context

**Phase:** spec-check
**Phase Owner:** dev

## TEA Assessment

**Tests Required:** Yes
**Reason:** All 4 ACs require new functionality (lore injection into agent prompts)

**Test Files:**
- `tests/test_lore_injection.py` — 50 tests covering all 4 ACs

**Tests Written:** 50 tests covering 4 ACs
- AC1 (narrator lore): 5 tests — world name, history, cosmology, [LORE] header, ordering
- AC2 (NPC factions): 6 tests — faction names, descriptions, dispositions, [FACTIONS] header, empty case, world name
- AC3 (geography all agents): 10 tests — parametrized across 4 agents + combat/world_state specifics
- AC4 (configurable): 6 tests — disable per agent, disable all, default enabled, None config, partial config
- Formatting unit tests: 13 tests — format_lore_context and format_factions_context
- Edge cases: 6 tests — no pack, minimal lore, no duplication, special chars, many factions, base preserved

**Status:** GREEN (50/50 passing)

**Implementation Notes for Dev:**
- Create `sidequest/genre/lore.py` with `format_lore_context(lore)` and `format_factions_context(factions)`
- Extend `Orchestrator.__init__` to accept `lore_config: dict[str, bool] | None` parameter
- Inject lore into agent prompts using [LORE], [FACTIONS], [GEOGRAPHY] sections
- NPC agent gets special [FACTIONS] section; all agents get [LORE] with geography

## Design Deviations

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/genre/lore.py` - New module with `format_lore_context()` and `format_factions_context()` formatting functions
- `sidequest/orchestrator.py` - Added `lore_config` parameter, lore/factions/geography injection into agent prompts

**Tests:** 50/50 passing (GREEN)
**Branch:** feat/7-9-lore-injection (pushed)

**Handoff:** To next phase (verify or review)

## Delivery Findings

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.