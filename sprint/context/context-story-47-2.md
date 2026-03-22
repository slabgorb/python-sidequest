---
parent: 47-context.md
workflow: tdd
---
# Story 47-2: Note-to-Narrator input UI (Shift+Enter expand)

## Business Context

The backend for Secret Notes (Story 47-1) is invisible without a UI surface. Players need a way to attach a private note to their action without disrupting the default "type action, press Enter" flow. The note field must be discoverable but not prominent — most turns won't need it, and it should not clutter the interface.

The design: a secondary input row beneath the primary action input, collapsed by default. Shift+Enter expands it. Escape collapses it. When expanded, the player types their aside. The action is submitted normally via the primary field — the note travels alongside it silently.

## Technical Guardrails

- **Modify:** `sidequest/client/input_bar.py`
  - Add a collapsed `QTextEdit` (or `QLineEdit`) widget for the note field.
  - Implement Shift+Enter key event in the primary input to expand the note field and focus it.
  - Implement Escape key event to collapse and clear the note field.
  - When the primary input submits (Enter), read the aside text from the note field if it is visible and non-empty.
  - Emit a single signal: `action_submitted(action: str, aside: str | None)`.
  - The note field should have placeholder text "Note to Narrator..." and muted/italic styling.

- **Modify:** `sidequest/client/connection.py`
  - The `send_action(action: str, aside: str | None = None)` method already exists (or must be updated) to populate `aside` in the `PLAYER_ACTION` WebSocket message payload.

- **Pattern:** PySide6 widget pattern — use `keyPressEvent` override or `QShortcut`. Follow existing widget patterns in `sidequest/client/`.

- **Do NOT modify:** `TurnManager`, `MessageComposer`, or any server-side code. This story is client-only.

## Scope Boundaries

**In scope:**
- Shift+Enter expands note field in `input_bar.py`
- Escape collapses and clears note field
- Note text included in `action_submitted` signal
- `send_action()` in `connection.py` populates `aside` field in WebSocket message
- Visual styling: muted/italic note field, "Note to Narrator..." placeholder
- Unit/widget tests for key behavior

**Out of scope:**
- Any server-side changes (covered by 47-1 and Epic 41)
- Persisting note text across turns
- Displaying the note back to the player in the narrative view (the note is private and silent)
- Voice input for notes (text-only for now)

## AC Context

1. **Default state collapsed:** On startup, the note field is not visible. The input bar shows only the primary action input and the walkie-talkie button.

2. **Shift+Enter expands:** When the primary input has focus and Shift+Enter is pressed, the note field appears below the primary input and receives focus. The primary input text is preserved.

3. **Escape collapses:** When the note field has focus and Escape is pressed, the note field collapses and clears. Focus returns to the primary input.

4. **Note travels with action:** When the player submits via Enter on the primary input, the `action_submitted` signal carries both `action` (primary input text) and `aside` (note field text, or `None` if empty/collapsed). After submission, both fields clear and the note field collapses.

5. **Empty note treated as None:** If the note field is expanded but empty when the action is submitted, `aside` is `None` in the emitted signal — not an empty string.

6. **WebSocket payload correct:** `connection.send_action("I help search the room", aside="I'm palming the ruby")` sends a `PLAYER_ACTION` message with `{"action": "I help search the room", "aside": "I'm palming the ruby"}`. `connection.send_action("I attack", aside=None)` sends `{"action": "I attack", "aside": null}`.

7. **Visual distinction:** The note field has placeholder text "Note to Narrator..." and uses a visually muted style (e.g., italic font, dimmer border) compared to the primary input, so it reads as secondary.

## Assumptions

- The client input bar widget (`sidequest/client/input_bar.py`) exists from Epic 42 and exposes a signal or callback for action submission.
- `sidequest/client/connection.py` has a `send_action()` method that constructs and sends the `PLAYER_ACTION` WebSocket message.
- PySide6's `qasync` bridge is already in place from Epic 42 — no new event loop concerns here.
- The note field does not need a "send note only" affordance — the note always accompanies an action.
