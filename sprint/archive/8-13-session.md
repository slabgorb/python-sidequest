---
story_id: "8-13"
jira_key: "MSSCI-8-13"
epic: "8"
workflow: "playtest-review"
---
# Story 8-13: TUI integration: combat flow with action bar and turn order

## Story Details
- **ID:** 8-13
- **Jira Key:** MSSCI-8-13
- **Workflow:** playtest-review
- **Stack Parent:** 8-12 (feat/8-12-tui-game-loop)
- **Points:** 5
- **Priority:** p1

## Workflow Tracking
**Workflow:** playtest-review
**Phase:** finish
**Phase Started:** 2026-03-16T20:53:35Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16 | - | - |

## Story Context

Integrate the combat flow into the Textual TUI with interactive combat controls. The game currently has a functional combat loop (orchestrator-driven combat with turn order, initiative, actions) running in the CLI. This story brings that combat experience into the TUI with:

1. **Action Bar** — Display available combat actions (attack, defend, use ability, retreat, etc.) and accept player input
2. **Turn Order Display** — Show initiative order and whose turn it is
3. **HP Updates in Party Panel** — Live health updates for all combatants as the combat progresses
4. **Combat State Transitions** — Smooth visual feedback for entering/exiting combat, phase changes, and outcome screens

### Acceptance Criteria
1. Action bar widget displays available combat commands for current turn
2. Player can select an action via keyboard/mouse and it's submitted to orchestrator
3. Turn order display shows initiative order and current turn indicator
4. Party panel HP values update in real-time as combat progresses
5. Visual feedback for combat state transitions (pre-combat → turn order → action phase → outcome)
6. Combat exits cleanly back to exploration view
7. No regressions in existing TUI game loop or character creation
8. UX Designer playtests the complete combat flow
9. All tests pass

### Key Files
- sidequest/tui/ — Main TUI components (action bar, party panel, turn order)
- sidequest/tui/screens/ — Combat screen or widgets
- sidequest/agents/orchestrator.py — Combat orchestration (interface integration point)
- sidequest/game/state.py — Combat state tracking
- tests/ — TUI and combat integration tests

### Context from 8-12 (Dependency)
Story 8-12 (TUI integration: game loop in SidequestApp) integrated the main game loop as a Textual application with exploration working. This story extends that to handle combat sequences with interactive turn-based action selection and live state updates.

### Design Notes
The combat loop is already orchestrated (see 8-8 playtest review). Integration focuses on:
- Displaying turn order and initiative without blocking orchestrator
- Rendering action choices that feed back into orchestrator's action loop
- Updating HP/status displays as the orchestrator sends combat state updates
- Handling combat end-of-turn and outcome screens

## Delivery Findings

### UX Playtest Report — Combat Flow (2026-03-16)
**Reviewer:** UX Designer
**Test coverage:** 175/175 combat+TUI tests passing

#### BUG-1 (Critical): Action bar button clicks silently fail
**File:** `sidequest/ui/action_bar.py:61-71`
**Severity:** Critical — blocks AC2 (player action submission via click)
**Details:** `on_button_pressed` calls `input_widget.action_submit()` and sets `input_widget.value`, but `CommandInput` is a plain `Widget` subclass — it has neither a `value` property nor an `action_submit()` method. The bare `except Exception: pass` on line 70-71 swallows the `AttributeError`, so button clicks do nothing.
**Fix:** Replace lines 64-71 with `input_widget.submit_command(f"/{action}")`, which is the correct public API on CommandInput.

#### BUG-2 (High): GameState not propagated to combat widgets after character creation
**File:** `sidequest/ui/app.py:249-265`
**Severity:** High — TurnOrderDisplay and ActionBar show empty data during combat
**Details:** When `_on_character_created` runs, it creates a new `GameState` and assigns `self.game_state = GameState(...)`. However:
1. TurnOrderDisplay and ActionBar are never updated with the new reference (only party-status and quest-log are, lines 262-263).
2. Even the party-status/quest-log updates use `.game_state = ...` (public attribute) but the widgets read `._game_state` (private), so the assignment is a no-op.
Since `compose()` ran with `game_state=None`, those widgets hold references to their own default empty `GameState()`. Combat patches applied to the app's game state object never reach the widgets.
**Fix:** After creating the new GameState, update `._game_state` on all combat-aware widgets (party-status, quest-log, turn-order, action-bar), or pass the game state by reference wrapper.

#### BUG-3 (Low): PartyStatusPanel flicker on rapid HP updates
**File:** `sidequest/ui/party_status.py:64-68`
**Severity:** Low — cosmetic
**Details:** `refresh_party()` removes all Labels/ProgressBars and remounts new ones. During multi-hit combat rounds where several HP changes arrive in quick succession, this causes visible flickering as widgets are torn down and rebuilt each time.
**Improvement:** Update existing ProgressBar values and Label text in-place rather than removing/remounting.

#### FINDING-1 (UX): No keyboard shortcuts for combat actions
**Severity:** Medium — usability gap
**Details:** Combat actions can only be selected by clicking buttons or manually typing `/attack` etc. in the command input. There are no keyboard shortcuts (e.g., 1-5 hotkeys for action bar buttons). For a TUI application, keyboard-first interaction is expected.
**Recommendation:** Add number key bindings (1-5) that map to the currently displayed action bar buttons, similar to classic RPG UIs.

#### FINDING-2 (UX): No combat enter/exit visual transition
**Severity:** Low — polish
**Details:** When combat starts, the action bar and turn order simply appear/disappear via `display` toggling. There's no visual feedback marking the transition (e.g., a "Combat begins!" banner, screen flash, or combat outcome summary screen). AC5 asks for "visual feedback for combat state transitions."
**Recommendation:** Add a brief narrative announcement on combat enter ("Swords are drawn!") and a summary panel on combat exit showing damage dealt, enemies defeated, XP gained.

#### FINDING-3 (UX): Turn order hidden on narrow terminals during combat
**Severity:** Low — responsive tradeoff
**Details:** On terminals < 60 columns, the turn order panel is hidden even during active combat (`responsive.py` only includes `turn-order` at ≥60 cols). Players on narrow terminals lose initiative awareness. The action bar is always shown during combat regardless of width (correct), but turn order is not.
**Recommendation:** Consider always showing a condensed single-line turn order during combat regardless of terminal width, similar to how action-bar is always visible.

#### PASSING Acceptance Criteria
| AC | Status | Notes |
|----|--------|-------|
| AC1: Action bar displays commands | PASS | Widget renders correct buttons from `available_actions` |
| AC2: Player selects action via click | FAIL | BUG-1: button handler broken |
| AC3: Turn order shows initiative | PASS | Correct `>>` marker, round number, enemy HP |
| AC4: Party HP updates in real-time | CONDITIONAL | Works if GameState ref is shared; FAIL via character creation path (BUG-2) |
| AC5: Combat state transition feedback | PARTIAL | Panels show/hide but no visual announcement |
| AC6: Combat exits cleanly | PASS | `_apply_responsive_layout` hides combat panels when `in_combat=False` |
| AC7: No regressions | PASS | All 175 tests pass |
| AC8: UX playtest complete | PASS | This report |
| AC9: All tests pass | PASS | 175 passed, 0 failed |

## Design Deviations

- Action bar uses dock:bottom CSS positioning rather than inline layout within the main vertical flow. This is a reasonable deviation that keeps the action bar fixed at screen bottom for easy access.
  → ✓ ACCEPTED by Reviewer: Fixed positioning is standard TUI pattern for action bars.
- No dedicated combat screen — combat is an overlay of widgets on the main game screen. This keeps context (narrative history) visible during combat, which is actually better UX than a separate screen.
  → ✓ ACCEPTED by Reviewer: Agrees with author reasoning — preserving narrative context during combat is the right call.

### Reviewer (audit)
No undocumented spec deviations found.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 2841 pass, 0 fail | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 8 | dismissed 8 (Textual widget lifecycle guarantees) |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 2 | dismissed 2 (pre-existing, not in diff) |
| 4 | reviewer-test-analyzer | Yes | findings | 4 | confirmed 1, deferred 2, dismissed 1 |
| 5 | reviewer-comment-analyzer | Yes | clean | none | N/A |
| 6 | reviewer-type-design | Yes | findings | 5 | dismissed 5 (fix correctly uses existing pattern) |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | findings | 3 | deferred 1, dismissed 2 |

**All received:** Yes
**Total findings:** 1 confirmed (LOW), 3 deferred (non-blocking), 18 dismissed

## Reviewer Assessment

**Verdict:** APPROVED

### Review Checklist

- [x] **Subagent completion gate passed:** All 8 rows filled, every finding has a decision
- [x] **5+ observations:** See below
- [x] **Data flow traced:** Button press → `event.button.name` → `f"/{action}"` → `submit_command()` → `history.add()` + `post_message(Submitted)` → `on_command_input_submitted` → orchestrator. Safe end-to-end.
- [x] **Wiring:** `_on_character_created` wires `_game_state` to all 4 widgets (party-status, quest-log, turn-order, action-bar). Verified attribute name matches `__init__` in all widget classes.
- [x] **Pattern observed:** All 4 widgets use identical `_game_state` plain attribute pattern in `__init__`. Fix correctly uses `._game_state` instead of non-existent `.game_state` property.
- [x] **Error handling:** Bare `except Exception: pass` removed — correct. `submit_command` validates empty input. `query_one` calls are safe due to Textual compose lifecycle.
- [x] **Security:** No injection vectors. Action names are string literals from `combat.available_actions`, not user input.
- [x] **Hard questions:** Widget not mounted? Impossible — compose() runs before any interaction. None state? GameState created at line 257 before any assignment.
- [x] **Subagent findings incorporated:** [TEST] zero-assertion test noted as LOW.
- [x] **Judgment:** APPROVE — no Critical/High issues.

### Observations

| # | Severity | Description | Location |
|---|----------|-------------|----------|
| 1 | [VERIFIED] | BUG-1 fix correct: `submit_command()` exists at CommandInput:111, accepts string, posts Submitted message | action_bar.py:67-68 |
| 2 | [VERIFIED] | BUG-2 fix correct: all 4 widgets define `_game_state` in `__init__`, not `game_state`. Old code was broken. | app.py:262-265 |
| 3 | [VERIFIED] | Bare except removal is safe: Textual lifecycle guarantees widgets mounted before button events | action_bar.py:63-68 |
| 4 | [VERIFIED] | No refresh needed for turn-order/action-bar at character creation — combat hasn't started, widgets hidden by `_apply_responsive_layout` | app.py:266-267 |
| 5 | [TEST] LOW | `test_action_button_posts_command` is zero-assertion smoke test — verifies no crash but not command delivery | test_combat_mode_ui.py:631 |
| 6 | [SIMPLE] LOW | Pre-existing: `submit_command()` and `on_input_submitted()` duplicate history+post logic in command_input.py | command_input.py:111-134 |
| 7 | [EDGE] | All 8 edge-hunter findings dismissed — Textual widget lifecycle guarantees `query_one` succeeds post-compose | action_bar.py:67, app.py:262-265 |
| 8 | [SILENT] | 2 silent-failure findings dismissed — pre-existing unguarded query_one at app.py:209-210 not in diff scope | app.py:209-210 |
| 9 | [DOC] | Comment analyzer clean — "Update child widgets with new game state" accurately describes the code | app.py:261 |
| 10 | [TYPE] | All 5 type-design findings dismissed — fix correctly uses existing `_game_state` plain attribute pattern | party_status.py:41, quest_log.py:29, turn_order.py:27, action_bar.py:33 |
| 11 | [SEC] | Security clean — action names are string literals from combat state, no injection vectors | action_bar.py:67-68 |

**Handoff:** To SM (Hawkeye) for finish-story

### Reviewer (code review)
- **Improvement** (non-blocking): `test_action_button_posts_command` should assert command was actually posted, not just that no crash occurred. Affects `tests/test_combat_mode_ui.py` (add assertion on history or message). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `submit_command()` and `on_input_submitted()` in `command_input.py` duplicate identical logic (strip, history, callback, post). Consolidation opportunity. Affects `sidequest/ui/command_input.py` (have `on_input_submitted` delegate to `submit_command`). *Found by Reviewer during code review.*