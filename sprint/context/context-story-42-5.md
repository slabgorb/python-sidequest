---
parent: 42-context.md
workflow: tdd
---
# Story 42-5: Text action input bar with submit

## Business Context

The action input bar is how players communicate with the game. Text typed here becomes a `PLAYER_ACTION` message sent to the server — the fundamental game loop input. This story wires that input to the WebSocket.

After this story, the full basic game loop is functional: connect → receive narration → type action → send → receive narration. Text only, no voice or illustrations yet.

## Technical Guardrails

- **Create:** `sidequest/client/input_bar.py` — `InputBar(QWidget)`: `QLineEdit` for action text, Submit `QPushButton`, optional "Note to Narrator" collapsed section
- **Modify:** `sidequest/client/app.py` — add `InputBar` to the bottom of the main layout (below `NarrativeView`)
- **Submit action:** On Enter key press or button click, if input is not empty: call `await client.send(MessageType.PLAYER_ACTION, {"action": text, "aside": aside_text or None})`. Clear the input after sending. Disable input while waiting for response (re-enable when `NARRATION` or `TURN_STATUS` received).
- **Note to Narrator:** A secondary `QLineEdit` for the `aside` parameter. Hidden by default. Revealed via Shift+Enter or a pen icon button. The aside text is included in the `PLAYER_ACTION` payload when present. It clears along with the main input on submit.
- **Keyboard shortcuts:** Enter to submit. Shift+Enter to toggle the note-to-Narrator section. Escape to clear both fields.
- **Disabled state during turn resolution:** After submitting, set `input_line.setEnabled(False)` and button text to "Waiting..." until a `NARRATION` or `TURN_STATUS` message is received. This prevents double-submit.
- **TURN_STATUS handler:** When `TURN_STATUS {"status": "waiting"}` arrives, keep input disabled and show "Waiting for other players..." as placeholder text. When `NARRATION` arrives, re-enable.
- **Aside privacy:** The aside field has placeholder text "Secret note to the Narrator (only you and the Narrator see this)". No other visual distinction.
- **Pattern:** Reference the ADR section on Secret Notes to Narrator — the `aside` field in `PLAYER_ACTION` is the wire format.

## Scope Boundaries

**In scope:**
- `InputBar` widget with main action input and collapsible aside field
- Submit via Enter or button
- Disable during turn resolution, re-enable on response
- `PLAYER_ACTION` message construction with optional `aside`
- Keyboard shortcuts (Enter, Shift+Enter, Escape)
- `TURN_STATUS` handler to show waiting state

**Out of scope:**
- Push-to-talk voice input (post-MVP, separate story)
- Input history / up-arrow recall
- Autocomplete
- Character count display

## AC Context

1. **Input bar renders:** `InputBar` appears at the bottom of the main window below the narrative panel.

2. **Action sent on Enter:** Typing "I examine the door" and pressing Enter calls `client.send(MessageType.PLAYER_ACTION, {"action": "I examine the door", "aside": None})`.

3. **Input clears after submit:** The action input field is empty after a successful send.

4. **Disabled after submit:** The input field is disabled and shows "Waiting..." immediately after sending, before any server response arrives.

5. **Re-enabled on NARRATION:** When a `NARRATION` message is received, the input field is re-enabled and placeholder text returns to normal.

6. **Aside included when present:** With the aside section expanded and "I'm palming the ruby" typed, submitting sends `{"action": "I help search", "aside": "I'm palming the ruby"}`.

7. **Aside hidden by default:** The aside section is not visible unless Shift+Enter has been pressed.

8. **Empty input not sent:** Pressing Enter with an empty input field does nothing — no message sent, no network call.

## Assumptions

- `GameClient` instance is accessible on `SidequestClientApp` when `InputBar` needs to call `send()`
- The async `send()` call is wrapped in `asyncio.ensure_future()` from the Qt slot (qasync pattern)
- Input is plain text only — no markdown formatting in the action string
