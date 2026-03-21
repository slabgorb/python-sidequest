"""Tests for CommandInput listening indicator and prompt dim-bright.

Story 30-7: Listening indicator and prompt dim-brighten
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from sidequest.ui.command_input import CommandInput


@pytest.fixture
def command_input():
    """Create a CommandInput widget for testing."""
    widget = CommandInput(id="test-input")
    return widget


class TestListeningIndicator:
    """CommandInput listening state provides UX feedback during voice playback."""

    def test_set_listening_exists(self, command_input):
        """CommandInput has a set_listening method."""
        assert hasattr(command_input, "set_listening")
        assert callable(command_input.set_listening)

    def test_listening_placeholder_defined(self):
        """Listening placeholder constant is defined."""
        assert CommandInput._LISTENING_PLACEHOLDER is not None
        assert len(CommandInput._LISTENING_PLACEHOLDER) > 0

    def test_processing_placeholder_distinct_from_listening(self):
        """Processing and listening placeholders are different."""
        assert CommandInput._PROCESSING_PLACEHOLDER != CommandInput._LISTENING_PLACEHOLDER

    def test_default_placeholder_distinct_from_listening(self):
        """Default and listening placeholders are different."""
        assert CommandInput._DEFAULT_PLACEHOLDER != CommandInput._LISTENING_PLACEHOLDER

    def test_set_processing_exists(self, command_input):
        """CommandInput has set_processing method (pre-existing)."""
        assert hasattr(command_input, "set_processing")

    def test_set_ready_exists(self, command_input):
        """CommandInput has set_ready method (pre-existing)."""
        assert hasattr(command_input, "set_ready")

    def test_three_state_lifecycle(self):
        """CommandInput supports three distinct states: processing, listening, ready."""
        placeholders = {
            CommandInput._PROCESSING_PLACEHOLDER,
            CommandInput._LISTENING_PLACEHOLDER,
            CommandInput._DEFAULT_PLACEHOLDER,
        }
        assert len(placeholders) == 3, (
            "All three state placeholders must be distinct"
        )
