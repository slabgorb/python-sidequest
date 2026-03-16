---
story_id: "7-8"
jira_key: "MSSCI-7-8"
epic: "MSSCI-7"
workflow: "tdd"
---
# Story 7-8: Reactive UI updates — state mutations trigger panel refreshes via Textual messages

## Story Details
- **ID:** 7-8
- **Jira Key:** MSSCI-7-8
- **Workflow:** tdd
- **Stack Parent:** 7-4 (combat state roundtrip)
- **Points:** 3
- **Priority:** p2

## Description
Wire GameState changes to automatically trigger UI panel refreshes using Textual's message system. This connects the game state mutation layer to the reactive UI, ensuring that:
- PartyStatusPanel refreshes when character stats change
- QuestLogPanel refreshes when quests are added/completed
- CombatNarrativePanel refreshes when combat state changes

## Acceptance Criteria
- AC1: GameState mutations emit Textual messages
- AC2: PartyStatusPanel refreshes when character stats change
- AC3: QuestLogPanel refreshes when quests are added/completed
- AC4: Combat panel refreshes when combat state changes

## Key Files
- `sidequest/ui/app.py` — SidequestApp
- `sidequest/ui/party_status.py` — PartyStatusPanel
- `sidequest/ui/quest_log.py` — QuestLogPanel
- `sidequest/ui/combat_narrative.py` — CombatNarrativePanel
- `sidequest/game/state.py` — GameState

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-16T12:01:04Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T09:00:00Z | 2026-03-16T09:05:00Z | 5m |
| red | 2026-03-16T09:05:00Z | - | - |

## TEA Assessment

**Tests Required:** Yes
**Reason:** All 4 ACs require new reactive message infrastructure

**Test Files:**
- `tests/test_reactive_ui.py` — 26 tests covering all 4 ACs

**Tests Written:** 26 tests covering 4 ACs
- AC1 (7 tests): GameState mutations emit Textual messages — CharacterStatsChanged, QuestLogChanged, CombatStateChanged
- AC2 (3 tests): PartyStatusPanel refreshes on character stats change (HP via apply_patch and apply_combat_patch)
- AC3 (4 tests): QuestLogPanel refreshes on quest add/complete (single and batch updates)
- AC4 (4 tests): Combat panel refreshes — action bar visibility, turn order, available actions
- Message classes (6 tests): Verify Message subclass hierarchy and game_state attribute
- Edge cases (2 tests): Rapid mutations, empty patches, no-app safety

**Status:** RED (17 failing, 9 passing — passing tests are data-layer edge cases that work without message infrastructure)

**Implementation needed:**
1. Create `sidequest/ui/messages.py` with CharacterStatsChanged, QuestLogChanged, CombatStateChanged (Textual Message subclasses carrying game_state)
2. Wire `GameState.apply_patch()` and `apply_combat_patch()` to emit messages via callback/post_message
3. Add `on_character_stats_changed` handler to PartyStatusPanel
4. Add `on_quest_log_changed` handler to QuestLogPanel
5. Add `on_combat_state_changed` handler to SidequestApp (calls update_combat_ui)

**Handoff:** To Dev for implementation

## Delivery Findings

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test design)
- **Gap** (non-blocking): `combat_narrative.py` is a formatting module, not a panel widget. AC4 references "Combat panel" — tests target action bar and turn order display instead, which are the actual combat-related Textual widgets.
  Affects `sidequest/ui/combat_narrative.py` (may need a CombatNarrativePanel widget or AC4 wording clarification).
  *Found by TEA during test design.*

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/ui/messages.py` - New file: three Textual Message subclasses (CharacterStatsChanged, QuestLogChanged, CombatStateChanged)
- `sidequest/game/state.py` - Added on_message callback, _emit helper, message emissions in apply_patch() and apply_combat_patch()
- `sidequest/ui/app.py` - Wired game_state.on_message to app.post_message on mount; added on_combat_state_changed handler
- `sidequest/ui/party_status.py` - Added on_character_stats_changed handler
- `sidequest/ui/quest_log.py` - Added on_quest_log_changed handler

**Tests:** 26/26 passing (GREEN)
**Full suite:** 2334/2334 passing (no regressions)
**Branch:** feat/7-8-reactive-ui (pushed)

**Handoff:** To next phase (verify or review)

## Design Deviations

### Dev (implementation)
- No deviations from spec.

### TEA (test design)
- **Tests use callback-based message capture for non-UI tests**
  - Spec source: AC1 — "GameState mutations emit Textual messages"
  - Spec text: "GameState mutations emit Textual messages"
  - Implementation: Tests use `state.on_message = lambda` callback pattern for unit tests outside Textual app context; Pilot-based tests verify end-to-end message flow
  - Rationale: GameState is a Pydantic model, not a Textual widget — it cannot directly post_message. A callback/observer pattern lets both unit and integration tests work
  - Severity: minor
  - Forward impact: Dev must implement an observer pattern (callback or similar) on GameState rather than inheriting from Textual Widget