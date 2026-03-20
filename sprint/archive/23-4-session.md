---
story_id: "23-4"
jira_key: ""
epic: "23"
workflow: "tdd"
---
# Story 23-4: Wire cartography context to world state agent in orchestrator

## Story Details
- **ID:** 23-4
- **Jira Key:** (none)
- **Epic:** 23 (Integration Wiring Catch-Up)
- **Workflow:** tdd
- **Points:** 3
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-20T19:12:35Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T19:12:35Z | - | - |

## Story Context

**What:** Wire the `format_cartography_context()` function from `sidequest/agents/world_state.py` into the orchestrator's `_build_agent_context()` method. This function exists and is tested, but is never called from production code. The world state agent needs cartography context (current region, available routes, discovery progress) to make informed decisions about world state updates.

**Current state:** `orchestrator._build_agent_context()` (line 799-804) calls `format_world_state_context()` for the world_state agent, but does not include cartography context. The `format_cartography_context()` function exists in `world_state.py` (lines 69-131) and is ready to use.

**Technical approach:**
1. Import `format_cartography_context` from `sidequest.agents.world_state` (it's already defined, just not imported)
2. In `orchestrator._build_agent_context()`, when `agent_name == "world_state"`, append the cartography context to the state block after `format_world_state_context()`
3. Test that the cartography context appears in the world state agent's context when a genre pack has cartography config

**Acceptance criteria:**
- [x] Import `format_cartography_context` in orchestrator module
- [x] Call `format_cartography_context(self.state, self.genre_pack)` in the world_state branch of `_build_agent_context()`
- [x] Append cartography context to state_block when non-empty
- [x] Tests verify cartography context is included in agent context
- [x] Tests verify cartography context is empty when genre pack has no cartography
- [x] Tests verify correct region, adjacent regions, routes, and discovery state are formatted

**Refs:** Story 23-1 (trope/achievement wiring), 23-2 (world state patch race), 23-3 (renderer prompt weighting), 23-5 (topology context to narrator), 23-6 (seed_discovery), 23-7 (merchant context)

## Delivery Findings

No upstream findings at setup.

## Design Deviations

### TEA (test design)
- **Wiring already exists:** Story spec said `format_cartography_context` is "never called from production code", but the import and wiring already exist in `orchestrator.py` (lines 53, 802-804). Tests confirm the wiring works. The remaining bug is a null-safety issue when `genre_pack=None`.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Wiring story — must verify integration and edge cases

**Test Files:**
- `tests/test_orchestrator_cartography_wiring.py` - 19 tests across 5 test classes

**Tests Written:** 19 tests covering 6 ACs
**Status:** RED (1 failing — `genre_pack=None` crashes `format_cartography_context`)

**Failing test:** `test_world_state_context_works_without_pack` — when orchestrator has no genre_pack, `format_cartography_context(self.state, self.genre_pack)` throws `AttributeError: 'NoneType' object has no attribute 'cartography'`. Needs a `self.genre_pack is not None` guard.

**18 passing tests confirm:**
- Import exists and is the correct function
- Cartography context included in world_state agent context (markers, heading, world name, region, routes, discovery)
- No cartography when pack has `cartography=None`
- Cartography does not leak to narrator/combat agents

**Handoff:** To Dev for null-guard fix

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/orchestrator.py` - Added `if self.genre_pack` guard before calling `format_cartography_context`

**Tests:** 19/19 passing (GREEN), 6401 total suite passing
**Branch:** feat/23-4-wire-cartography-world-state-agent (pushed)

**Handoff:** To review phase
