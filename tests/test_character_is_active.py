"""Tests for Story 32-7: Character.is_active property.

The PRD references `c.is_active` for filtering dead combatants, but
the Character model has no such property. These tests verify that
`is_active` returns True when alive (hp > 0) and False when dead (hp <= 0).

TDD RED — tests should fail until the property is implemented.
"""

from __future__ import annotations

import pytest

from sidequest.game.character import Character


class TestCharacterIsActive:
    """Character.is_active property tests."""

    def test_alive_character_is_active(self) -> None:
        """A character with hp > 0 should be active."""
        c = Character(name="Aldric", hp=10, max_hp=10)
        assert c.is_active is True

    def test_dead_character_is_not_active(self) -> None:
        """A character with hp == 0 should not be active."""
        c = Character(name="Aldric", hp=0, max_hp=10)
        assert c.is_active is False

    def test_negative_hp_is_not_active(self) -> None:
        """A character with hp < 0 should not be active."""
        c = Character(name="Aldric", hp=-3, max_hp=10)
        assert c.is_active is False

    def test_no_hp_tracking_is_active(self) -> None:
        """A character with hp=0 and max_hp=0 (no HP tracking) should be active."""
        c = Character(name="Aldric", hp=0, max_hp=0)
        assert c.is_active is True

    def test_full_health_is_active(self) -> None:
        """A character at full health should be active."""
        c = Character(name="Aldric", hp=20, max_hp=20)
        assert c.is_active is True

    def test_barely_alive_is_active(self) -> None:
        """A character with exactly 1 hp should be active."""
        c = Character(name="Aldric", hp=1, max_hp=20)
        assert c.is_active is True
