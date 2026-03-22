"""Tests for Story 37-4: Inject known_abilities into narrator agent context.

format_character_context() should include an ABILITIES section when the
character has known_abilities, formatted as bullet points matching
progression.yaml text. Section should be absent when known_abilities is empty.

TDD RED — format_character_context() does not yet render abilities.
"""

from __future__ import annotations

import pytest

from sidequest.agents.narrator import format_character_context
from sidequest.game.character import Character


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_character(
    name: str = "Korra",
    known_abilities: list[str] | None = None,
) -> Character:
    return Character(
        name=name,
        race="Human",
        char_class="Channeler",
        level=1,
        hp=10,
        max_hp=10,
        known_abilities=known_abilities or [],
    )


# ---------------------------------------------------------------------------
# 1. ABILITIES section present when character has known_abilities
# ---------------------------------------------------------------------------


class TestAbilitiesSectionPresent:
    """format_character_context includes ABILITIES when abilities exist."""

    def test_abilities_header_present(self) -> None:
        """Output should contain '### Abilities' heading."""
        char = _make_character(known_abilities=[
            "Produce flame from breath or fist",
        ])
        output = format_character_context(char)
        assert "### Abilities" in output

    def test_abilities_within_character_markers(self) -> None:
        """ABILITIES section must be inside START/END character markers."""
        char = _make_character(known_abilities=[
            "Produce flame from breath or fist",
        ])
        output = format_character_context(char)
        start = output.index("<!-- START: character -->")
        end = output.index("<!-- END: character -->")
        abilities_pos = output.index("### Abilities")
        assert start < abilities_pos < end


# ---------------------------------------------------------------------------
# 2. ABILITIES section absent when character has no abilities
# ---------------------------------------------------------------------------


class TestAbilitiesSectionAbsent:
    """format_character_context omits ABILITIES when list is empty."""

    def test_no_abilities_no_section(self) -> None:
        """Empty known_abilities should not produce an Abilities heading."""
        char = _make_character(known_abilities=[])
        output = format_character_context(char)
        assert "### Abilities" not in output
        assert "Abilities" not in output or "known_abilities" not in output

    def test_default_character_no_section(self) -> None:
        """A default character (no abilities set) should not have Abilities section."""
        char = Character(name="Aldric")
        output = format_character_context(char)
        assert "### Abilities" not in output


# ---------------------------------------------------------------------------
# 3. Abilities rendered as bullet points
# ---------------------------------------------------------------------------


class TestAbilitiesBulletFormat:
    """Each ability should be rendered as a markdown bullet point."""

    def test_single_ability_as_bullet(self) -> None:
        char = _make_character(known_abilities=[
            "Produce flame from breath or fist",
        ])
        output = format_character_context(char)
        assert "- Produce flame from breath or fist" in output

    def test_ability_text_matches_progression_yaml(self) -> None:
        """Ability text should appear exactly as stored, not paraphrased."""
        abilities = [
            "Fire stream (sustained attack)",
            "Fire shield (defensive wall)",
            "Heat detection (sense living things through warmth)",
        ]
        char = _make_character(known_abilities=abilities)
        output = format_character_context(char)
        for ability in abilities:
            assert f"- {ability}" in output


# ---------------------------------------------------------------------------
# 4. Section appears after inventory, before end marker
# ---------------------------------------------------------------------------


class TestAbilitiesSectionOrdering:
    """ABILITIES section should appear after inventory, before END marker."""

    def test_abilities_after_inventory(self) -> None:
        """Abilities section should come after Equipment & Inventory."""
        char = _make_character(known_abilities=[
            "Produce flame from breath or fist",
        ])
        # Give the character some inventory so the section is present
        char.inventory.unstructured.append("Torch")
        output = format_character_context(char)

        inventory_pos = output.index("### Equipment & Inventory")
        abilities_pos = output.index("### Abilities")
        end_pos = output.index("<!-- END: character -->")

        assert inventory_pos < abilities_pos < end_pos

    def test_abilities_before_end_marker(self) -> None:
        """Abilities section must come before the character end marker."""
        char = _make_character(known_abilities=[
            "Produce flame from breath or fist",
        ])
        output = format_character_context(char)

        abilities_pos = output.index("### Abilities")
        end_pos = output.index("<!-- END: character -->")
        assert abilities_pos < end_pos

    def test_abilities_without_inventory(self) -> None:
        """Even without inventory, abilities should appear before END marker."""
        char = _make_character(known_abilities=[
            "Heat objects by touch",
        ])
        output = format_character_context(char)

        abilities_pos = output.index("### Abilities")
        end_pos = output.index("<!-- END: character -->")
        assert abilities_pos < end_pos


# ---------------------------------------------------------------------------
# 5. Multiple abilities listed correctly
# ---------------------------------------------------------------------------


class TestMultipleAbilities:
    """Multiple abilities should all appear as separate bullet points."""

    def test_all_abilities_listed(self) -> None:
        abilities = [
            "Produce flame from breath or fist",
            "Heat objects by touch",
            "Light sources at range",
            "Fire stream (sustained attack)",
            "Fire shield (defensive wall)",
        ]
        char = _make_character(known_abilities=abilities)
        output = format_character_context(char)

        for ability in abilities:
            assert f"- {ability}" in output

    def test_ability_count_matches(self) -> None:
        """Number of bullet lines in abilities section matches known_abilities count."""
        abilities = [
            "Produce flame from breath or fist",
            "Heat objects by touch",
            "Light sources at range",
        ]
        char = _make_character(known_abilities=abilities)
        output = format_character_context(char)

        # Extract the section between "### Abilities" and the next section/end marker
        abilities_start = output.index("### Abilities")
        abilities_end = output.index("<!-- END: character -->")
        section = output[abilities_start:abilities_end]

        bullet_lines = [line for line in section.split("\n") if line.strip().startswith("- ")]
        assert len(bullet_lines) == 3

    def test_single_ability_one_bullet(self) -> None:
        char = _make_character(known_abilities=["Heat objects by touch"])
        output = format_character_context(char)

        abilities_start = output.index("### Abilities")
        abilities_end = output.index("<!-- END: character -->")
        section = output[abilities_start:abilities_end]

        bullet_lines = [line for line in section.split("\n") if line.strip().startswith("- ")]
        assert len(bullet_lines) == 1
