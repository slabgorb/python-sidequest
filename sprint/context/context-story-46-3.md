---
parent: 46-context.md
workflow: tdd
---
# Story 46-3: Transcript display and verification UI

## Business Context

The walkie-talkie experience breaks down if the transcript submits the wrong words silently. Players need a moment to see what Whisper heard, correct a misfire, and confirm. But the interaction must be fast — in the flow of play, stopping to explicitly click "Confirm" on every action is friction. This story adds a transcript verification widget to the input bar: the transcript populates automatically after PTT release, the player can glance, edit if needed, and hit Enter (or wait 3 seconds for auto-submit). It also satisfies FR42 from the PRD.

## Technical Guardrails

- **Modify:** `sidequest/client/input_bar.py` — `InputBar` widget. Add a `set_transcript(text: str)` method that populates the existing `QLineEdit` with the transcript text and enters a "transcript verification" state (brief visual highlight or border change to indicate it came from voice).
- **Transcript verification state:**
  - The `QLineEdit` shows the transcript text, selected/highlighted (so the player can immediately type to replace if wrong)
  - A small label appears temporarily: "From voice — press Enter to submit" (fades out after 2 seconds)
  - Press Enter: submit the text as a `PLAYER_ACTION` (same path as typed input) and clear the label
  - Auto-submit after 3 seconds if the player has not edited or cleared the field (configurable via `client_prefs.json` key `"voice_auto_submit_ms"`, default 3000)
  - Pressing Escape or Backspace-to-empty cancels the transcript and returns to normal input mode without submitting
- **Empty transcript handling:** If `Transcript.text.strip()` is empty, do not call `set_transcript()`. Show a brief status indicator: "No speech detected" in the status bar (not the input field). The PTT button/icon returns to idle state.
- **PTT visual feedback:** The push-to-talk indicator (walkie-talkie icon in input bar) should change state:
  - Idle: icon at normal opacity
  - Capturing: icon highlighted / pulsing (subtle, genre-appropriate)
  - Processing: icon shows activity indicator ("thinking...")
  - Transcript ready: icon returns to idle; input field shows transcript
- **Configurable PTT key:** Add `"ptt_key"` to `client_prefs.json` (default: `"Space"`). The input bar reads this at startup and binds the `QShortcut` accordingly. Supported values: `"Space"`, `"RightAlt"`, `"F2"`, `"CapsLock"`.
- **Do not modify:** `WhisperBackend`, `MicRouter`, `connection.py`. This story is display/UX only.
- **Pattern:** Follow existing `InputBar` patterns. Keep the verification state transient — it should not feel like a separate mode, just a brief confirmation moment.

## Scope Boundaries

**In scope:**
- `InputBar.set_transcript()` populating the existing input field
- "From voice" label with fade-out
- Auto-submit after configurable timeout
- Escape/backspace cancel
- Empty transcript "No speech detected" status
- PTT icon states (idle / capturing / processing / ready)
- Configurable PTT key via `client_prefs.json`
- Tests for the state transitions

**Out of scope:**
- Transcript history or playback (future)
- Confidence display (future — `Transcript.confidence` is not currently populated by `WhisperTranscriber`)
- Multi-language transcription UI (future)
- Undo/redo for voice submissions (future)

## AC Context

1. **Transcript populates input field:** When `InputBar.set_transcript("I charge the archer")` is called, the `QLineEdit` displays "I charge the archer" with the text selected (ready to overtype if wrong).

2. **"From voice" label appears and fades:** A label reading "From voice — press Enter to submit" appears adjacent to the input field and fades out after 2 seconds. It does not block interaction.

3. **Enter submits transcript as action:** After `set_transcript("I tackle him off the ledge")` is called, pressing Enter calls `connection.send_action("I tackle him off the ledge")` and clears the input field. Identical behavior to typed input submission.

4. **Auto-submit after 3 seconds:** If the player does not interact with the input field within 3 seconds after `set_transcript()` is called, the transcript is automatically submitted. The default can be overridden via `client_prefs.json`.

5. **Escape cancels:** Pressing Escape after `set_transcript()` clears the input field, dismisses the "From voice" label, and does not submit any action. PTT icon returns to idle.

6. **Empty transcript shows status:** When `Transcript.text.strip() == ""`, `set_transcript()` is NOT called. Instead, a "No speech detected" message appears in the audio status bar for 2 seconds. The input field is unchanged.

7. **PTT icon shows capture state:** While the PTT key is held, the walkie-talkie icon in the input bar changes to a "capturing" visual state. After release (during Whisper processing), it shows a "processing" state. When the transcript is ready (or empty), it returns to idle. The icon must not permanently get stuck in a non-idle state if an error occurs.

8. **Configurable PTT key loaded at startup:** If `client_prefs.json` contains `{"ptt_key": "RightAlt"}`, the PTT key binding uses `Qt.Key_Alt` (right modifier). The default ("Space") is used if the key is absent or invalid.

## Assumptions

- Story 46-1 is complete: `MicRouter` emits PTT state events the input bar can subscribe to
- Story 46-2 is complete: `WhisperBackend.transcribe()` produces a `Transcript` with a `text` field
- The wiring from `MicRouter` → `WhisperBackend` → `InputBar.set_transcript()` can be set up in `sidequest/client/app.py` at startup (callback chain or asyncio event)
- `connection.send_action(text: str)` exists from E41/E42 and sends a `PLAYER_ACTION` message over WebSocket
- `client_prefs.json` persistence is established in Story 45-4; this story extends it with `ptt_key` and `voice_auto_submit_ms`
