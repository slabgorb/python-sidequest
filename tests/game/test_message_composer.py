"""Tests for MessageComposer — format party actions into [PARTY ACTIONS] prompt block.

Story 10-2: MessageComposer — format party actions into [PARTY ACTIONS] prompt block
RED phase — these tests define the MessageComposer that transforms individual player
actions (collected by TurnManager) into a structured prompt block for the Narrator.

Architecture (from TurnManager pattern):
  - Pure function or simple class, no side effects
  - Input: dict[str, str] mapping player_name → action_text
  - Output: str containing [PARTY ACTIONS] block

Acceptance criteria covered:
  AC1: MessageComposer accepts a dict of player_name → action_text
  AC2: Formats actions into a [PARTY ACTIONS] block with each player on a separate line
  AC3: Handles empty actions dict gracefully
  AC4: Preserves player names and action text without modification
  AC5: Output is a string suitable for embedding in orchestrator prompts
"""

import pytest

from sidequest.game.message_composer import MessageComposer


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SINGLE_ACTION = {"Aldric": "cast fireball at goblin"}

TWO_ACTIONS = {
    "Aldric": "cast fireball at goblin",
    "Brynn": "dodge behind rock",
}

THREE_ACTIONS = {
    "Aldric": "cast fireball at goblin",
    "Brynn": "dodge behind rock",
    "Cass": "heal Aldric with laying on hands",
}


# ---------------------------------------------------------------------------
# AC1: Accepts a dict of player_name → action_text
# ---------------------------------------------------------------------------


class TestAcceptsActionDict:
    """MessageComposer.compose() accepts a dict of player_name → action_text."""

    def test_accepts_single_player_action(self):
        composer = MessageComposer()
        result = composer.compose(SINGLE_ACTION)
        assert isinstance(result, str)

    def test_accepts_multiple_player_actions(self):
        composer = MessageComposer()
        result = composer.compose(THREE_ACTIONS)
        assert isinstance(result, str)

    def test_accepts_empty_dict(self):
        composer = MessageComposer()
        # Should not raise — AC3 says handle gracefully
        composer.compose({})


# ---------------------------------------------------------------------------
# AC2: Formats into [PARTY ACTIONS] block with separate lines
# ---------------------------------------------------------------------------


class TestPartyActionsFormat:
    """Output contains [PARTY ACTIONS] header and each player on a separate line."""

    def test_output_contains_party_actions_header(self):
        composer = MessageComposer()
        result = composer.compose(SINGLE_ACTION)
        assert "[PARTY ACTIONS]" in result

    def test_single_player_on_own_line(self):
        composer = MessageComposer()
        result = composer.compose(SINGLE_ACTION)
        lines = result.strip().splitlines()
        # At least header + one action line
        assert len(lines) >= 2

    def test_each_player_on_separate_line(self):
        composer = MessageComposer()
        result = composer.compose(THREE_ACTIONS)
        lines = result.strip().splitlines()
        # Header + 3 action lines minimum
        assert len(lines) >= 4

    def test_two_players_produce_two_action_lines(self):
        composer = MessageComposer()
        result = composer.compose(TWO_ACTIONS)
        # Count lines that contain player names (not the header)
        action_lines = [
            line
            for line in result.strip().splitlines()
            if line.strip() and "[PARTY ACTIONS]" not in line
        ]
        assert len(action_lines) == 2

    def test_three_players_produce_three_action_lines(self):
        composer = MessageComposer()
        result = composer.compose(THREE_ACTIONS)
        action_lines = [
            line
            for line in result.strip().splitlines()
            if line.strip() and "[PARTY ACTIONS]" not in line
        ]
        assert len(action_lines) == 3


# ---------------------------------------------------------------------------
# AC3: Handles empty actions dict gracefully
# ---------------------------------------------------------------------------


class TestEmptyActions:
    """Empty actions dict returns an empty or minimal block, not an error."""

    def test_empty_dict_returns_string(self):
        composer = MessageComposer()
        result = composer.compose({})
        assert isinstance(result, str)

    def test_empty_dict_still_has_header(self):
        """Even an empty party block should include the header for prompt structure."""
        composer = MessageComposer()
        result = composer.compose({})
        assert "[PARTY ACTIONS]" in result

    def test_empty_dict_has_no_action_lines(self):
        composer = MessageComposer()
        result = composer.compose({})
        action_lines = [
            line
            for line in result.strip().splitlines()
            if line.strip() and "[PARTY ACTIONS]" not in line
        ]
        assert len(action_lines) == 0


# ---------------------------------------------------------------------------
# AC4: Preserves player names and action text without modification
# ---------------------------------------------------------------------------


class TestPreservesContent:
    """Player names and action text appear verbatim in the output."""

    def test_player_name_appears_in_output(self):
        composer = MessageComposer()
        result = composer.compose(SINGLE_ACTION)
        assert "Aldric" in result

    def test_action_text_appears_in_output(self):
        composer = MessageComposer()
        result = composer.compose(SINGLE_ACTION)
        assert "cast fireball at goblin" in result

    def test_all_player_names_appear(self):
        composer = MessageComposer()
        result = composer.compose(THREE_ACTIONS)
        assert "Aldric" in result
        assert "Brynn" in result
        assert "Cass" in result

    def test_all_action_texts_appear(self):
        composer = MessageComposer()
        result = composer.compose(THREE_ACTIONS)
        assert "cast fireball at goblin" in result
        assert "dodge behind rock" in result
        assert "heal Aldric with laying on hands" in result

    def test_preserves_special_characters_in_action(self):
        composer = MessageComposer()
        actions = {"O'Brien": 'shout "For glory!" and charge'}
        result = composer.compose(actions)
        assert "O'Brien" in result
        assert 'shout "For glory!" and charge' in result

    def test_preserves_unicode_in_names(self):
        composer = MessageComposer()
        actions = {"Björk": "sing a haunting melody"}
        result = composer.compose(actions)
        assert "Björk" in result
        assert "sing a haunting melody" in result

    def test_preserves_long_action_text(self):
        long_action = "carefully pick the lock on the ancient chest while keeping watch for traps and listening for approaching guards"
        composer = MessageComposer()
        result = composer.compose({"Rogue": long_action})
        assert long_action in result


# ---------------------------------------------------------------------------
# AC5: Output suitable for embedding in orchestrator prompts
# ---------------------------------------------------------------------------


class TestPromptEmbedding:
    """Output is a clean string block that can be spliced into larger prompts."""

    def test_output_is_str(self):
        composer = MessageComposer()
        result = composer.compose(THREE_ACTIONS)
        assert isinstance(result, str)

    def test_output_not_empty_for_nonempty_input(self):
        composer = MessageComposer()
        result = composer.compose(SINGLE_ACTION)
        assert len(result.strip()) > 0

    def test_output_starts_with_party_actions_tag(self):
        """The block should start with the tag for clean prompt embedding."""
        composer = MessageComposer()
        result = composer.compose(SINGLE_ACTION)
        assert result.strip().startswith("[PARTY ACTIONS]")

    def test_no_trailing_whitespace_noise(self):
        """Output should not have excessive trailing whitespace."""
        composer = MessageComposer()
        result = composer.compose(SINGLE_ACTION)
        # Each line should not have trailing spaces
        for line in result.splitlines():
            if line.strip():  # skip blank lines
                assert line == line.rstrip(), f"Trailing whitespace on: {line!r}"

    def test_consistent_output_for_same_input(self):
        """Same input should produce identical output (deterministic)."""
        composer = MessageComposer()
        result1 = composer.compose(TWO_ACTIONS)
        result2 = composer.compose(TWO_ACTIONS)
        assert result1 == result2


# ---------------------------------------------------------------------------
# Edge cases — paranoid coverage
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_single_player_party(self):
        composer = MessageComposer()
        result = composer.compose({"Solo": "explore the dungeon alone"})
        assert "Solo" in result
        assert "explore the dungeon alone" in result

    def test_large_party(self):
        """Six players — stress test for formatting."""
        actions = {f"Player{i}": f"action {i}" for i in range(1, 7)}
        composer = MessageComposer()
        result = composer.compose(actions)
        action_lines = [
            line
            for line in result.strip().splitlines()
            if line.strip() and "[PARTY ACTIONS]" not in line
        ]
        assert len(action_lines) == 6

    def test_multiword_player_names(self):
        composer = MessageComposer()
        actions = {"Sir Reginald Von Huffington III": "tip his hat"}
        result = composer.compose(actions)
        assert "Sir Reginald Von Huffington III" in result

    def test_action_with_newline_is_handled(self):
        """Actions with embedded newlines shouldn't break the line structure."""
        composer = MessageComposer()
        actions = {"Trickster": "say hello\nand goodbye"}
        result = composer.compose(actions)
        # The player name should still appear
        assert "Trickster" in result
        # The block should still have the header
        assert "[PARTY ACTIONS]" in result

    def test_whitespace_only_action_name(self):
        """Whitespace-only keys should be handled (edge case)."""
        composer = MessageComposer()
        # This is a degenerate case — we just want no crash
        actions = {"  ": "do something"}
        result = composer.compose(actions)
        assert isinstance(result, str)
