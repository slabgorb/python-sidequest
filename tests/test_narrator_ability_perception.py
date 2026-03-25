"""Tests for Story 62-2: format_ability_perception() replaces bare bullet list.

When a character has rich ability definitions (AbilityDefinition with experience
and limits fields), format_ability_perception() should produce a CHARACTER
PERCEPTION block that treats abilities as sensory lenses. When abilities are
plain strings (old format), it should fall back to the existing bullet list.

TDD RED — format_ability_perception() does not yet exist.
"""

from __future__ import annotations

import pytest

from sidequest.agents.narrator import (
    NARRATOR_SYSTEM_PROMPT,
    format_ability_perception,
    format_character_context,
)
from sidequest.game.character import Character
from sidequest.genre.models import AbilityDefinition


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _rich_ability(
    name: str = "Root Bond",
    experience: str = "Feels root networks like heat — proximity, intensity, direction.",
    limits: str = "Overwhelming networks become noise. Pushing through causes nosebleeds.",
) -> AbilityDefinition:
    return AbilityDefinition(name=name, experience=experience, limits=limits)


def _make_character(
    name: str = "Kael",
    known_abilities: list[str] | None = None,
    known_ability_details: list[AbilityDefinition] | None = None,
) -> Character:
    char = Character(
        name=name,
        race="Human",
        char_class="Warden",
        level=3,
        hp=12,
        max_hp=12,
        known_abilities=known_abilities or [],
    )
    if known_ability_details is not None:
        char.known_ability_details = known_ability_details
    return char


# ---------------------------------------------------------------------------
# 1. CHARACTER PERCEPTION block produced for rich abilities
# ---------------------------------------------------------------------------


class TestRichAbilityPerceptionBlock:
    """format_ability_perception produces CHARACTER PERCEPTION block for rich abilities."""

    def test_perception_heading_present(self) -> None:
        """Output should contain 'Character Perception' heading."""
        char = _make_character(
            known_ability_details=[_rich_ability()],
        )
        output = format_ability_perception(char)
        assert "Character Perception" in output

    def test_ability_driven_subheading(self) -> None:
        """Heading should indicate abilities drive perception."""
        char = _make_character(
            known_ability_details=[_rich_ability()],
        )
        output = format_ability_perception(char)
        assert "ability-driven" in output.lower() or "ability" in output.lower()

    def test_ability_name_labeled(self) -> None:
        """Each ability should be labeled with 'ABILITY: <name>'."""
        char = _make_character(
            known_ability_details=[_rich_ability(name="Root Bond")],
        )
        output = format_ability_perception(char)
        assert "ABILITY: Root Bond" in output

    def test_experience_description_present(self) -> None:
        """The experience description should appear after the ability name."""
        experience = "Feels root networks like heat — proximity, intensity, direction."
        char = _make_character(
            known_ability_details=[_rich_ability(experience=experience)],
        )
        output = format_ability_perception(char)
        assert experience in output

    def test_limits_labeled_and_present(self) -> None:
        """Limits should be labeled with 'LIMITS:' prefix."""
        limits = "Overwhelming networks become noise. Pushing through causes nosebleeds."
        char = _make_character(
            known_ability_details=[_rich_ability(limits=limits)],
        )
        output = format_ability_perception(char)
        assert "LIMITS:" in output
        assert limits in output

    def test_multiple_rich_abilities(self) -> None:
        """Multiple rich abilities should each appear with name, experience, limits."""
        abilities = [
            _rich_ability(
                name="Root Bond",
                experience="Skin prickles near root networks.",
                limits="Overwhelming networks become noise.",
            ),
            _rich_ability(
                name="Scrap Sense",
                experience="Metallic taste at the back of the tongue near pre-war tech.",
                limits="Range about 30 feet. Radiation creates false positives.",
            ),
        ]
        char = _make_character(known_ability_details=abilities)
        output = format_ability_perception(char)
        assert "ABILITY: Root Bond" in output
        assert "ABILITY: Scrap Sense" in output
        assert "Metallic taste" in output
        assert "Radiation creates false positives" in output

    def test_preamble_describes_sensory_shaping(self) -> None:
        """Block preamble should explain that abilities shape perception."""
        char = _make_character(
            known_ability_details=[_rich_ability()],
        )
        output = format_ability_perception(char)
        lower = output.lower()
        assert "perceive" in lower or "perception" in lower or "sense" in lower


# ---------------------------------------------------------------------------
# 2. Fallback to bullet list for plain-string abilities
# ---------------------------------------------------------------------------


class TestFallbackToBulletList:
    """Plain-string abilities (no rich details) fall back to bullet list."""

    def test_plain_strings_produce_bullet_list(self) -> None:
        """Character with only plain string abilities gets bullet list format."""
        char = _make_character(
            known_abilities=["Shield Bash", "Riposte"],
        )
        output = format_ability_perception(char)
        assert "- Shield Bash" in output
        assert "- Riposte" in output

    def test_plain_strings_no_perception_heading(self) -> None:
        """Plain-string abilities should NOT produce CHARACTER PERCEPTION block."""
        char = _make_character(
            known_abilities=["Shield Bash", "Riposte"],
        )
        output = format_ability_perception(char)
        assert "Character Perception" not in output

    def test_plain_strings_no_ability_label(self) -> None:
        """Plain-string abilities should NOT use 'ABILITY:' prefix."""
        char = _make_character(
            known_abilities=["Shield Bash"],
        )
        output = format_ability_perception(char)
        assert "ABILITY:" not in output

    def test_empty_abilities_returns_empty(self) -> None:
        """No abilities at all should return empty string."""
        char = _make_character(known_abilities=[], known_ability_details=None)
        output = format_ability_perception(char)
        assert output == ""

    def test_no_details_field_returns_bullets(self) -> None:
        """Character with known_abilities but no known_ability_details gets bullets."""
        char = _make_character(
            known_abilities=["Fire Stream", "Heat Detection"],
        )
        # Ensure no details field is set
        output = format_ability_perception(char)
        assert "- Fire Stream" in output
        assert "- Heat Detection" in output


# ---------------------------------------------------------------------------
# 3. Rich abilities with missing experience/limits
# ---------------------------------------------------------------------------


class TestPartialRichAbilities:
    """AbilityDefinition with empty experience or limits should degrade gracefully."""

    def test_empty_experience_still_labels_ability(self) -> None:
        """Ability name still appears even if experience is empty."""
        char = _make_character(
            known_ability_details=[_rich_ability(name="Shield Bash", experience="", limits="")],
        )
        output = format_ability_perception(char)
        assert "ABILITY: Shield Bash" in output

    def test_empty_limits_omits_limits_line(self) -> None:
        """No LIMITS line when limits is empty."""
        char = _make_character(
            known_ability_details=[
                _rich_ability(name="Shield Bash", experience="Impact reverberates through the arm.", limits=""),
            ],
        )
        output = format_ability_perception(char)
        assert "LIMITS:" not in output

    def test_empty_experience_and_limits_falls_back_to_name_only(self) -> None:
        """AbilityDefinition with no experience or limits should still show ability name."""
        char = _make_character(
            known_ability_details=[_rich_ability(name="Shield Bash", experience="", limits="")],
        )
        output = format_ability_perception(char)
        assert "Shield Bash" in output


# ---------------------------------------------------------------------------
# 4. Integration into format_character_context
# ---------------------------------------------------------------------------


class TestIntegrationInCharacterContext:
    """format_character_context uses format_ability_perception instead of bare bullets."""

    def test_rich_abilities_produce_perception_block(self) -> None:
        """Character context should contain CHARACTER PERCEPTION for rich abilities."""
        char = _make_character(
            known_ability_details=[_rich_ability(name="Root Bond")],
        )
        output = format_character_context(char)
        assert "Character Perception" in output
        assert "ABILITY: Root Bond" in output

    def test_rich_abilities_no_bare_bullet_list(self) -> None:
        """When rich abilities exist, the old '### Abilities' bullet list should NOT appear."""
        char = _make_character(
            known_abilities=["Root Bond"],
            known_ability_details=[_rich_ability(name="Root Bond")],
        )
        output = format_character_context(char)
        # Should use perception block, not plain bullet list heading
        assert "### Abilities\n- Root Bond" not in output

    def test_plain_abilities_still_use_bullet_list(self) -> None:
        """Plain string abilities still produce the old '### Abilities' bullet format."""
        char = _make_character(
            known_abilities=["Shield Bash", "Riposte"],
        )
        output = format_character_context(char)
        assert "### Abilities" in output
        assert "- Shield Bash" in output

    def test_perception_block_within_character_markers(self) -> None:
        """Perception block must be inside START/END character markers."""
        char = _make_character(
            known_ability_details=[_rich_ability()],
        )
        output = format_character_context(char)
        start = output.index("<!-- START: character -->")
        end = output.index("<!-- END: character -->")
        perception_pos = output.index("Character Perception")
        assert start < perception_pos < end

    def test_ability_failure_instructions_still_separate(self) -> None:
        """format_ability_failure_instructions should still work independently."""
        from sidequest.agents.narrator import format_ability_failure_instructions

        output = format_ability_failure_instructions(["Root Bond"])
        assert output != ""
        assert "ABILITY FAILURE" in output.upper()


# ---------------------------------------------------------------------------
# 5. Narrator system prompt includes CHARACTER PERCEPTION instruction
# ---------------------------------------------------------------------------


class TestNarratorPromptPerceptionInstruction:
    """NARRATOR_SYSTEM_PROMPT should include CHARACTER PERCEPTION guidance."""

    def test_character_perception_instruction_present(self) -> None:
        """Narrator prompt must contain CHARACTER PERCEPTION instruction."""
        assert "CHARACTER PERCEPTION" in NARRATOR_SYSTEM_PROMPT

    def test_involuntary_perception_language(self) -> None:
        """Instruction must emphasize involuntary/automatic perception."""
        lower = NARRATOR_SYSTEM_PROMPT.lower()
        assert "involuntary" in lower or "without trying" in lower

    def test_natural_description_not_system_language(self) -> None:
        """Instruction must say describe naturally, not as system activation."""
        lower = NARRATOR_SYSTEM_PROMPT.lower()
        assert "naturally" in lower or "natural" in lower

    def test_no_activation_framing(self) -> None:
        """Instruction should say character doesn't 'activate' abilities."""
        # The spec says: doesn't think "my Root Bond ability is detecting roots"
        # but instead "my skin is prickling again"
        lower = NARRATOR_SYSTEM_PROMPT.lower()
        assert "activate" in lower or "doesn't activate" in lower or "not activate" in lower


# ---------------------------------------------------------------------------
# 6. Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases: empty details list, mixed abilities, special characters."""

    def test_empty_details_list_with_plain_abilities(self) -> None:
        """Empty known_ability_details list with plain abilities falls back to bullets."""
        char = _make_character(
            known_abilities=["Shield Bash"],
            known_ability_details=[],
        )
        output = format_ability_perception(char)
        assert "- Shield Bash" in output
        assert "Character Perception" not in output

    def test_ability_name_with_special_characters(self) -> None:
        """Ability names with special chars (parens, dashes) render correctly."""
        char = _make_character(
            known_ability_details=[
                _rich_ability(
                    name="Fire Stream (sustained)",
                    experience="Heat pours from fingertips in a continuous arc.",
                    limits="Drains stamina quickly — 30 seconds max.",
                ),
            ],
        )
        output = format_ability_perception(char)
        assert "ABILITY: Fire Stream (sustained)" in output

    def test_no_abilities_at_all(self) -> None:
        """Character with no abilities of any kind returns empty string."""
        char = _make_character(known_abilities=[], known_ability_details=[])
        output = format_ability_perception(char)
        assert output == ""
