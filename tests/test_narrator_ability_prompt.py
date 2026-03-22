"""Tests for Story 37-9: Narrator ability-aware failure narration.

The narrator system prompt should include instructions for handling ability
failures in-fiction when the character has known_abilities. When
known_abilities is empty, these instructions should be absent.
"""

from __future__ import annotations

from sidequest.agents.narrator import format_ability_failure_instructions


# ---------------------------------------------------------------------------
# 1. Instructions present when known_abilities is non-empty
# ---------------------------------------------------------------------------


class TestAbilityFailureInstructionsPresent:
    """Ability-failure narration instructions appear when abilities exist."""

    def test_instructions_present_with_abilities(self) -> None:
        """Output should contain ability-failure guidance when abilities provided."""
        output = format_ability_failure_instructions(["Produce flame from breath or fist"])
        assert output != ""
        assert "ABILITY" in output.upper() or "ability" in output.lower()

    def test_in_fiction_failure_instruction(self) -> None:
        """Prompt must instruct narrator to narrate failures in-fiction."""
        output = format_ability_failure_instructions(["Fire stream"])
        # Should mention narrating failures in-fiction, not as system errors
        assert "in-fiction" in output.lower() or "narrate" in output.lower()

    def test_no_system_error_language_instruction(self) -> None:
        """Prompt must instruct narrator to never use system-error language."""
        output = format_ability_failure_instructions(["Fire stream"])
        lower = output.lower()
        assert "system" in lower or "error" in lower or "break character" in lower

    def test_rule_of_cool_instruction(self) -> None:
        """Prompt must include Rule-of-Cool / degraded success guidance."""
        output = format_ability_failure_instructions(["Fire stream", "Heat detection"])
        lower = output.lower()
        assert "degraded" in lower or "near-miss" in lower or "rule" in lower

    def test_references_ability_list(self) -> None:
        """Prompt should reference the known_abilities / Abilities list."""
        output = format_ability_failure_instructions(["Produce flame"])
        lower = output.lower()
        assert "abilities" in lower


# ---------------------------------------------------------------------------
# 2. Instructions absent when known_abilities is empty
# ---------------------------------------------------------------------------


class TestAbilityFailureInstructionsAbsent:
    """No ability-failure instructions when abilities list is empty."""

    def test_empty_abilities_returns_empty(self) -> None:
        """Empty known_abilities should produce no instructions."""
        output = format_ability_failure_instructions([])
        assert output == ""

    def test_none_treated_as_empty(self) -> None:
        """None should be handled gracefully, returning empty string."""
        output = format_ability_failure_instructions(None)
        assert output == ""


# ---------------------------------------------------------------------------
# 3. Instructions reference the ability list
# ---------------------------------------------------------------------------


class TestAbilityListReference:
    """The instructions should mention checking against the abilities list."""

    def test_mentions_checking_abilities(self) -> None:
        """Instructions should tell the narrator to check what the character can do."""
        output = format_ability_failure_instructions(["Fire stream"])
        lower = output.lower()
        # Should reference the abilities section or known abilities
        assert "abilities" in lower

    def test_multiple_abilities_still_produces_instructions(self) -> None:
        """Multiple abilities should still produce the instruction block."""
        abilities = [
            "Fire stream (sustained attack)",
            "Fire shield (defensive wall)",
            "Heat detection (sense living things through warmth)",
        ]
        output = format_ability_failure_instructions(abilities)
        assert output != ""
        assert "ABILITY" in output.upper() or "ability" in output.lower()
