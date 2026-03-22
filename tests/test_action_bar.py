"""Tests for PySide6 action input bar.

Story 42-5: Text action input bar with submit
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: InputBar renders with text input and submit button
  AC2: Enter key submits the action text
  AC3: Input clears after submit
  AC4: Input disabled after submit (waiting state)
  AC5: Re-enabled on narration received
  AC6: Aside field included when present, hidden by default
  AC7: Empty input not sent
"""

import sys

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton

_qapp = QApplication.instance() or QApplication(sys.argv)


# ---------------------------------------------------------------------------
# AC1: InputBar exists and has required widgets
# ---------------------------------------------------------------------------


class TestInputBarStructure:
    """InputBar widget has text input and submit button."""

    def test_input_bar_importable(self):
        """InputBar can be imported."""
        from sidequest.client.input_bar import InputBar

        assert InputBar is not None

    def test_has_text_input(self):
        """InputBar has a QLineEdit for action text."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        line_edits = bar.findChildren(QLineEdit)
        assert len(line_edits) >= 1, "InputBar must have at least one text input"

    def test_has_submit_button(self):
        """InputBar has a submit button."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        buttons = bar.findChildren(QPushButton)
        assert len(buttons) >= 1, "InputBar must have a submit button"

    def test_action_submitted_signal_exists(self):
        """InputBar has an action_submitted signal."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        assert hasattr(bar, "action_submitted"), (
            "InputBar must have an action_submitted signal"
        )


# ---------------------------------------------------------------------------
# AC2: Enter key submits + AC3: Input clears after submit
# ---------------------------------------------------------------------------


class TestSubmitBehavior:
    """Submit via button click or Enter key."""

    def test_button_click_emits_signal(self):
        """Clicking submit emits action_submitted with the text."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        results = []
        bar.action_submitted.connect(lambda action, aside: results.append(action))

        # Type text
        line_edit = bar.findChildren(QLineEdit)[0]
        line_edit.setText("I examine the door")

        # Click submit
        buttons = bar.findChildren(QPushButton)
        submit_btn = next(b for b in buttons if b.isVisible())
        submit_btn.click()
        _qapp.processEvents()

        assert results == ["I examine the door"]

    def test_enter_key_emits_signal(self):
        """Pressing Enter in the input emits action_submitted."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        results = []
        bar.action_submitted.connect(lambda action, aside: results.append(action))

        line_edit = bar.findChildren(QLineEdit)[0]
        line_edit.setText("I look around")
        QTest.keyPress(line_edit, Qt.Key_Return)
        _qapp.processEvents()

        assert results == ["I look around"]

    def test_input_clears_after_submit(self):
        """The input field is empty after submitting."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        line_edit = bar.findChildren(QLineEdit)[0]
        line_edit.setText("Attack the goblin")

        buttons = bar.findChildren(QPushButton)
        submit_btn = next(b for b in buttons if b.isVisible())
        submit_btn.click()
        _qapp.processEvents()

        assert line_edit.text() == "", "Input should clear after submit"


# ---------------------------------------------------------------------------
# AC7: Empty input not sent
# ---------------------------------------------------------------------------


class TestEmptyInputGuard:
    """Empty or whitespace-only input does not submit."""

    def test_empty_input_no_signal(self):
        """Pressing Enter with empty input does not emit signal."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        results = []
        bar.action_submitted.connect(lambda action, aside: results.append(action))

        line_edit = bar.findChildren(QLineEdit)[0]
        line_edit.setText("")
        QTest.keyPress(line_edit, Qt.Key_Return)
        _qapp.processEvents()

        assert results == [], "Empty input should not emit signal"

    def test_whitespace_only_no_signal(self):
        """Whitespace-only input does not emit signal."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        results = []
        bar.action_submitted.connect(lambda action, aside: results.append(action))

        line_edit = bar.findChildren(QLineEdit)[0]
        line_edit.setText("   ")
        QTest.keyPress(line_edit, Qt.Key_Return)
        _qapp.processEvents()

        assert results == [], "Whitespace-only input should not emit signal"


# ---------------------------------------------------------------------------
# AC4: Disabled after submit + AC5: Re-enabled on narration
# ---------------------------------------------------------------------------


class TestWaitingState:
    """Input disabled during turn resolution, re-enabled on response."""

    def test_input_disabled_after_submit(self):
        """Input field is disabled immediately after submitting."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        line_edit = bar.findChildren(QLineEdit)[0]
        line_edit.setText("Cast fireball")

        buttons = bar.findChildren(QPushButton)
        submit_btn = next(b for b in buttons if b.isVisible())
        submit_btn.click()
        _qapp.processEvents()

        assert not line_edit.isEnabled(), "Input should be disabled after submit"

    def test_re_enabled_after_narration(self):
        """Input re-enabled when on_narration_received() is called."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        line_edit = bar.findChildren(QLineEdit)[0]
        line_edit.setText("Wait patiently")

        buttons = bar.findChildren(QPushButton)
        submit_btn = next(b for b in buttons if b.isVisible())
        submit_btn.click()
        _qapp.processEvents()

        assert not line_edit.isEnabled()

        # Simulate narration received
        bar.on_narration_received()
        _qapp.processEvents()

        assert line_edit.isEnabled(), "Input should re-enable after narration"

    def test_placeholder_shows_waiting(self):
        """Placeholder text shows 'Waiting...' while disabled."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        line_edit = bar.findChildren(QLineEdit)[0]
        line_edit.setText("Do something")

        buttons = bar.findChildren(QPushButton)
        submit_btn = next(b for b in buttons if b.isVisible())
        submit_btn.click()
        _qapp.processEvents()

        placeholder = line_edit.placeholderText().lower()
        assert "waiting" in placeholder, (
            f"Expected 'waiting' in placeholder, got: '{line_edit.placeholderText()}'"
        )


# ---------------------------------------------------------------------------
# AC6: Aside field (Note to Narrator)
# ---------------------------------------------------------------------------


class TestAsideField:
    """Collapsible aside field for secret notes to the Narrator."""

    def test_aside_hidden_by_default(self):
        """The aside input is not visible on initial render."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        line_edits = bar.findChildren(QLineEdit)
        # Should have at least 2 line edits (action + aside), aside hidden
        visible_edits = [w for w in line_edits if w.isVisible()]
        assert len(visible_edits) == 1, (
            f"Only the action input should be visible, found {len(visible_edits)}"
        )

    def test_shift_enter_shows_aside(self):
        """Shift+Enter toggles the aside field visibility."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        line_edit = bar.findChildren(QLineEdit)[0]
        QTest.keyPress(line_edit, Qt.Key_Return, Qt.ShiftModifier)
        _qapp.processEvents()

        line_edits = bar.findChildren(QLineEdit)
        visible_edits = [w for w in line_edits if w.isVisible()]
        assert len(visible_edits) == 2, (
            "Shift+Enter should reveal the aside field"
        )

    def test_aside_included_in_signal(self):
        """Submit includes aside text when aside field has content."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        results = []
        bar.action_submitted.connect(lambda action, aside: results.append((action, aside)))

        # Show aside
        action_edit = bar.findChildren(QLineEdit)[0]
        QTest.keyPress(action_edit, Qt.Key_Return, Qt.ShiftModifier)
        _qapp.processEvents()

        # Fill both fields
        action_edit.setText("I help search")
        visible_edits = [w for w in bar.findChildren(QLineEdit) if w.isVisible()]
        aside_edit = visible_edits[1]  # Second visible edit is the aside
        aside_edit.setText("I'm palming the ruby")

        buttons = bar.findChildren(QPushButton)
        submit_btn = next(b for b in buttons if b.isVisible())
        submit_btn.click()
        _qapp.processEvents()

        assert len(results) == 1
        action, aside = results[0]
        assert action == "I help search"
        assert aside == "I'm palming the ruby"

    def test_aside_none_when_empty(self):
        """Submit sends aside=None when aside field is empty or hidden."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        results = []
        bar.action_submitted.connect(lambda action, aside: results.append((action, aside)))

        line_edit = bar.findChildren(QLineEdit)[0]
        line_edit.setText("Look around")

        buttons = bar.findChildren(QPushButton)
        submit_btn = next(b for b in buttons if b.isVisible())
        submit_btn.click()
        _qapp.processEvents()

        assert len(results) == 1
        _, aside = results[0]
        assert aside is None, f"Aside should be None when empty, got: {aside!r}"

    def test_aside_clears_after_submit(self):
        """Both action and aside fields clear after submit."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        # Show aside
        action_edit = bar.findChildren(QLineEdit)[0]
        QTest.keyPress(action_edit, Qt.Key_Return, Qt.ShiftModifier)
        _qapp.processEvents()

        action_edit.setText("Attack")
        visible_edits = [w for w in bar.findChildren(QLineEdit) if w.isVisible()]
        aside_edit = visible_edits[1]
        aside_edit.setText("Secretly flee")

        buttons = bar.findChildren(QPushButton)
        submit_btn = next(b for b in buttons if b.isVisible())
        submit_btn.click()
        _qapp.processEvents()

        assert action_edit.text() == "", "Action should clear after submit"
        assert aside_edit.text() == "", "Aside should clear after submit"


# ---------------------------------------------------------------------------
# Escape key clears input
# ---------------------------------------------------------------------------


class TestEscapeKey:
    """Escape key clears both input fields."""

    def test_escape_clears_action(self):
        """Pressing Escape clears the action input."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        line_edit = bar.findChildren(QLineEdit)[0]
        line_edit.setText("Some text")
        QTest.keyPress(line_edit, Qt.Key_Escape)
        _qapp.processEvents()

        assert line_edit.text() == "", "Escape should clear the action input"
