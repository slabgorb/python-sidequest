"""Tests for wealth_descriptor — story 24-8.

Acceptance criteria:
  AC1: WealthTier model exists and loads from YAML (via ProgressionConfig)
  AC2: wealth_descriptor returns correct label for each tier boundary
  AC3: Character.wealth_descriptor delegates correctly
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.item import Inventory
from sidequest.game.progression import wealth_descriptor
from sidequest.genre.models import GenrePack, ProgressionConfig, WealthTier


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_pack(tiers: list[WealthTier] | None = None) -> GenrePack:
    """Build a minimal GenrePack with the given wealth tiers."""
    progression = ProgressionConfig(wealth_tiers=tiers or []) if tiers is not None else None

    raw: dict = {
        "meta": {"name": "test", "version": "0.1", "description": "test"},
        "lore": {"world_name": "TestWorld"},
        "rules": {},
        "prompts": {},
    }
    pack = GenrePack(**raw)
    pack.progression = progression
    return pack


def _low_fantasy_tiers() -> list[WealthTier]:
    return [
        WealthTier(max_gold=0, label="destitute"),
        WealthTier(max_gold=10, label="poor"),
        WealthTier(max_gold=50, label="modest"),
        WealthTier(max_gold=200, label="comfortable"),
        WealthTier(max_gold=1000, label="wealthy"),
        WealthTier(max_gold=5000, label="rich"),
        WealthTier(max_gold=None, label="noble"),
    ]


def _pack_with_low_fantasy_tiers() -> GenrePack:
    return _make_pack(_low_fantasy_tiers())


# ---------------------------------------------------------------------------
# AC1: WealthTier model
# ---------------------------------------------------------------------------


class TestWealthTierModel:
    def test_basic_construction(self):
        tier = WealthTier(max_gold=100, label="comfortable")
        assert tier.max_gold == 100
        assert tier.label == "comfortable"

    def test_none_max_gold_is_valid(self):
        tier = WealthTier(max_gold=None, label="noble")
        assert tier.max_gold is None
        assert tier.label == "noble"

    def test_progression_config_holds_wealth_tiers(self):
        cfg = ProgressionConfig(wealth_tiers=_low_fantasy_tiers())
        assert len(cfg.wealth_tiers) == 7
        assert cfg.wealth_tiers[0].label == "destitute"
        assert cfg.wealth_tiers[-1].label == "noble"


# ---------------------------------------------------------------------------
# AC2: wealth_descriptor — correct labels at tier boundaries
# ---------------------------------------------------------------------------


class TestWealthDescriptorBoundaries:
    def setup_method(self):
        self.pack = _pack_with_low_fantasy_tiers()

    def test_gold_0_is_destitute(self):
        assert wealth_descriptor(0, self.pack) == "destitute"

    def test_gold_1_is_poor(self):
        assert wealth_descriptor(1, self.pack) == "poor"

    def test_gold_10_is_poor(self):
        assert wealth_descriptor(10, self.pack) == "poor"

    def test_gold_11_is_modest(self):
        assert wealth_descriptor(11, self.pack) == "modest"

    def test_gold_50_is_modest(self):
        assert wealth_descriptor(50, self.pack) == "modest"

    def test_gold_51_is_comfortable(self):
        assert wealth_descriptor(51, self.pack) == "comfortable"

    def test_gold_200_is_comfortable(self):
        assert wealth_descriptor(200, self.pack) == "comfortable"

    def test_gold_201_is_wealthy(self):
        assert wealth_descriptor(201, self.pack) == "wealthy"

    def test_gold_1000_is_wealthy(self):
        assert wealth_descriptor(1000, self.pack) == "wealthy"

    def test_gold_1001_is_rich(self):
        assert wealth_descriptor(1001, self.pack) == "rich"

    def test_gold_5000_is_rich(self):
        assert wealth_descriptor(5000, self.pack) == "rich"

    def test_gold_5001_is_noble(self):
        assert wealth_descriptor(5001, self.pack) == "noble"

    def test_gold_10000_is_noble(self):
        assert wealth_descriptor(10000, self.pack) == "noble"

    def test_gold_large_is_noble(self):
        assert wealth_descriptor(999999, self.pack) == "noble"


# ---------------------------------------------------------------------------
# AC2: edge cases — fallback / missing config
# ---------------------------------------------------------------------------


class TestWealthDescriptorEdgeCases:
    def test_none_progression_returns_unknown(self):
        raw: dict = {
            "meta": {"name": "test", "version": "0.1", "description": "test"},
            "lore": {"world_name": "TestWorld"},
            "rules": {},
            "prompts": {},
        }
        pack = GenrePack(**raw)
        assert pack.progression is None
        assert wealth_descriptor(100, pack) == "unknown"

    def test_empty_wealth_tiers_returns_unknown(self):
        pack = _make_pack([])
        assert wealth_descriptor(100, pack) == "unknown"

    def test_negative_gold_returns_lowest_tier(self):
        # Negative gold: -5 <= 0, so returns "destitute"
        pack = _pack_with_low_fantasy_tiers()
        assert wealth_descriptor(-5, pack) == "destitute"

    def test_progression_config_with_no_wealth_tiers_field(self):
        pack = _make_pack([])
        assert wealth_descriptor(0, pack) == "unknown"


# ---------------------------------------------------------------------------
# AC3: Character.wealth_descriptor delegation
# ---------------------------------------------------------------------------


class TestCharacterWealthDescriptor:
    def setup_method(self):
        self.pack = _pack_with_low_fantasy_tiers()

    def _make_char(self, gold: int) -> Character:
        inv = Inventory(gold=gold)
        return Character(name="Test Hero", inventory=inv)

    def test_character_gold_150_is_comfortable(self):
        char = self._make_char(150)
        assert char.wealth_descriptor(self.pack) == "comfortable"

    def test_character_gold_600_is_wealthy(self):
        char = self._make_char(600)
        assert char.wealth_descriptor(self.pack) == "wealthy"

    def test_character_default_inventory_gold_zero(self):
        char = Character(name="Pauper")
        assert char.inventory.gold == 0
        assert char.wealth_descriptor(self.pack) == "destitute"

    def test_no_caching_after_gold_change(self):
        char = self._make_char(150)
        assert char.wealth_descriptor(self.pack) == "comfortable"
        char.inventory.gold = 6000
        assert char.wealth_descriptor(self.pack) == "noble"
