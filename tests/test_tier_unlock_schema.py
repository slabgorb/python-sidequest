"""Tests for Story 37-2: TierUnlock model and abilities_by_tier on AffinityDefinition.

Genre packs define unlockable abilities per affinity tier in progression.yaml.
The Pydantic models need to parse and expose this data so code can look up
which abilities a tier grants.

TDD RED — tests should fail until TierUnlock is defined and AffinityDefinition
gains a typed `unlocks` field.
"""

from __future__ import annotations

import json

import pytest

from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import AffinityDefinition

# TierUnlock doesn't exist yet — conditional import so tests can collect.
# Tests that need it will fail with TypeError/assertion errors.
try:
    from sidequest.genre.models import TierUnlock
except ImportError:
    TierUnlock = None


# ---------------------------------------------------------------------------
# 1. TierUnlock model parses name, description, abilities list
# ---------------------------------------------------------------------------


class TestTierUnlockModel:
    """TierUnlock holds a tier's name, description, and ability list."""

    def test_tier_unlock_importable(self) -> None:
        """TierUnlock must be importable from sidequest.genre.models."""
        assert TierUnlock is not None, "TierUnlock not found in sidequest.genre.models"

    def test_valid_construction(self) -> None:
        tu = TierUnlock(
            name="Ember",
            description="Basic fire forms — sparks, warmth, simple flame.",
            abilities=[
                "Produce flame from breath or fist",
                "Heat objects by touch",
                "Light sources at range",
            ],
        )
        assert tu.name == "Ember"
        assert tu.description == "Basic fire forms — sparks, warmth, simple flame."
        assert len(tu.abilities) == 3

    def test_description_defaults_to_empty(self) -> None:
        tu = TierUnlock(name="Unnamed Tier", abilities=["Something"])
        assert tu.description == ""

    def test_abilities_defaults_to_empty_list(self) -> None:
        tu = TierUnlock(name="Empty Tier")
        assert tu.abilities == []

    def test_abilities_preserves_order(self) -> None:
        abilities = ["First", "Second", "Third"]
        tu = TierUnlock(name="Ordered", abilities=abilities)
        assert tu.abilities == abilities

    def test_is_pydantic_basemodel(self) -> None:
        from pydantic import BaseModel

        assert issubclass(TierUnlock, BaseModel)


# ---------------------------------------------------------------------------
# 2. AffinityDefinition.unlocks field parses dict of TierUnlock objects
# ---------------------------------------------------------------------------


class TestAffinityDefinitionUnlocks:
    """AffinityDefinition gains an `unlocks` field: dict[str, TierUnlock]."""

    def test_unlocks_field_exists(self) -> None:
        """unlocks must be in AffinityDefinition.model_fields."""
        assert "unlocks" in AffinityDefinition.model_fields

    def test_unlocks_defaults_to_empty_dict(self) -> None:
        aff = AffinityDefinition(
            name="Iron",
            description="Combat prowess",
            triggers=["strikes"],
            tier_thresholds=[5, 12, 25],
        )
        assert aff.unlocks == {}

    def test_unlocks_accepts_tier_unlock_dict(self) -> None:
        tier0 = TierUnlock(
            name="Ember",
            description="Basic fire forms.",
            abilities=["Produce flame from breath or fist"],
        )
        aff = AffinityDefinition(
            name="Fire",
            description="Will and ambition",
            triggers=["aggressive channeling"],
            tier_thresholds=[6, 15, 30],
            unlocks={"tier_0": tier0},
        )
        assert "tier_0" in aff.unlocks
        assert aff.unlocks["tier_0"].name == "Ember"

    def test_unlocks_parses_from_raw_dict(self) -> None:
        """Raw dict data (as from YAML) should auto-coerce into TierUnlock."""
        raw = {
            "name": "Fire",
            "description": "Will and ambition",
            "triggers": ["aggressive channeling"],
            "tier_thresholds": [6, 15, 30],
            "unlocks": {
                "tier_0": {
                    "name": "Ember",
                    "description": "Basic fire.",
                    "abilities": ["Produce flame from breath or fist"],
                },
                "tier_1": {
                    "name": "Blaze",
                    "description": "Sustained fire.",
                    "abilities": ["Fire stream (sustained attack)"],
                },
            },
        }
        aff = AffinityDefinition.model_validate(raw)
        assert len(aff.unlocks) == 2
        assert aff.unlocks["tier_0"].name == "Ember"
        assert aff.unlocks["tier_1"].abilities == ["Fire stream (sustained attack)"]

    def test_unlocks_all_four_tiers(self) -> None:
        """An affinity can have tier_0 through tier_3."""
        unlocks = {
            f"tier_{i}": TierUnlock(name=f"Tier {i}", abilities=[f"Ability {i}"])
            for i in range(4)
        }
        aff = AffinityDefinition(
            name="Fire",
            description="Will",
            triggers=["channeling"],
            tier_thresholds=[6, 15, 30],
            unlocks=unlocks,
        )
        assert len(aff.unlocks) == 4
        for i in range(4):
            assert aff.unlocks[f"tier_{i}"].name == f"Tier {i}"


# ---------------------------------------------------------------------------
# 3. Elemental harmony progression.yaml loads with all unlock tiers
# ---------------------------------------------------------------------------


class TestElementalHarmonyUnlocks:
    """Real elemental_harmony genre pack loads with typed unlock data."""

    @pytest.fixture()
    def pack(self):
        return GenrePackLoader().load("elemental_harmony")

    def test_pack_loads_successfully(self, pack) -> None:
        assert pack is not None
        assert pack.progression is not None

    def test_six_affinities_loaded(self, pack) -> None:
        assert len(pack.progression.affinities) == 6

    def test_fire_has_four_unlock_tiers(self, pack) -> None:
        fire = next(a for a in pack.progression.affinities if a.name == "Fire")
        assert len(fire.unlocks) == 4
        assert set(fire.unlocks.keys()) == {"tier_0", "tier_1", "tier_2", "tier_3"}

    def test_fire_tier0_is_ember(self, pack) -> None:
        fire = next(a for a in pack.progression.affinities if a.name == "Fire")
        assert fire.unlocks["tier_0"].name == "Ember"

    def test_fire_tier0_has_three_abilities(self, pack) -> None:
        fire = next(a for a in pack.progression.affinities if a.name == "Fire")
        assert len(fire.unlocks["tier_0"].abilities) == 3
        assert "Produce flame from breath or fist" in fire.unlocks["tier_0"].abilities

    def test_air_tier2_storm_has_true_flight(self, pack) -> None:
        """Air tier_2 'Storm' should include 'True flight (sustained, self-powered)'."""
        air = next(a for a in pack.progression.affinities if a.name == "Air")
        storm = air.unlocks["tier_2"]
        assert storm.name == "Storm"
        assert "True flight (sustained, self-powered)" in storm.abilities

    def test_all_affinities_have_unlocks(self, pack) -> None:
        """Every elemental_harmony affinity should have unlock tiers."""
        for aff in pack.progression.affinities:
            assert len(aff.unlocks) > 0, f"{aff.name} has no unlocks"

    def test_all_unlock_tiers_have_names(self, pack) -> None:
        """Every tier unlock should have a non-empty name."""
        for aff in pack.progression.affinities:
            for tier_key, unlock in aff.unlocks.items():
                assert unlock.name, f"{aff.name}.{tier_key} has no name"

    def test_all_unlock_tiers_have_abilities(self, pack) -> None:
        """Every tier unlock should have at least one ability."""
        for aff in pack.progression.affinities:
            for tier_key, unlock in aff.unlocks.items():
                assert len(unlock.abilities) >= 1, (
                    f"{aff.name}.{tier_key} has no abilities"
                )


# ---------------------------------------------------------------------------
# 4. Low fantasy progression (no unlocks) loads with empty dict default
# ---------------------------------------------------------------------------


class TestLowFantasyNoUnlocks:
    """Low fantasy genre pack has affinities but no unlocks — must still load."""

    @pytest.fixture()
    def pack(self):
        return GenrePackLoader().load("low_fantasy")

    def test_pack_loads_successfully(self, pack) -> None:
        assert pack is not None
        assert pack.progression is not None

    def test_affinities_have_empty_unlocks(self, pack) -> None:
        """Low fantasy affinities should get unlocks={} by default."""
        for aff in pack.progression.affinities:
            assert aff.unlocks == {}, f"{aff.name} should have empty unlocks"

    def test_existing_fields_preserved(self, pack) -> None:
        """Adding unlocks must not break existing affinity data."""
        iron = next(a for a in pack.progression.affinities if a.name == "Iron")
        assert iron.description == "Combat prowess, physical dominance, martial skill"
        assert len(iron.triggers) >= 3
        assert iron.tier_thresholds == [5, 12, 25]


# ---------------------------------------------------------------------------
# 5. Can access specific ability strings through the full chain
# ---------------------------------------------------------------------------


class TestAbilityAccessChain:
    """genre_pack → progression → affinities[i] → unlocks → tier_N → abilities."""

    @pytest.fixture()
    def pack(self):
        return GenrePackLoader().load("elemental_harmony")

    def test_full_chain_access(self, pack) -> None:
        """Access a specific ability through the full object chain."""
        fire = next(a for a in pack.progression.affinities if a.name == "Fire")
        abilities = fire.unlocks["tier_3"].abilities
        assert "Solar breath (channel the sun's fire directly)" in abilities

    def test_collect_all_abilities_for_affinity(self, pack) -> None:
        """Collect all abilities across all tiers for one affinity."""
        fire = next(a for a in pack.progression.affinities if a.name == "Fire")
        all_abilities = []
        for tier_key in sorted(fire.unlocks.keys()):
            all_abilities.extend(fire.unlocks[tier_key].abilities)
        # Fire has 3 + 4 + 4 + 4 = 15 abilities
        assert len(all_abilities) == 15

    def test_tier_0_abilities_are_beginner(self, pack) -> None:
        """Tier 0 should have basic abilities."""
        earth = next(a for a in pack.progression.affinities if a.name == "Earth")
        tier0 = earth.unlocks["tier_0"]
        assert tier0.name == "Stone"
        assert "Move loose earth and stone" in tier0.abilities


# ---------------------------------------------------------------------------
# 6. AffinityDefinition with unlocks serializes/deserializes correctly
# ---------------------------------------------------------------------------


class TestAffinityDefinitionSerialization:
    """Round-trip serialization for AffinityDefinition with unlocks."""

    def _make_affinity(self) -> AffinityDefinition:
        return AffinityDefinition(
            name="Fire",
            description="Will and ambition",
            triggers=["aggressive channeling", "striking first"],
            tier_thresholds=[6, 15, 30],
            unlocks={
                "tier_0": TierUnlock(
                    name="Ember",
                    description="Basic fire forms.",
                    abilities=["Produce flame from breath or fist", "Heat objects by touch"],
                ),
                "tier_1": TierUnlock(
                    name="Blaze",
                    description="Sustained fire channeling.",
                    abilities=["Fire stream (sustained attack)", "Fire shield (defensive wall)"],
                ),
            },
        )

    def test_model_dump_includes_unlocks(self) -> None:
        aff = self._make_affinity()
        data = aff.model_dump()
        assert "unlocks" in data
        assert "tier_0" in data["unlocks"]
        assert data["unlocks"]["tier_0"]["name"] == "Ember"
        assert len(data["unlocks"]["tier_0"]["abilities"]) == 2

    def test_model_dump_json_round_trip(self) -> None:
        aff = self._make_affinity()
        json_str = aff.model_dump_json()
        parsed = json.loads(json_str)
        assert parsed["unlocks"]["tier_1"]["name"] == "Blaze"
        assert "Fire stream (sustained attack)" in parsed["unlocks"]["tier_1"]["abilities"]

    def test_round_trip_via_model_validate(self) -> None:
        aff = self._make_affinity()
        data = aff.model_dump()
        restored = AffinityDefinition.model_validate(data)
        assert restored.unlocks["tier_0"].name == "Ember"
        assert restored.unlocks["tier_0"].abilities == aff.unlocks["tier_0"].abilities
        assert restored.unlocks["tier_1"].abilities == aff.unlocks["tier_1"].abilities

    def test_empty_unlocks_serializes(self) -> None:
        aff = AffinityDefinition(
            name="Iron",
            description="Combat",
            triggers=["strikes"],
            tier_thresholds=[5, 12, 25],
        )
        data = aff.model_dump()
        assert data["unlocks"] == {}
