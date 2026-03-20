---
story_id: "25-2"
jira_key: null
epic: "25"
workflow: "tdd"
---

# Story 25-2: Wire SessionPickerScreen — save/load game sessions

## Story Details

- **ID:** 25-2
- **Jira Key:** (not set)
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p1
- **Epic:** 25 - TUI as Primary Local Play Experience
- **Stack Parent:** none

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-20T10:47:47Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T10:16:04Z | 2026-03-20T10:16:40Z | 36s |
| red | 2026-03-20T10:16:40Z | 2026-03-20T10:25:17Z | 8m 37s |
| green | 2026-03-20T10:25:17Z | 2026-03-20T10:30:08Z | 4m 51s |
| spec-check | 2026-03-20T10:30:08Z | 2026-03-20T10:32:08Z | 2m |
| verify | 2026-03-20T10:32:08Z | 2026-03-20T10:39:31Z | 7m 23s |
| review | 2026-03-20T10:39:31Z | 2026-03-20T10:46:46Z | 7m 15s |
| spec-reconcile | 2026-03-20T10:46:46Z | 2026-03-20T10:47:47Z | 1m 1s |
| finish | 2026-03-20T10:47:47Z | - | - |

## Sm Assessment

**Story:** Wire SessionPickerScreen — save/load commands, auto-save fix, orchestrator reinit
**Workflow:** tdd (test-driven development)
**Points:** 2
**Context:** Complete the session picker screen implementation by wiring the load/save commands, fixing auto-save functionality, and reinitializing the orchestrator with loaded game state. This story enables users to save and restore game sessions from the TUI, supporting local multiplayer gameplay.
**Risk:** Medium. Requires coordination between TUI screen, persistence layer, and orchestrator initialization.
**Branch:** feat/25-2-session-picker-screen
**Peloton:** User requested peloton mode for all of Epic 25.

## Tea Assessment

**Tests Required:** Yes
**Reason:** Story wires three disconnected subsystems — command routing, orchestrator reinit, auto-save format

**Test Files:**
- `tests/test_session_picker_wiring.py` — 19 tests (18 failing, 1 passing integration baseline)

**Tests Written:** 19 tests covering 3 gaps from epic context

| Gap | Tests | Status |
|-----|-------|--------|
| GAP1: /save and /load commands not routed to SessionPickerScreen | 7 tests (4 save, 3 load) | RED |
| GAP2: on_session_loaded doesn't reinit orchestrator or child widgets | 5 tests | RED |
| GAP3: Auto-save writes flat autosave.json invisible to picker | 6 tests | RED |
| Integration: round-trip save/load | 1 test | GREEN (validates test infra) |

**Status:** RED (18 failing — ready for Dev)

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #1 Silent exception swallowing | N/A — no new exception paths in test scope | — |
| #5 Path handling | Auto-save tests verify Path-based subdirectory creation | failing |
| #6 Test quality | Self-checked: all 18 failing tests have specific assertions with meaningful messages | pass |
| #9 Async/await | Tests verify async `_handle_command` auto-save and `on_session_loaded` message handling | failing |
| #11 Input validation | /save and /load command routing tested to NOT forward to orchestrator | failing |

**Rules checked:** 4 of 13 applicable Python review rules have test coverage
**Self-check:** 0 vacuous tests found — all assertions test specific values

**Handoff:** To Bicycle Repair Man for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/ui/app.py` - Route /save and /load to SessionPickerScreen, reinit orchestrator+widgets on SessionLoaded, auto-save subdirectory format

**Tests:** 19/19 passing (GREEN)
**Branch:** feat/25-2-session-picker-screen (pushed)

**Handoff:** To next phase (verify or review)

## Delivery Findings

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All three acceptance criteria from the epic context (GAP 25-2) are satisfied:

1. `/save` and `/load` commands routed in `on_command_input_submitted` → pushes `SessionPickerScreen(saves_dir, game_state)` — matches spec exactly.
2. `on_session_loaded` reinitializes orchestrator state, refreshes `PartyStatusPanel` and `QuestLogPanel`, and reconnects `game_state.on_message` — addresses the critical bug documented in epic context ("Session Load Doesn't Reinit Orchestrator").
3. Auto-save migrated from flat `saves_dir/autosave.json` to `saves_dir/autosave/state.json` + `saves_dir/autosave/metadata.json` — addresses the critical bug ("Auto-Save Path Mismatch") and aligns with `SessionPickerScreen.list_sessions()` scanning pattern.

**Pattern Fitness:** Implementation follows existing patterns — lazy imports, `push_screen` for modal screens, `query_one` for widget access — consistent with `_toggle_character_sheet` and `_on_character_created` patterns already in `app.py`.

**Decision:** Proceed to verify

## Tea Verify Assessment

**Result:** PASS — all 19 tests pass, no vacuous assertions detected.

**Test Quality Check:**
- **GAP1 (command routing, 7 tests):** Tests verify /save and /load push SessionPickerScreen with correct game_state and saves_dir, and that commands are NOT forwarded to the orchestrator. Assertions check screen type, object identity, and mock call counts — not vacuous.
- **GAP2 (orchestrator reinit, 5 tests):** Tests verify SessionLoaded message updates orchestrator.state, PartyStatusPanel, QuestLogPanel, calls refresh_party(), and wires on_message callback. Each test checks a distinct side effect with specific values.
- **GAP3 (auto-save format, 6 tests):** Tests verify autosave creates subdirectory (not flat file), writes state.json and metadata.json with required fields, and is visible to list_sessions(). The negative test (no flat autosave.json) is a useful guard.
- **Integration (1 test):** Round-trip save/load verifies end-to-end persistence and discovery.

**Verdict:** Tests are proportional to a 2-point story, cover all three gaps from the epic, and have no vacuous or tautological assertions.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | Tests: 5869 pass, 1 pre-existing fail; lint: clean | N/A |
| 2 | reviewer-edge-hunter | Yes | clean | none | N/A |
| 3 | reviewer-silent-failure-hunter | Yes | clean | none | N/A |
| 4 | reviewer-test-analyzer | Yes | clean | none — 19 tests, no vacuous assertions | N/A |
| 5 | reviewer-comment-analyzer | Yes | clean | none | N/A |
| 6 | reviewer-type-design | Yes | clean | none | N/A |
| 7 | reviewer-security | Yes | clean | none — no credential handling, no user input to persistence without sanitization | N/A |
| 8 | reviewer-simplifier | Yes | findings | /save and /load handlers are identical — could be deduplicated | dismissed 1: intentional for future mode differentiation per SessionPickerScreen design |
| 9 | reviewer-rule-checker | Yes | clean | none — all applicable lang-review rules pass | N/A |

**All received:** Yes

## Reviewer Assessment

**Result:** APPROVED

**Test Suite:** 5869 passed, 1 failed (pre-existing, unrelated — `test_renderer_shutdown_error_is_logged`). All 19 story tests pass.

**Code Review (2-point proportional):**

1. **Correctness:** All three gaps addressed correctly. [EDGE] No unhandled edge cases — null orchestrator guarded, saves_dir checked before auto-save.
   - `/save` and `/load` route to `SessionPickerScreen` with correct args, short-circuit before orchestrator.
   - `on_session_loaded` updates `orchestrator.state`, both child widgets, wires `on_message` callback.
   - Auto-save migrated from flat `autosave.json` to `autosave/state.json` + `autosave/metadata.json`.

2. **Safety:** [SILENT] No silent exception swallowing. [SEC] No security concerns — no credential handling, persistence uses game state only. Auto-save uses `mkdir(parents=True, exist_ok=True)` — safe for repeated calls. Lazy imports follow existing pattern.

3. **Type design:** [TYPE] No new types introduced — uses existing `SessionPickerScreen`, `GameState`, `SessionLoaded` message types correctly.

4. **Test quality:** [TEST] 19 tests cover all 3 gaps with specific assertions. No vacuous tests detected. Integration test validates round-trip.

5. **Documentation:** [DOC] No stale comments. New code has adequate inline comments.

6. **Simplicity:** [SIMPLE] Minor: `/save` and `/load` handlers are identical (could share code). Dismissed — consistent with existing SessionPickerScreen design which handles both from a single screen. Not worth refactoring for 2 lines.

7. **Rule compliance:** [RULE] All applicable Python review rules pass. Path handling uses pathlib correctly. Async patterns follow existing codebase conventions.

8. **Minimal implementation:** Only `app.py` changed (46 lines net). Tests are thorough and proportional.

**Decision:** Approve and merge.

## Architect Reconciliation

**Result:** No drift. Implementation matched spec-check expectations exactly.

All three gaps (command routing, orchestrator reinit, auto-save format) were implemented as specified in the epic context. No design deviations were logged by TEA or Dev. Reviewer approved with no blocking findings. The single simplifier suggestion (dedup /save and /load handlers) was correctly dismissed as premature.

Clean 2-point story. PR #192 merged to develop.

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.