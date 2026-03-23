"""Tests for TranscriptPreviewWidget — story 52-7.

Transcript flash-confirm UX: 2s preview with cancel before auto-send.

Acceptance criteria:
  AC1: show_preview transitions to PREVIEWING
  AC2: Auto-submit after countdown expires
  AC3: Cancel via PTT re-press
  AC4: Countdown progress updates each tick
  AC5: Configurable duration
  AC6: transcript_mode selection (tested in integration)
  AC7: Empty transcript does not show preview
  AC8: PTT cancel does not restart capture (tested via state check)
  AC9: Widget not visible during IDLE
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from sidequest.client.transcript_preview import (
    DEFAULT_PREVIEW_MS,
    TICK_INTERVAL_MS,
    PreviewState,
    TranscriptPreviewWidget,
)


# ---------------------------------------------------------------------------
# AC1: show_preview transitions to PREVIEWING
# ---------------------------------------------------------------------------


class TestShowPreview:
    """AC1: Calling show_preview sets state to PREVIEWING."""

    def test_transitions_to_previewing(self):
        widget = TranscriptPreviewWidget()
        widget.show_preview("I charge the archer")
        assert widget.state == PreviewState.PREVIEWING

    def test_text_is_set(self):
        widget = TranscriptPreviewWidget()
        widget.show_preview("I charge the archer")
        assert widget.text == "I charge the archer"

    def test_widget_becomes_visible(self):
        widget = TranscriptPreviewWidget()
        widget.show_preview("I charge")
        assert widget.is_visible() is True

    def test_no_op_if_already_previewing(self):
        widget = TranscriptPreviewWidget()
        widget.show_preview("first")
        widget.show_preview("second")
        # Should keep the first text, not overwrite
        assert widget.text == "first"


# ---------------------------------------------------------------------------
# AC2: Auto-submit after countdown
# ---------------------------------------------------------------------------


class TestAutoSubmit:
    """AC2: on_submit fires after countdown expires."""

    def test_submit_called_after_countdown(self):
        on_submit = MagicMock()
        widget = TranscriptPreviewWidget(on_submit=on_submit, preview_ms=2000)

        widget.show_preview("I tackle him off the ledge")

        # Advance past the countdown
        ticks_needed = 2000 // TICK_INTERVAL_MS
        for _ in range(ticks_needed):
            widget.tick()

        on_submit.assert_called_once_with("I tackle him off the ledge")

    def test_state_returns_to_idle(self):
        widget = TranscriptPreviewWidget(preview_ms=2000)
        widget.show_preview("test")

        for _ in range(2000 // TICK_INTERVAL_MS):
            widget.tick()

        assert widget.state == PreviewState.IDLE

    def test_widget_hidden_after_submit(self):
        widget = TranscriptPreviewWidget(preview_ms=2000)
        widget.show_preview("test")

        for _ in range(2000 // TICK_INTERVAL_MS):
            widget.tick()

        assert widget.is_visible() is False

    def test_submit_called_exactly_once(self):
        on_submit = MagicMock()
        widget = TranscriptPreviewWidget(on_submit=on_submit, preview_ms=2000)

        widget.show_preview("test")
        for _ in range(30):  # More ticks than needed
            widget.tick()

        on_submit.assert_called_once()


# ---------------------------------------------------------------------------
# AC3: Cancel via PTT re-press
# ---------------------------------------------------------------------------


class TestCancel:
    """AC3: Cancel during preview aborts submission."""

    def test_cancel_calls_on_cancel(self):
        on_cancel = MagicMock()
        on_submit = MagicMock()
        widget = TranscriptPreviewWidget(on_submit=on_submit, on_cancel=on_cancel)

        widget.show_preview("I search the barrel")
        widget.cancel()

        on_cancel.assert_called_once()
        on_submit.assert_not_called()

    def test_cancel_returns_to_idle(self):
        widget = TranscriptPreviewWidget()
        widget.show_preview("test")
        widget.cancel()
        assert widget.state == PreviewState.IDLE

    def test_cancel_hides_widget(self):
        widget = TranscriptPreviewWidget()
        widget.show_preview("test")
        widget.cancel()
        assert widget.is_visible() is False

    def test_cancel_clears_text(self):
        widget = TranscriptPreviewWidget()
        widget.show_preview("test")
        widget.cancel()
        assert widget.text == ""

    def test_cancel_noop_when_idle(self):
        on_cancel = MagicMock()
        widget = TranscriptPreviewWidget(on_cancel=on_cancel)
        widget.cancel()
        on_cancel.assert_not_called()


# ---------------------------------------------------------------------------
# AC4: Countdown visual progress
# ---------------------------------------------------------------------------


class TestCountdownProgress:
    """AC4: Progress decreases smoothly from 1.0 to 0.0."""

    def test_progress_starts_at_1(self):
        widget = TranscriptPreviewWidget(preview_ms=2000)
        widget.show_preview("test")
        assert widget.progress == 1.0

    def test_progress_at_half(self):
        widget = TranscriptPreviewWidget(preview_ms=2000)
        widget.show_preview("test")

        for _ in range(1000 // TICK_INTERVAL_MS):
            widget.tick()

        assert widget.progress == pytest.approx(0.5, abs=0.01)

    def test_progress_at_end(self):
        widget = TranscriptPreviewWidget(preview_ms=2000)
        widget.show_preview("test")

        for _ in range(2000 // TICK_INTERVAL_MS):
            widget.tick()

        # After submit, state is IDLE, progress is 0.0
        assert widget.progress == 0.0 or widget.state == PreviewState.IDLE


# ---------------------------------------------------------------------------
# AC5: Configurable duration
# ---------------------------------------------------------------------------


class TestConfigurableDuration:
    """AC5: Preview duration is configurable."""

    def test_3_second_duration(self):
        on_submit = MagicMock()
        widget = TranscriptPreviewWidget(on_submit=on_submit, preview_ms=3000)

        widget.show_preview("test")

        # At 2 seconds: should NOT have submitted yet
        for _ in range(2000 // TICK_INTERVAL_MS):
            widget.tick()
        on_submit.assert_not_called()

        # At 3 seconds: should submit
        for _ in range(1000 // TICK_INTERVAL_MS):
            widget.tick()
        on_submit.assert_called_once()

    def test_500ms_duration(self):
        on_submit = MagicMock()
        widget = TranscriptPreviewWidget(on_submit=on_submit, preview_ms=500)

        widget.show_preview("test")
        for _ in range(500 // TICK_INTERVAL_MS):
            widget.tick()

        on_submit.assert_called_once()

    def test_default_is_2000ms(self):
        assert DEFAULT_PREVIEW_MS == 2000


# ---------------------------------------------------------------------------
# AC7: Empty transcript does not show preview
# ---------------------------------------------------------------------------


class TestEmptyTranscript:
    """AC7: Empty or whitespace-only text is rejected."""

    def test_empty_string(self):
        widget = TranscriptPreviewWidget()
        widget.show_preview("")
        assert widget.state == PreviewState.IDLE

    def test_whitespace_only(self):
        widget = TranscriptPreviewWidget()
        widget.show_preview("   ")
        assert widget.state == PreviewState.IDLE

    def test_widget_stays_hidden(self):
        widget = TranscriptPreviewWidget()
        widget.show_preview("")
        assert widget.is_visible() is False


# ---------------------------------------------------------------------------
# AC8: PTT cancel does not restart capture
# ---------------------------------------------------------------------------


class TestPTTCancelGuard:
    """AC8: Cancel is detectable by checking state == PREVIEWING."""

    def test_state_is_previewing_during_countdown(self):
        """PTT handler can check widget.state == PREVIEWING to intercept."""
        widget = TranscriptPreviewWidget()
        widget.show_preview("test")
        assert widget.state == PreviewState.PREVIEWING

    def test_state_is_idle_after_cancel(self):
        widget = TranscriptPreviewWidget()
        widget.show_preview("test")
        widget.cancel()
        assert widget.state == PreviewState.IDLE


# ---------------------------------------------------------------------------
# AC9: Widget not visible during IDLE
# ---------------------------------------------------------------------------


class TestIdleVisibility:
    """AC9: Widget is hidden in IDLE state."""

    def test_initially_hidden(self):
        widget = TranscriptPreviewWidget()
        assert widget.is_visible() is False
        assert widget.state == PreviewState.IDLE

    def test_hidden_after_submit(self):
        widget = TranscriptPreviewWidget(preview_ms=100)
        widget.show_preview("test")
        widget.tick()  # 100ms — submit fires
        assert widget.is_visible() is False

    def test_hidden_after_cancel(self):
        widget = TranscriptPreviewWidget()
        widget.show_preview("test")
        widget.cancel()
        assert widget.is_visible() is False
