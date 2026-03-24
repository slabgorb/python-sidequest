"""Tests for PySide6 action input bar.

Story 42-5: Text action input bar with submit
Updated to match QTextEdit-based _ActionInput implementation.

Acceptance criteria:
  AC1: InputBar renders with text input and submit button
  AC2: Enter key submits the action text
  AC3: Input clears after submit
  AC4: Input disabled after submit (waiting state)
  AC5: Re-enabled on narration received
  AC6: Aside field included when present, hidden by default
  AC7: Empty input not sent
"""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton, QTextEdit

pytestmark = pytest.mark.usefixtures("qapp")


# ---------------------------------------------------------------------------
# AC1: InputBar exists and has required widgets
# ---------------------------------------------------------------------------


class TestInputBarStructure:
    """InputBar widget has text input and submit button."""

    def test_input_bar_importable(self):
        from sidequest.client.input_bar import InputBar
        assert InputBar is not None

    def test_has_text_input(self):
        """InputBar has a QTextEdit-based action input."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        assert hasattr(bar, "_action_input")
        assert isinstance(bar._action_input, QTextEdit)

    def test_has_submit_button(self):
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        buttons = bar.findChildren(QPushButton)
        assert len(buttons) >= 1, "InputBar must have a submit button"

    def test_action_submitted_signal_exists(self):
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        assert hasattr(bar, "action_submitted")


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

        bar._action_input.setPlainText("I examine the door")
        bar._submit_btn.click()
        QApplication.instance().processEvents()

        assert results == ["I examine the door"]

    def test_enter_key_emits_signal(self):
        """Pressing Enter in the action input emits action_submitted."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        results = []
        bar.action_submitted.connect(lambda action, aside: results.append(action))

        bar._action_input.setPlainText("I look around")
        QTest.keyPress(bar._action_input, Qt.Key_Return)
        QApplication.instance().processEvents()

        assert results == ["I look around"]

    def test_input_clears_after_submit(self):
        """The input field is empty after submitting."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        bar._action_input.setPlainText("Attack the goblin")
        bar._submit_btn.click()
        QApplication.instance().processEvents()

        assert bar._action_input.toPlainText() == "", "Input should clear after submit"


# ---------------------------------------------------------------------------
# AC7: Empty input not sent
# ---------------------------------------------------------------------------


class TestEmptyInputGuard:
    """Empty or whitespace-only input does not submit."""

    def test_empty_input_no_signal(self):
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        results = []
        bar.action_submitted.connect(lambda action, aside: results.append(action))

        bar._action_input.setPlainText("")
        QTest.keyPress(bar._action_input, Qt.Key_Return)
        QApplication.instance().processEvents()

        assert results == [], "Empty input should not emit signal"

    def test_whitespace_only_no_signal(self):
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        results = []
        bar.action_submitted.connect(lambda action, aside: results.append(action))

        bar._action_input.setPlainText("   ")
        QTest.keyPress(bar._action_input, Qt.Key_Return)
        QApplication.instance().processEvents()

        assert results == [], "Whitespace-only input should not emit signal"


# ---------------------------------------------------------------------------
# AC4: Disabled after submit + AC5: Re-enabled on narration
# ---------------------------------------------------------------------------


class TestWaitingState:
    """Input disabled during turn resolution, re-enabled on response."""

    def test_input_disabled_after_submit(self):
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        bar._action_input.setPlainText("Cast fireball")
        bar._submit_btn.click()
        QApplication.instance().processEvents()

        assert not bar._action_input.isEnabled(), "Input should be disabled after submit"

    def test_re_enabled_after_narration(self):
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        bar._action_input.setPlainText("Wait patiently")
        bar._submit_btn.click()
        QApplication.instance().processEvents()

        assert not bar._action_input.isEnabled()

        bar.on_narration_received()
        QApplication.instance().processEvents()

        assert bar._action_input.isEnabled(), "Input should re-enable after narration"

    def test_placeholder_shows_waiting(self):
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        bar._action_input.setPlainText("Do something")
        bar._submit_btn.click()
        QApplication.instance().processEvents()

        placeholder = bar._action_input.placeholderText().lower()
        assert "waiting" in placeholder, (
            f"Expected 'waiting' in placeholder, got: '{bar._action_input.placeholderText()}'"
        )


# ---------------------------------------------------------------------------
# AC6: Aside field (Note to Narrator)
# ---------------------------------------------------------------------------


class TestAsideField:
    """Collapsible aside field for secret notes to the Narrator."""

    def test_aside_hidden_by_default(self):
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        assert not bar._aside_input.isVisible(), "Aside should be hidden by default"

    def test_aside_included_in_signal(self):
        """Submit includes aside text when aside field has content."""
        from sidequest.client.input_bar import InputBar

        bar = InputBar()
        results = []
        bar.action_submitted.connect(lambda action, aside: results.append((action, aside)))

        # Show aside manually and fill both fields
        bar._aside_input.setVisible(True)
        bar._action_input.setPlainText("I help search")
        bar._aside_input.setText("I'm palming the ruby")

        bar._submit_btn.click()
        QApplication.instance().processEvents()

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

        bar._action_input.setPlainText("Look around")
        bar._submit_btn.click()
        QApplication.instance().processEvents()

        assert len(results) == 1
        _, aside = results[0]
        assert aside is None, f"Aside should be None when empty, got: {aside!r}"
