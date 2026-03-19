---
story_id: "19-6"
jira_key: "none"
epic: "19"
workflow: "tdd"
---

# Story 19-6: Wire NPC archetype instantiation at session start

## Story Details

- **ID:** 19-6
- **Epic:** 19 (Integration Wiring Catch-Up)
- **Jira Key:** none
- **Title:** Wire NPC archetype instantiation at session start
- **Points:** 3
- **Workflow:** tdd
- **Stack Parent:** none

## Problem Statement

The genre pack NPC archetype system is fully built and tested but never instantiated during session initialization. NPCs are loaded from genre pack YAML (name templates, personality archetypes, location seeding) but exist only as schema data. When a game session starts, the world has no NPCs to interact with.

**Current behavior:** `GameState` initializes empty; no NPC instantiation happens.

**Target behavior:** When a new session begins (via `main.py:142` session creation or `main.py:325` game loop start), call `instantiate_npcs_from_genre_pack()` to seed the world with 3–5 genre-appropriate NPCs using the current genre pack's archetype definitions.

## Acceptance Criteria

1. **NPC instantiation at session start:** When `main.py` creates a new `GameState`, call the NPC instantiation method with the loaded `GenrePack` to populate initial NPCs into `state.npcs`.

2. **Archetype-driven seeding:** Each NPC is instantiated via `NpcArchetype.instantiate()` with:
   - Name selected from archetype's name pool
   - Personality from archetype template
   - Location assigned from archetype location list
   - Mechanical attributes (HP, morale, faction) set per archetype defaults

3. **No duplicate NPCs across restarts:** If a save file has an existing NPC roster, load from save and do not re-instantiate.

4. **Logging:** Debug-level log entries for NPC instantiation (count, names, locations).

5. **Test coverage:** Unit tests for:
   - NPC instantiation with valid archetypes
   - Empty game state → populated with correct count and archetype binding
   - Save/load round-trip preserves NPC roster

## Technical Context

**Source (already built):** `sidequest/game/npc.py:77–84` contains `instantiate_npcs_from_genre_pack(state, genre_pack)` method.

**Integration points:**
- `main.py:142` — Session creation in `new_game()` method
- `main.py:325` — Game loop startup in `run_game()`
- `GameState` model in `sidequest/game/state.py`
- `GenrePack` loader and models in `sidequest/genre/`

**Related stories:**
- 19-11 (NPC context routing) — depends on NPCs being instantiated

## Definition of Done

- [ ] NPC instantiation wired into `main.py` session creation
- [ ] Tests pass (existing + new unit tests for instantiation)
- [ ] No regressions in existing session save/load tests
- [ ] Linting and type checking pass
- [ ] Branch pushed, PR created, code review approved
- [ ] Story status updated to `done` in sprint YAML

## Workflow Tracking

**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-19T13:34:02Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T14:30:00Z | 2026-03-19T13:23:40Z | -3980s |
| red | 2026-03-19T13:23:40Z | 2026-03-19T13:27:02Z | 3m 22s |
| green | 2026-03-19T13:27:02Z | 2026-03-19T13:34:02Z | 7m |
| spec-check | 2026-03-19T13:34:02Z | - | - |

## Delivery Findings

No upstream findings at setup time.

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

## Sm Assessment

Wire existing NPC archetype instantiation into session start. Function exists, just needs calling in main.py. TDD workflow.

## Design Deviations

No deviations recorded at setup time.

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Wiring story requires integration tests to verify `instantiate_npcs_from_genre_pack()` is called at both session-start paths.

**Test Files:**
- `tests/test_npc_instantiation_wiring.py` — 21 tests covering all 5 ACs + logging

**Tests Written:** 21 tests covering 5 ACs + 1 logging requirement
**Status:** RED (5 failing, 16 passing preconditions)

### Failing Tests (wiring not yet implemented)

| Test | AC | What it checks |
|------|----|---------------|
| `test_main_cli_calls_instantiation` | AC-1 | `main.py` references `instantiate_npcs_from_genre_pack` |
| `test_main_cli_imports_npc_instantiation` | AC-1 | `main.py` imports the function |
| `test_discord_path_has_instantiation_wiring` | AC-2 | `run_discord()` calls instantiation |
| `test_discord_resume_skips_instantiation` | AC-3 | Instantiation only in fresh session branch |
| `test_instantiation_logs_count_and_names` | Logging | Log message emitted during instantiation |

### Passing Tests (preconditions + correctness)

16 tests verify existing infrastructure: archetype loading, NPC field correctness (id, role, personality, stats, disposition, description), save/load round-trip, archetype storage on registry.

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #6 test-quality | Self-check: all 21 tests have meaningful assertions | passing |
| #3 type-annotations | Test file uses type annotations on fixtures/params | passing |
| #4 logging | `test_instantiation_logs_count_and_names` | failing (RED) |

**Rules checked:** 3 of 13 applicable (others are implementation rules, not test-relevant)
**Self-check:** 0 vacuous tests found

**Handoff:** To Bicycle Repair Man (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/npc.py` - Added logging import and debug log in `instantiate_npcs_from_genre_pack()`
- `sidequest/main.py` - Imported `instantiate_npcs_from_genre_pack`, wired into CLI path (`_async_main`) and Discord path (`run_discord`, fresh sessions only)

**Tests:** 22/22 passing (GREEN)
**Branch:** feat/19-6-wire-npc-archetype-instantiation (pushed)

**Handoff:** To next phase (verify or review)