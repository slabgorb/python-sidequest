---
story_id: "47-2"
jira_key: null
epic: "E47"
workflow: "tdd"
---
# Story 47-2: Note-to-Narrator input UI (Shift+Enter expand)

## Story Details
- **ID:** 47-2
- **Jira Key:** null (personal project)
- **Workflow:** tdd
- **Repos:** sidequest
- **Branch:** feat/47-2-note-to-narrator-ui
- **Stack Parent:** 47-1 (backend plumbing)

## Story Context

**Epic:** E47 — Custom Client: Secret Notes

This story delivers the **client-side UI** for inbound asymmetry: a secondary input field that allows players to send a private note to the Narrator alongside their public action. The Narrator sees both; other players see only the action.

The backend plumbing (story 47-1) already accepts an `aside` parameter in `TurnManager.submit()` and composes a `[PRIVATE NOTES]` section in the Narrator prompt. This story wires the UI surface: a collapsed note field that expands via Shift+Enter, accepts the player's secret message, and sends it alongside the action via the WebSocket `PLAYER_ACTION` message.

### Dependencies
- Story 47-1 (backend) must be complete
- Epic 42 (PySide6 client shell) must be complete — the input bar widget must exist

### Technical Scope

**Modify:** `sidequest/client/input_bar.py`
- Add a collapsed `QTextEdit` or `QLineEdit` widget for the note field below the primary action input
- Implement Shift+Enter key event to expand the note field and focus it
- Implement Escape key event to collapse and clear the note field
- When the primary input submits (Enter), read the aside text from the note field if visible and non-empty
- Emit a signal: `action_submitted(action: str, aside: str | None)`
- Visual styling: placeholder text "Note to Narrator...", muted/italic appearance to signal secondary importance

**Modify:** `sidequest/client/connection.py`
- Ensure `send_action(action: str, aside: str | None = None)` populates `aside` in the `PLAYER_ACTION` WebSocket message payload

**Do NOT modify:** Server-side code, `TurnManager`, `MessageComposer`, or Orchestrator.

## Acceptance Criteria

1. **Default state collapsed:** On startup, the note field is not visible. The input bar shows only the primary action input and walkie-talkie button.

2. **Shift+Enter expands:** When the primary input has focus and Shift+Enter is pressed, the note field appears below the primary input and receives focus. The primary input text is preserved.

3. **Escape collapses:** When the note field has focus and Escape is pressed, the note field collapses and clears. Focus returns to the primary input.

4. **Note travels with action:** When the player submits via Enter on the primary input, the `action_submitted` signal carries both `action` (primary text) and `aside` (note text, or `None` if empty/collapsed). After submission, both fields clear and the note field collapses.

5. **Empty note treated as None:** If the note field is expanded but empty when the action is submitted, `aside` is `None` in the emitted signal — not an empty string.

6. **WebSocket payload correct:** `connection.send_action("I help search the room", aside="I'm palming the ruby")` sends a `PLAYER_ACTION` message with `{"action": "I help search the room", "aside": "I'm palming the ruby"}`. `connection.send_action("I attack", aside=None)` sends `{"action": "I attack", "aside": null}`.

7. **Visual distinction:** The note field has placeholder text "Note to Narrator..." and uses visually muted style (italic font, dimmer border) compared to the primary input.

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T19:02:12Z 14:50

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23 14:50 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No deviations — implementation matches spec exactly.

### Architect (reconcile)

No additional deviations found. Implementation aligns with all 7 ACs and technical guardrails as confirmed during spec-check. Reviewer's 2 medium / 3 low findings are non-blocking and do not represent spec divergence. Lint fix commit is cosmetic only.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/client/input_bar.py` - Added `_AsideInput` widget class, Shift+Enter expand, Escape collapse, submit collapse, italic font + placeholder
- `sidequest/client/connection.py` - Added `send_action()` method with aside kwarg

**Tests:** 24/24 passing (GREEN)
**Branch:** feat/47-2-note-to-narrator-ui (pushed)

**Handoff:** To next phase

## TEA Assessment

**Tests Required:** Yes
**Reason:** UI widget behavior with key events, signal payloads, and WebSocket integration

**Test Files:**
- `tests/test_input_bar_aside.py` - 24 tests: default collapsed (AC1), Shift+Enter expand (AC2), Escape collapse (AC3), note travels with action (AC4), empty note as None (AC5), WebSocket payload (AC6), visual styling (AC7)

**Tests Written:** 24 tests covering 7 ACs (15 failing, 9 pass against existing code)
**Status:** RED (failing - ready for Dev)

**Notes:**
- 9 tests pass because existing `InputBar` already has `_aside_input` hidden by default and `_on_submit()` already reads aside text. These will stay green.
- 15 tests fail on: Shift+Enter (currently inserts newline instead of expanding aside), Escape on aside (no collapse handler), submit not collapsing aside, `GameClient.send_action()` method missing, placeholder/italic styling.
- Used `QApplication.instance() or QApplication(sys.argv)` singleton pattern matching `test_inline_illustrations.py`.

**Handoff:** To Dev for implementation

## Architect Assessment (spec-check)

**Decision:** Implementation matches spec. All 7 ACs pass.

| AC | Verdict | Evidence |
|----|---------|----------|
| AC1: Default state collapsed | **PASS** | `_aside_input.setVisible(False)` at init (input_bar.py:81) |
| AC2: Shift+Enter expands | **PASS** | `ShiftModifier` check (line 23) → `expand_aside` signal → `setVisible(True)` + `setFocus()` (lines 88-90). Primary text preserved. |
| AC3: Escape collapses | **PASS** | `_AsideInput.keyPressEvent` emits `collapse_requested` → `_collapse_aside()` clears, hides, refocuses primary (lines 92-95) |
| AC4: Note travels with action | **PASS** | `_on_submit()` reads aside when visible+non-empty (lines 102-106), emits `action_submitted(text, aside)`, then clears both + collapses (lines 109-111) |
| AC5: Empty note treated as None | **PASS** | `.strip()` on aside text, only set if truthy — empty/whitespace → `None` (lines 104-106) |
| AC6: WebSocket payload correct | **PASS** | `send_action(action, *, aside=None)` sends `{"action": action, "aside": aside}` via `send()` (connection.py:108-110). `None` → JSON `null`. |
| AC7: Visual distinction | **PASS** | Placeholder "Note to Narrator..." (line 77), italic `QFont` (lines 78-80) |

**Technical Guardrail Compliance:**
- Only `input_bar.py` and `connection.py` modified — ✅
- Server-side code, `TurnManager`, `MessageComposer` untouched — ✅
- PySide6 widget pattern followed (`keyPressEvent` override, signals) — ✅
- `aside` is keyword-only in `send_action()` — consistent with 47-1 pattern — ✅

**Design notes:**
- `_AsideInput` uses `QLineEdit` (not `QTextEdit`) — appropriate for single-line private notes, keeps it secondary to the multi-line action input.
- `action_submitted` signal uses `Signal(str, object)` rather than `Signal(str, str)` to allow `None` — correct PySide6 pattern for optional typed args.
- Submit from aside field (Enter in `_AsideInput`) also triggers `_on_submit` via `returnPressed` (line 82) — good UX, player doesn't have to click back to primary.

**Handoff:** To verify phase

## TEA Verify Assessment

**Tests:** 24/24 GREEN
**Regression Check:** 49/49 (aside + existing websocket tests) all pass. No regressions.
**Simplify Report:**
- Reuse: Test helper duplication (signal capture, key simulation) — premature extraction for a single test file
- Quality: Signal(str, object) is correct PySide6 pattern; other findings are pre-existing (Epic 42)
- Efficiency: Clean — no findings
**Simplify Changes:** None applied

**Handoff:** To Reviewer