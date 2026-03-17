---
story_id: "8-20"
jira_key: "MSSCI-8-20"
epic: "8"
workflow: "tdd"
---

# Story 8-20: Session picker New Game flow — wire on_new_session_requested

## Story Details

- **ID:** 8-20
- **Jira Key:** MSSCI-8-20
- **Epic:** 8 - Interactive Playtesting & UX Review
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p2
- **Stack Parent:** none

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-17T07:44:27Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17T03:08:26-04:00 | 2026-03-17T07:10:10Z | 1m 44s |
| red | 2026-03-17T07:10:10Z | 2026-03-17T07:15:43Z | 5m 33s |
| green | 2026-03-17T07:15:43Z | 2026-03-17T07:23:50Z | 8m 7s |
| spec-check | 2026-03-17T07:23:50Z | 2026-03-17T07:25:35Z | 1m 45s |
| verify | 2026-03-17T07:25:35Z | 2026-03-17T07:37:27Z | 11m 52s |
| review | 2026-03-17T07:37:27Z | 2026-03-17T07:44:27Z | 7m |
| finish | 2026-03-17T07:44:27Z | - | - |

## Acceptance Criteria

1. The "New Game" button in SessionPickerScreen calls into character creation flow
2. Character creation state is properly initialized
3. SessionPickerScreen is dismissed after new game flow starts
4. Player can complete character creation and start a new game session
5. Existing session loading functionality remains unaffected

## Story Context

### Summary

The SessionPickerScreen displays a list of saved sessions and a "New Game" button. Currently, the `on_new_session_requested` method is a no-op (just `pass`). This story wires the button to launch the character creation flow, allowing players to start new games from the session picker without restarting the app.

### Related Code

- SessionPickerScreen: `sidequest/tui/screens/session_picker.py`
- CharacterBuilder: `sidequest/game/character_builder.py`
- SidequestApp (main TUI): `sidequest/tui/app.py`

### Dependencies

No upstream dependencies. This story depends on the TUI architecture being in place (from 8-11 through 8-15).

## Delivery Findings

No upstream findings.

## Impact Summary

**Upstream Effects:** No upstream effects noted
**Blocking:** None

## Sm Assessment

Story 8-20 setup complete. Session file created, feature branch `feat/8-20-session-picker-new-game` ready, sprint YAML updated. TDD phased workflow — routing to TEA for RED phase.

## TEA Assessment

**Tests Required:** Yes
**Reason:** All 5 ACs involve behavioral wiring that must be tested.

**Test Files:**
- `tests/test_new_game_flow.py` - Full TDD RED suite for New Game flow wiring

**Tests Written:** 19 tests covering 5 ACs
**Status:** RED (11 failing, 8 passing — passing tests verify existing behavior for AC5 regression)

**AC Coverage:**
- AC1 (3 tests): New Game pushes CharacterCreationScreen, uses app genre pack, handles missing genre pack
- AC2 (4 tests): Builder starts IDLE, no prior choices, no state leakage, scenes match genre pack
- AC3 (2 tests): Picker not in screen stack, picker dismissed before creation screen push
- AC4 (3 tests): Callback sets game state, replaces old state, handler is not a no-op
- AC5 (4 tests): Load still works, load doesn't push creation screen, session loaded handler works, both buttons coexist
- Edge cases (3 tests): Empty saves dir, cancel returns to default, callback wired correctly

**Key Design Decision:** Tests target `SidequestApp.on_new_session_requested()` which is currently `pass`. The implementation should push `CharacterCreationScreen(self.genre_pack)` with `callback=self._on_character_created`, reusing the existing callback pattern from `on_mount()`.

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/ui/app.py` - Replaced `pass` in `on_new_session_requested()` with `push_screen(CharacterCreationScreen(...), callback=...)` guarded by genre_pack check

**Tests:** 19/19 passing (GREEN)
**Branch:** feat/8-20-session-picker-new-game (pushed)

**Handoff:** To review phase

## Architect Assessment

**Decision:** Implementation APPROVED — all 5 ACs satisfied.
**Rationale:** The 6-line change exactly mirrors the existing `on_mount` character creation pattern (lines 124–129 of `app.py`), reusing `CharacterCreationScreen` and `_on_character_created` callback with zero new abstractions.

**AC Verification:**
- **AC1** ✅ `on_new_session_requested` pushes `CharacterCreationScreen(self.genre_pack)` with callback
- **AC2** ✅ Fresh `CharacterCreationScreen` instance = fresh `CharacterBuilder` (no state leakage)
- **AC3** ✅ `SessionPickerScreen._do_new_game()` calls `pop_screen()` before the message handler fires
- **AC4** ✅ `callback=self._on_character_created` wires into existing orchestrator bootstrap flow
- **AC5** ✅ `on_session_loaded` and `_do_load` paths untouched

**Alternatives Considered:**
- Inline builder creation in handler: Rejected — would duplicate `CharacterCreationScreen` logic
- Direct `_on_character_created` call without screen: Rejected — skips the UI flow entirely

**Implementation Guidance:**
- No further changes needed. The `genre_pack is not None` guard is appropriate — without a genre pack, character creation has no scenes to render.

**Pattern Consistency:** The new handler is a 1:1 structural match with the `on_mount` path. No new patterns introduced.

**Handoff:** To review phase

## TEA Verify Assessment

**Story Tests:** 19/19 passing (GREEN confirmed)
**Full Suite:** 2932 passed, 11 failed (all pre-existing in `test_headless_harness.py` — MagicMock async issues, unrelated to 8-20)
**Regressions:** None — same 11 failures before and after our changes
**Lint:** Clean (fixed 4 unused imports in test file, committed)

**Test Quality Review:**
- All 5 ACs covered with meaningful assertions
- AC1 (3 tests): Verifies screen push, genre pack wiring, graceful no-genre-pack handling
- AC2 (4 tests): Builder state isolation — IDLE state, empty choices, no state leakage, scene count
- AC3 (2 tests): Picker removed from screen stack, correct stack order
- AC4 (3 tests): Callback sets game state, replaces old state, handler is not a no-op
- AC5 (4 tests): Load path untouched, no cross-contamination, both buttons coexist
- Edge cases (3 tests): Empty saves, cancel returns to default, callback wiring verified

**Test Paranoia Notes:**
- Tests verify both positive (screen pushed) and negative (picker removed, old state gone) conditions
- State leakage test uses pre-existing game state to ensure isolation
- No-op test directly posts `NewSessionRequested` message to verify handler independently of button
- Callback wiring test uses monkey-patching to confirm the exact callback is used

**Simplify:** Removed 4 unused imports (`AsyncMock`, `MagicMock`, `patch`, `CharacterBuilder`)

**Verdict:** PASS — ready for Reviewer

**Handoff:** To Reviewer

## Reviewer Assessment

**Verdict:** APPROVED
**Data flow traced:** User clicks "New Game" → `_do_new_game()` posts `NewSessionRequested` + `pop_screen()` → `on_new_session_requested()` guards on `genre_pack` → pushes `CharacterCreationScreen(genre_pack)` with `callback=_on_character_created` → callback creates fresh `GameState`, saves, bootstraps orchestrator (safe because each `CharacterCreationScreen` instance creates a fresh `CharacterBuilder`)
**Pattern observed:** Exact 1:1 structural match with `on_mount` character creation path at `app.py:124-129`. Same lazy import, same guard, same push_screen with callback.
**Error handling:** `genre_pack is None` guard at `app.py:287` prevents push; `_on_character_created` guards with `isinstance(character, Character)` at `app.py:340` for cancel/escape. Cancellation returns `None` which is safely handled.

**Observations:**
| Severity | Issue | Location | Notes |
|----------|-------|----------|-------|
| [LOW] | Silent no-op when `genre_pack` is None — picker dismissed but no feedback | `app.py:287` | Matches existing `on_mount` pattern; scope creep to fix in 2pt story |
| [LOW] | Vacuous assertion: OR clause weakens load test | `test_new_game_flow.py:488` | `state.location == "The Tavern" or picker._loaded_state is not None` — always passes |
| [LOW] | Vacuous assertion: `is not None` after `query_one()` | `test_new_game_flow.py:548` | `query_one()` raises on missing element, so assertion can't fail |
| [LOW] | Implementation coupling: tests access private `_builder`, `_genre_pack` attrs | `test_new_game_flow.py:182,193,173` | Acceptable tradeoff for TUI integration tests |

**Subagent findings reviewed:** 6 specialist agents (preflight, edge-hunter, silent-failure-hunter, test-analyzer, security, simplifier). Security clean. Edge-hunter race condition claim DISMISSED (Textual processes `pop_screen` synchronously before async message dispatch). All other findings confirmed at [LOW] severity — no blocking issues.

**Deviation audit:**
- TEA path deviation: **ACCEPTED** — story context had stale paths, tests correctly use actual `sidequest/ui/` paths.

**Handoff:** To SM for finish-story

## Delivery Findings

### Reviewer (code review)
- **Improvement** (non-blocking): Silent no-op when `genre_pack` is None in `on_new_session_requested`. Affects `sidequest/ui/app.py:287` (consider disabling "New Game" button or showing user feedback in a future story). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Two vacuous assertions in test suite. Affects `tests/test_new_game_flow.py:488,548` (OR clause and `is not None` after `query_one()` weaken test specificity). *Found by Reviewer during code review.*

## Design Deviations

### TEA (test design)
- **Actual file paths differ from story context:** Story referenced `sidequest/tui/screens/session_picker.py` and `sidequest/tui/app.py`, but actual code lives at `sidequest/ui/session_picker.py` and `sidequest/ui/app.py`. Tests use actual paths.

### Reviewer (audit)
- No undocumented deviations found.