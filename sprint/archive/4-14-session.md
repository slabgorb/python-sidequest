---
story_id: "4-14"
jira_key: ""
epic: "4"
workflow: "tdd"
---
# Story 4-14: Headless Test Harness — Textual Pilot Tests for CI

## Story Details
- **ID:** 4-14
- **Title:** Headless Test Harness — Textual Pilot Integration
- **Jira Key:** None (no Jira for this project)
- **Epic:** 4 (Terminal UI)
- **Points:** 3
- **Priority:** p2
- **Workflow:** tdd
- **Repositories:** sidequest
- **Slug:** headless-test-harness
- **Stack Parent:** none (independent story)

## Story Description

This story creates a reusable headless test harness for the Textual app using Textual's Pilot. It should provide test fixtures, helpers, and utilities that make it easy to write integration tests for the full app:

- Simulating user input (text entry, key presses, clicks)
- Verifying panel content (narrative output, party status, quest log)
- Testing screen transitions and state changes
- End-to-end gameplay integration tests in CI

This is the capstone testing infrastructure for the Terminal UI epic, ensuring the full app works correctly across all UI panels and user interactions.

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-15T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15 | - | - |

## Delivery Findings

No upstream findings at setup.

### TEA (test design)
- No upstream findings during test design.

## Design Deviations

### TEA (test design)
- No deviations from spec.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story 4-14 creates reusable test infrastructure — the harness itself needs comprehensive tests to validate its API.

**Test Files:**
- `tests/test_headless_harness.py` - 54 tests covering all 7 ACs for SidequestTestHarness
- `tests/conftest.py` - Shared pytest fixtures (game_state, combat_game_state, mock_orchestrator, saves_dir)

**Tests Written:** 54 tests covering 7 ACs
- AC1: SidequestTestHarness class — import, async context manager, parameters (7 tests)
- AC2: Fixture factories — make_game_state, make_combat_state, make_mock_orchestrator (12 tests)
- AC3: User input simulation — submit_command, press_key, type_text (5 tests)
- AC4: Panel content verification — narrative text, party names, quest log, visibility assertions (10 tests)
- AC5: Screen transitions — character sheet, session picker, close_screen (5 tests)
- AC6: Responsive layout — wide/medium/narrow sizes, combat panels, resize updates (7 tests)
- AC7: End-to-end integration — explore, combat, save/load, error resilience (8 tests)

**Status:** RED (all 54 failing — ModuleNotFoundError: No module named 'sidequest.testing')

**Implementation Notes for Dev:**
The `sidequest/testing/` package needs:
- `__init__.py` exporting: SidequestTestHarness, make_game_state, make_combat_state, make_mock_orchestrator
- `harness.py` — SidequestTestHarness async context manager wrapping app.run_test()
- Key methods: submit_command, press_key, press_keys, type_text, get_input_value, get_narrative_text, get_narrative_lines, get_party_names, get_quest_entries, get_visible_panel_ids, assert_panel_visible, assert_panel_hidden, assert_narrative_contains, open_character_sheet, open_session_picker, close_screen, resize, save_game, current_screen_name property

**Handoff:** To Inigo Montoya (Dev) for implementation
