---
story_id: "8-12"
jira_key: "MSSCI-8-12"
epic: "MSSCI-8"
workflow: "playtest-review"
---
# Story 8-12: TUI integration: game loop in SidequestApp

## Story Details
- **ID:** 8-12
- **Jira Key:** MSSCI-8-12
- **Epic:** MSSCI-8 (Interactive Playtesting & UX Review)
- **Workflow:** playtest-review
- **Points:** 5
- **Priority:** p1
- **Stack Parent:** 8-11 (feat/8-11-tui-character-creation)

## Story Description

Integrate the game loop into the SidequestApp Textual TUI. The main gameplay (exploration, NPC encounters, narrative flow) currently runs in a CLI console loop, but needs to work within the Textual UI framework instead.

This is the continuation of 8-11 (TUI character creation) and paves the way for 8-13 (combat flow) and 8-14 (image panel rendering).

## Acceptance Criteria

- Game loop runs inside Textual widget (SidequestApp)
- Player exploration commands are captured from Textual input (not stdin)
- NPC encounters trigger properly within TUI context
- Narrative output renders in the story panel
- Turn-based flow is maintained (no threading issues with Textual event loop)
- No regressions in existing gameplay logic
- Session state persists across TUI interactions

## Workflow Tracking
**Workflow:** playtest-review
**Phase:** playtest
**Phase Started:** 2026-03-16T19:55:32Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T19:55:32Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

### UX Playtest — Game Loop Integration (2026-03-16)

**Playtest scope:** Structural code review + test suite verification of TUI game loop integration.
**Test suite:** 2664/2664 tests passing, 212 TUI/game-loop-specific tests passing.

---

#### Finding 1 — Panel state not wired after character creation (Bug, blocking)

`app.py:262-263` sets `.game_state` on `PartyStatusPanel` and `QuestLogPanel`, but both panels store state internally as `._game_state` (set in `__init__`). There is no property setter mapping `.game_state` → `._game_state`. The assignment silently creates a new public attribute while the private `._game_state` (used by all rendering/refresh methods) remains the empty initial `GameState`.

**Impact:** After character creation, the party status panel shows "No party members" and the quest log shows "No quests yet" permanently, even though the game state has real data. `refresh_party()` and `refresh_quests()` read from `._game_state` which is never updated.

**Fix:** Either add a `@game_state.setter` property to both panels that updates `._game_state`, or change app.py to set `._game_state` directly.

---

#### Finding 2 — Reactive messages not wired for new GameState (Bug, blocking)

`on_mount()` (app.py:117) sets `game_state.on_message = self.post_message` only when a `game_state` already exists at mount time. In `_on_character_created()` (app.py:249-270), a new `GameState` is created but `on_message` is never set on it.

**Impact:** State patches from the world_state agent (HP changes, quest updates, combat transitions) will call `_emit()` on the GameState, but since `on_message` is None, reactive messages (`CharacterStatsChanged`, `QuestLogChanged`, `CombatStateChanged`) are silently dropped. Panels never auto-refresh from orchestrator-driven state changes. Only the manual `refresh_party()` / `refresh_quests()` calls at the end of `_handle_command()` (app.py:209-210) provide updates.

**Fix:** Add `self.game_state.on_message = self.post_message` in `_on_character_created()` after creating the GameState.

---

#### Finding 3 — Synchronous subprocess blocks Textual event loop (Bug, blocking)

`_handle_command()` (app.py:194) is an async coroutine run via `run_worker(..., exclusive=True)` without `thread=True`. Inside it, `orchestrator.handle_player_input()` calls `session.send()` which runs `subprocess.run()` — a blocking call that can take up to 120 seconds (RESPONSE_TIMEOUT). Textual's `run_worker` for coroutines runs them on the main asyncio event loop by default, so the entire UI will freeze during agent responses.

**Impact:** The UI becomes completely unresponsive while waiting for Claude agent responses. No scrolling, no resize, no visual feedback — the "DM considers..." message appears but the app hangs until the response arrives.

**Fix:** Either add `thread=True` to the `run_worker()` call, or wrap the blocking `session.send()` calls in `asyncio.to_thread()` inside the orchestrator.

---

#### Finding 4 — No input disabling during command processing (Improvement, non-blocking)

While a command is being processed by the orchestrator (which can take many seconds), the `CommandInput` widget remains active. The `exclusive=True` flag on `run_worker` means a second command would cancel the in-flight worker. There's no visual indication that input is being processed — no disabled state, no spinner, no "waiting" placeholder.

**Impact:** Users can accidentally submit a second command that cancels the first, losing the in-progress response with no feedback.

**Fix:** Disable the input widget (or change its placeholder to "Waiting for DM...") when a command is in-flight, re-enable when the worker completes.

---

#### Finding 5 — Error handling swallows exceptions silently (Improvement, non-blocking)

`_handle_command()` (app.py:203-208) catches all exceptions and shows a generic "Something went wrong. Try again." message. The orchestrator's `_apply_combat_update()` and `_apply_state_update()` both have bare `except Exception: pass` blocks. Combined, these make debugging impossible during gameplay.

**Impact:** If an agent returns malformed output, the user sees a cryptic message or no state update, with no way to understand what went wrong.

---

#### Finding 6 — Old console GameLoop is orphaned (Gap, non-blocking)

`sidequest/game/loop.py` contains a complete console-based `GameLoop` class that uses `rich.prompt.Prompt.ask()` for input and `rich.console.Console` for output. This is the pre-TUI game loop and is not used by the Textual app at all. The TUI reimplements the game loop directly in `app.py`.

**Impact:** No functional impact — but the dual implementation creates maintenance risk. Any game loop logic changes need to be applied in two places.

**Recommendation:** Either remove the old `GameLoop` class or refactor shared logic into a common base.

---

#### Finding 7 — Character creation → game loop transition works correctly (Positive)

The `CharacterCreationScreen` → `_on_character_created` → `Orchestrator.start()` → "DM council is ready" flow is well-structured. The screen dismissal returns the Character object, the callback creates GameState and Orchestrator, primes agents in a background worker, and signals readiness. The guard `if not self._agents_ready: return` (app.py:188) correctly prevents commands before agents are initialized.

---

#### Finding 8 — Narrative panel implementation is solid (Positive)

Using `RichLog` with `markup=True, wrap=True, auto_scroll=True` is the right choice for streaming narrative text. Speaker labels are clearly formatted with bold markup. The `append_narrative()` API is clean and consistent.

---

#### Finding 9 — Command history and input widget work well (Positive)

`CommandInput` with up/down arrow history navigation is a good UX pattern for a game input. The `_HistoryInput` subclass correctly intercepts arrow keys before the base `Input` handles them, preventing cursor movement conflicts.

---

### Playtest Score

| Criterion | Score | Notes |
|-----------|-------|-------|
| Game loop renders in TUI | 7/10 | Architecture is sound but blocking subprocess freezes UI (F3) |
| Player input via Textual widget | 8/10 | Works well, needs disabled-during-processing state (F4) |
| NPC encounters display | 7/10 | Rendered as narrative text — functional but no special NPC UI |
| Narrative text display | 9/10 | RichLog with auto-scroll and markup is excellent |
| Party status updates | 4/10 | Broken — panel state not wired after character creation (F1, F2) |
| Quest log updates | 4/10 | Broken — same state wiring issue as party status (F1, F2) |
| No crashes/hangs | 3/10 | UI will freeze on every command due to blocking subprocess (F3) |
| **Overall** | **6/10** | Three blocking bugs must be fixed before this story can ship |

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No design deviations
