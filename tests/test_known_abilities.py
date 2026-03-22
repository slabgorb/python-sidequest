"""Tests for Story 37-1: known_abilities field on Character model.

Characters need to track which abilities they have actually learned.
The field is a flat list of strings matching progression.yaml ability text.

TDD RED — tests should fail until the field is implemented.
"""

from __future__ import annotations

import json

import pytest

from sidequest.game.character import Character


class TestKnownAbilitiesField:
    """Character.known_abilities field existence and defaults."""

    def test_known_abilities_defaults_to_empty_list(self) -> None:
        """A new character should have an empty known_abilities list."""
        c = Character(name="Korra")
        assert c.known_abilities == []

    def test_known_abilities_accepts_ability_strings(self) -> None:
        """known_abilities should accept a list of ability strings."""
        abilities = ["Fire stream (sustained attack)", "Fire shield (defensive wall)"]
        c = Character(name="Korra", known_abilities=abilities)
        assert c.known_abilities == abilities

    def test_known_abilities_is_list_type(self) -> None:
        """The field type should be list[str]."""
        c = Character(name="Korra")
        assert isinstance(c.known_abilities, list)


class TestKnownAbilitiesSerialization:
    """Serialization round-trip for known_abilities."""

    def test_serialize_to_dict_with_abilities(self) -> None:
        """known_abilities should appear in model_dump output."""
        abilities = ["Produce flame from breath or fist", "Heat objects by touch"]
        c = Character(name="Korra", known_abilities=abilities)
        data = c.model_dump()
        assert data["known_abilities"] == abilities

    def test_serialize_to_dict_empty_abilities(self) -> None:
        """Empty known_abilities should serialize as an empty list."""
        c = Character(name="Korra")
        data = c.model_dump()
        assert data["known_abilities"] == []

    def test_serialize_to_json(self) -> None:
        """known_abilities should survive JSON round-trip."""
        abilities = ["Fire vortex (area denial)", "Smoke shaping (obscure and confuse)"]
        c = Character(name="Korra", known_abilities=abilities)
        json_str = c.model_dump_json()
        parsed = json.loads(json_str)
        assert parsed["known_abilities"] == abilities


class TestKnownAbilitiesDeserialization:
    """Deserialization from dict/JSON into Character."""

    def test_deserialize_from_dict(self) -> None:
        """Character should load known_abilities from a dict."""
        data = {
            "name": "Korra",
            "known_abilities": ["Lightning generation (requires inner peace, not rage)"],
        }
        c = Character.model_validate(data)
        assert c.known_abilities == ["Lightning generation (requires inner peace, not rage)"]

    def test_deserialize_from_json(self) -> None:
        """Character should load known_abilities from JSON string."""
        data = {
            "name": "Korra",
            "known_abilities": ["Blue flame (hotter, more controlled, requires emotional mastery)"],
        }
        c = Character.model_validate_json(json.dumps(data))
        assert c.known_abilities == [
            "Blue flame (hotter, more controlled, requires emotional mastery)"
        ]

    def test_round_trip_preserves_abilities(self) -> None:
        """Dump then load should preserve known_abilities exactly."""
        abilities = [
            "Produce flame from breath or fist",
            "Fire stream (sustained attack)",
            "Fire vortex (area denial)",
        ]
        c = Character(name="Korra", known_abilities=abilities)
        restored = Character.model_validate(c.model_dump())
        assert restored.known_abilities == abilities


class TestKnownAbilitiesBackwardCompat:
    """Old save data without known_abilities must load cleanly."""

    def test_old_save_without_field_gets_empty_list(self) -> None:
        """Loading a dict with no known_abilities key should default to []."""
        old_data = {
            "name": "Aldric",
            "hp": 10,
            "max_hp": 10,
            "level": 1,
        }
        c = Character.model_validate(old_data)
        assert c.known_abilities == []

    def test_old_save_full_character_no_abilities(self) -> None:
        """A complete old-format character dict should load without error."""
        old_data = {
            "name": "Aldric",
            "description": "A weathered ranger",
            "backstory": "Born in the wilds",
            "char_class": "Ranger",
            "race": "Human",
            "level": 3,
            "hp": 24,
            "max_hp": 24,
            "ac": 14,
            "inventory": {"gold": 50, "items": []},
            "progression": {"affinities": [], "milestones": [], "milestone_count": 0},
        }
        c = Character.model_validate(old_data)
        assert c.known_abilities == []
        # Other fields should still load correctly
        assert c.name == "Aldric"
        assert c.level == 3


class TestKnownAbilitiesProgressionFormat:
    """known_abilities stores strings matching progression.yaml format."""

    def test_stores_progression_yaml_ability_strings(self) -> None:
        """Ability strings should match the exact text from progression.yaml."""
        # These are real ability strings from elemental_harmony/progression.yaml
        progression_abilities = [
            "Produce flame from breath or fist",
            "Heat objects by touch",
            "Light sources at range",
        ]
        c = Character(name="Korra", known_abilities=progression_abilities)
        assert c.known_abilities == progression_abilities

    def test_stores_higher_tier_abilities(self) -> None:
        """Higher-tier abilities from progression.yaml should also work."""
        abilities = [
            "Solar breath (channel the sun's fire directly)",
            "Combustion channeling (ignite at distance without flame trail)",
        ]
        c = Character(name="Korra", known_abilities=abilities)
        assert all(a in c.known_abilities for a in abilities)

    def test_abilities_preserve_order(self) -> None:
        """The order of abilities should be preserved (learn order matters)."""
        abilities = ["Heat objects by touch", "Produce flame from breath or fist"]
        c = Character(name="Korra", known_abilities=abilities)
        assert c.known_abilities[0] == "Heat objects by touch"
        assert c.known_abilities[1] == "Produce flame from breath or fist"

    def test_duplicate_abilities_preserved(self) -> None:
        """Duplicates are not stripped — validation is a separate story."""
        abilities = ["Heat objects by touch", "Heat objects by touch"]
        c = Character(name="Korra", known_abilities=abilities)
        assert len(c.known_abilities) == 2
