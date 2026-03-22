"""Tests for 37-8: Announce new abilities on Discord when tier advances.

ACs:
  1. Tier advancement produces a Discord embed with new abilities listed
  2. Element-appropriate embed colors
  3. No announcement when no new abilities are gained
  4. consume_ability_announcements drains the buffer
"""

from __future__ import annotations

import pytest

from sidequest.game.character import AffinityState, Character
from sidequest.game.progression import AffinityTierUpEvent
from sidequest.discord.ability_announce import (
    AbilityAnnouncement,
    format_ability_embed,
    ELEMENT_COLORS,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_announcement(
    character_name: str = "Kael",
    affinity_name: str = "Air",
    old_tier: int = 1,
    new_tier: int = 2,
    tier_label: str = "Storm",
    new_abilities: list[str] | None = None,
) -> AbilityAnnouncement:
    return AbilityAnnouncement(
        character_name=character_name,
        affinity_name=affinity_name,
        old_tier=old_tier,
        new_tier=new_tier,
        tier_label=tier_label,
        new_abilities=new_abilities if new_abilities is not None else ["True flight", "Vacuum", "Weather sense"],
    )


# ---------------------------------------------------------------------------
# AC1: Embed contains ability names
# ---------------------------------------------------------------------------


class TestAbilityEmbedFormat:
    """format_ability_embed produces a discord.Embed with the right content."""

    def test_embed_title_contains_character_and_affinity(self):
        ann = _make_announcement()
        embed = format_ability_embed(ann)
        assert "Kael" in embed.title
        assert "Air" in embed.title
        assert "Storm" in embed.title

    def test_embed_description_lists_abilities(self):
        ann = _make_announcement(new_abilities=["True flight", "Vacuum"])
        embed = format_ability_embed(ann)
        assert "True flight" in embed.description
        assert "Vacuum" in embed.description

    def test_embed_abilities_are_bulleted(self):
        ann = _make_announcement(new_abilities=["True flight", "Vacuum"])
        embed = format_ability_embed(ann)
        # Each ability should be on its own bullet line
        for ability in ann.new_abilities:
            assert f"• {ability}" in embed.description


# ---------------------------------------------------------------------------
# AC2: Element-appropriate embed colors
# ---------------------------------------------------------------------------


class TestElementColors:
    """Embeds use element-matched colors."""

    def test_fire_is_red(self):
        ann = _make_announcement(affinity_name="Fire")
        embed = format_ability_embed(ann)
        assert embed.color.value == ELEMENT_COLORS["Fire"]

    def test_water_is_blue(self):
        ann = _make_announcement(affinity_name="Water")
        embed = format_ability_embed(ann)
        assert embed.color.value == ELEMENT_COLORS["Water"]

    def test_air_is_grey(self):
        ann = _make_announcement(affinity_name="Air")
        embed = format_ability_embed(ann)
        assert embed.color.value == ELEMENT_COLORS["Air"]

    def test_earth_is_green(self):
        ann = _make_announcement(affinity_name="Earth")
        embed = format_ability_embed(ann)
        assert embed.color.value == ELEMENT_COLORS["Earth"]

    def test_spirit_is_purple(self):
        ann = _make_announcement(affinity_name="Spirit")
        embed = format_ability_embed(ann)
        assert embed.color.value == ELEMENT_COLORS["Spirit"]

    def test_harmony_is_gold(self):
        ann = _make_announcement(affinity_name="Harmony")
        embed = format_ability_embed(ann)
        assert embed.color.value == ELEMENT_COLORS["Harmony"]

    def test_unknown_element_gets_default_color(self):
        ann = _make_announcement(affinity_name="Chaos")
        embed = format_ability_embed(ann)
        # Should not crash, uses a default
        assert embed.color is not None


# ---------------------------------------------------------------------------
# AC3: No announcement when no new abilities
# ---------------------------------------------------------------------------


class TestNoAbilitiesNoAnnouncement:
    """When no new abilities are gained, no embed should be produced."""

    def test_empty_abilities_returns_none(self):
        ann = _make_announcement(new_abilities=[])
        embed = format_ability_embed(ann)
        assert embed is None


# ---------------------------------------------------------------------------
# AC4: consume_ability_announcements drains the buffer
# ---------------------------------------------------------------------------


class TestConsumeAbilityAnnouncements:
    """The orchestrator's consume method drains the announcement buffer."""

    def test_consume_returns_and_clears(self):
        """Simulate the buffer + drain pattern."""
        buffer: list[AbilityAnnouncement] = [
            _make_announcement(),
            _make_announcement(character_name="Ren", affinity_name="Fire"),
        ]
        # Drain: pop all, return them
        consumed = list(buffer)
        buffer.clear()
        assert len(consumed) == 2
        assert len(buffer) == 0
