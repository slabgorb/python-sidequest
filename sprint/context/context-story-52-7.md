---
parent: context-epic-52.md
workflow: tdd
---
# Story 52-7: Transcript flash-confirm UX — 2s preview with cancel before auto-send

## Business Context

Keith's M3 Max dictates and relies heavily on voice input. Other players use voice via push-to-talk. Whisper (implemented in Epic 46) is excellent but not infallible — it mishears names, conflates similar-sounding words, and occasionally hallucinates in noisy environments. If the transcript auto-submits silently, a misheard action like "I attack the ore golem" becoming "I attract the organ" creates confusion and ruins immersion. Players deserve a quick glance at what the system heard before it becomes a game action.

But the flash-confirm must not be friction. Stopping to explicitly click "Confirm" on every voice action kills the flow of play. This story adds a `TranscriptPreviewWidget` that appears briefly after PTT release, shows the Whisper transcript for 2 seconds with a visual countdown, and auto-submits unless the player re-presses PTT to cancel. The result is a safety net that stays out of the way when Whisper is accurate (the common case) and rescues the player when it is not.

This is a standalone improvement to the Epic 46 voice pipeline. It is a purpose-built preview widget, not a modification to the existing `InputBar` verification state from Story 46-3 — that widget serves the slower "edit and confirm" case; this one serves the fast "glance and go" case for when the game table is moving quickly.

## Technical Guardrails

- **Create:** `sidequest/client/transcript_preview.py` — `TranscriptPreviewWidget` class.
- **Widget behavior:**
  - Shown as a floating overlay or a dedicated panel above the input bar (not embedded in the text input field itself — keep it visually distinct from typed input)
  - Displays the Whisper transcript text prominently
  - Shows a visual countdown: either a progress bar that drains over 2 seconds, or a countdown label ("2s... 1s..."), or an animated ring indicator — choose the most legible option at game table viewing distances
  - Auto-submits after 2 seconds (configurable via `client_prefs.json` key `"transcript_preview_ms"`, default 2000)
  - Cancel: re-pressing the PTT key during the preview window cancels the submission, clears the widget, and returns to idle. The action is discarded — not queued, not sent.
  - Cancel must NOT restart a new PTT capture — the cancel gesture is PTT-press-during-preview, and the PTT state machine must distinguish this from starting a new capture.
- **PySide6 implementation:** Use `QWidget` or `QFrame` as the base. The countdown timer uses `QTimer` with 100ms ticks to update the visual progress. Do not use `QDialog` or modal widgets — the preview must be dismissible and non-blocking.
- **State machine:** `TranscriptPreviewWidget` has an internal state: `IDLE`, `PREVIEWING`, `SUBMITTED`, `CANCELLED`. Transitions:
  - `IDLE → PREVIEWING`: triggered by `show_preview(text: str)`
  - `PREVIEWING → SUBMITTED`: countdown expires → calls `on_submit(text: str)` callback → `IDLE`
  - `PREVIEWING → CANCELLED`: PTT re-press during preview → calls `on_cancel()` callback → `IDLE`
  - Only valid from `PREVIEWING`: transitions from any other state are no-ops (guards required)
- **`on_submit` callback signature:** `Callable[[str], None]` — receives the transcript text. In `client/app.py`, this is wired to `connection.send_action(text)`.
- **`on_cancel` callback signature:** `Callable[[], None]` — no arguments. Used to update PTT icon state back to idle.
- **Integration in `client/app.py`:** After `WhisperBackend.transcribe()` returns a non-empty `Transcript`, call `transcript_preview.show_preview(transcript.text)`. Wire `on_submit` to `connection.send_action`. Wire `on_cancel` to the PTT icon idle reset.
- **Empty transcript:** If `Transcript.text.strip() == ""`, do not call `show_preview()`. The existing "No speech detected" handling from Story 46-3 applies.
- **Relationship to Story 46-3 `InputBar.set_transcript()`:** These are two different UX paths for two different workflows. `set_transcript()` is the "slow confirm" path — text appears in the input box for editing, 3-second auto-submit. `TranscriptPreviewWidget` is the "fast confirm" path — overlay widget, 2-second auto-submit, cancel-only (no editing). The client app chooses which path to use based on a `client_prefs.json` key `"transcript_mode"` with values `"preview"` (this story, default) or `"edit"` (Story 46-3 behavior). If `"preview"` is selected, bypass `set_transcript()` and use `TranscriptPreviewWidget` instead.
- **Do not modify:** `MicRouter`, `WhisperBackend`, `InputBar.set_transcript()`, `connection.py`. This story is a new widget + wiring only.
- **Pattern:** Follow the PySide6 widget patterns in `sidequest/client/input_bar.py` and `sidequest/client/audio_status.py`. Use `Signal` for internal state changes.

## Scope Boundaries

**In scope:**
- `sidequest/client/transcript_preview.py` with `TranscriptPreviewWidget`
- `IDLE / PREVIEWING / SUBMITTED / CANCELLED` state machine
- 2-second countdown visual (progress bar or countdown label)
- Auto-submit when countdown expires
- Cancel via PTT re-press during preview window
- `on_submit` and `on_cancel` callbacks
- `transcript_preview_ms` config key in `client_prefs.json`
- `transcript_mode` config key (`"preview"` vs `"edit"`) in `client_prefs.json`
- Wiring in `client/app.py`: `WhisperBackend` → `TranscriptPreviewWidget` → `connection.send_action`
- Unit tests for all state transitions (no Qt event loop required — mock `QTimer`)

**Out of scope:**
- Editing the transcript during preview (that is Story 46-3's `set_transcript()` path)
- Confidence score display
- Partial-transcript real-time preview during recording (real-time Whisper streaming)
- Voice activity detection (VAD) — PTT is the input gate, not VAD
- History of past transcripts
- Accessibility / screen reader support (future)

## AC Context

1. **`show_preview(text)` transitions to PREVIEWING:** Calling `widget.show_preview("I charge the archer")` when in `IDLE` state: sets `widget.state == PREVIEWING`, makes the widget visible, displays the text "I charge the archer", and starts the countdown timer. If called from any state other than `IDLE`, it is a no-op (no double-preview, no crash).

2. **Auto-submit after 2 seconds:** After `show_preview("I tackle him off the ledge")` is called and 2000ms elapses with no PTT cancel: `on_submit("I tackle him off the ledge")` is called exactly once. Widget state returns to `IDLE`. Widget is hidden. Verify with a test that mocks `QTimer` and advances it manually.

3. **Cancel via PTT re-press:** After `show_preview("I search the barrel")` is called, simulating a PTT press event: `on_cancel()` is called. `on_submit()` is NOT called. Widget state returns to `IDLE`. Widget is hidden. The cancelled text is not submitted.

4. **Countdown is visual:** During `PREVIEWING`, the countdown visual (progress bar or label) updates at each `QTimer` tick. At t=0ms the bar is full; at t=2000ms the bar is empty (just before auto-submit fires). The visual must not jump or freeze — it should progress smoothly at 100ms intervals.

5. **Configurable duration:** With `client_prefs.json` containing `{"transcript_preview_ms": 3000}`, the auto-submit fires after 3 seconds, not 2. With `{"transcript_preview_ms": 500}`, it fires after 0.5 seconds. The default is 2000ms when the key is absent.

6. **`transcript_mode` selection:** With `{"transcript_mode": "preview"}` (default), the PTT pipeline calls `transcript_preview.show_preview(text)` and does NOT call `InputBar.set_transcript(text)`. With `{"transcript_mode": "edit"}`, the reverse: `set_transcript()` is called and `TranscriptPreviewWidget` is not shown. With an invalid value, fall back to `"preview"`.

7. **Empty transcript does not show preview:** When the Whisper result is `""` or whitespace-only, `show_preview()` is never called. The "No speech detected" flow from Story 46-3 handles it. Confirm in tests by asserting `widget.state == IDLE` after an empty-transcript scenario.

8. **PTT cancel does not restart capture:** When PTT is re-pressed during PREVIEWING, `MicRouter.on_ptt_pressed()` is NOT called. The cancel gesture is intercepted before reaching `MicRouter`. This prevents immediately starting a new recording while the player intended to cancel. Implement by checking `transcript_preview.state == PREVIEWING` in the PTT key handler before routing to `MicRouter`.

9. **Widget not visible during IDLE:** In `IDLE` state, `widget.isVisible() == False`. Callers must not need to explicitly hide the widget; the state machine handles visibility.

## Assumptions

- Epic 46 is complete: `MicRouter` (46-1), `WhisperBackend` (46-2), and `InputBar.set_transcript()` (46-3) all exist and are operational.
- `Transcript` dataclass has a `.text: str` field, importable from the existing Whisper pipeline.
- `client/app.py` is the wiring point; `TranscriptPreviewWidget` is instantiated there alongside `InputBar` and receives callbacks at construction.
- `QTimer` can be mocked in unit tests using `unittest.mock.patch` on `PySide6.QtCore.QTimer`; no running Qt event loop required for state machine tests.
- The PTT key handler in `app.py` or `input_bar.py` is accessible for the "cancel check" — the `TranscriptPreviewWidget` instance is reachable from the key handler scope.
- `client_prefs.json` persistence is established (Story 45-4); `transcript_preview_ms` and `transcript_mode` are new keys that extend it without breaking existing keys.

## Interaction Patterns

Full PTT-to-action flow with flash-confirm:

1. Player holds PTT key. `MicRouter` opens mic stream. PTT icon shows "capturing."
2. Player speaks: "I draw my sword and step into the doorway."
3. Player releases PTT. `MicRouter` closes stream. PTT icon shows "processing."
4. `WhisperBackend.transcribe()` completes. Returns `Transcript(text="I draw my sword and step into the doorway.")`.
5. `TranscriptPreviewWidget.show_preview("I draw my sword and step into the doorway.")` is called.
6. Preview widget appears above the input bar, showing the text and a 2-second countdown.
7. Player glances, sees the transcript is correct, does nothing.
8. 2 seconds expire. `on_submit()` fires. `connection.send_action("I draw my sword and step into the doorway.")` called. Widget hides.

Cancel flow:

5b. Whisper heard "I drove my sword" (mishear).
6b. Preview widget shows "I drove my sword."
7b. Player re-presses PTT during the countdown.
8b. `on_cancel()` fires. Widget hides. `MicRouter.on_ptt_pressed()` is NOT called.
9b. Player waits, then holds PTT again to re-record.
