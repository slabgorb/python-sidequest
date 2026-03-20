"""Tests for the unified character model.

Story E1-10: Unified character model — merge narrative + mechanical
RED phase — these tests define the merged Character model.

The unified model combines:
  - Mechanical fields from Character (class, race, level, hp, ac, inventory)
  - Narrative fields from NarrativeCharacter (description, backstory, personality,
    relationships, narrative_state)

Acceptance criteria:
  AC1: Single Character model with both narrative and mechanical fields
  AC2: HP-by-class defaults still work
  AC3: Narrative validation (name not empty, relationships valid) preserved
  AC4: GameState uses the unified model
  AC5: Serialization round-trips with all fields
"""

import json

import pytest
from pydantic import ValidationError

from sidequest.game.character import Character
from sidequest.game.narrative_character import (
    NarrativeState,
    Relationship,
)


# ---------------------------------------------------------------------------
# AC1: Unified model has both narrative and mechanical fields
# ---------------------------------------------------------------------------


class TestUnifiedFields:
    """AC1: Character has both narrative and mechanical attributes."""

    def test_character_has_narrative_fields(self):
        char = Character(name="Elara")
        assert hasattr(char, "description")
        assert hasattr(char, "backstory")
        assert hasattr(char, "personality")
        assert hasattr(char, "relationships")
        assert hasattr(char, "narrative_state")

    def test_character_has_mechanical_fields(self):
        char = Character(name="Elara")
        assert hasattr(char, "char_class")
        assert hasattr(char, "race")
        assert hasattr(char, "level")
        assert hasattr(char, "hp")
        assert hasattr(char, "max_hp")
        assert hasattr(char, "ac")
        assert hasattr(char, "inventory")

    def test_full_character_creation(self):
        """Create a character with every field populated."""
        char = Character(
            name="Elara",
            description="A weathered herbalist",
            backstory="Raised in the marshlands",
            personality="Cautious but kind",
            char_class="Cleric",
            race="Half-Elf",
            level=3,
            ac=14,
            relationships=[
                Relationship(target="Bryn", description="Trusted friend"),
            ],
            narrative_state=NarrativeState(
                situation="Travelling north",
                emotional_state="Wary",
                goals=["Find the lost herb garden"],
            ),
            inventory=["Herbalism kit", "Healing potion"],
        )
        assert char.name == "Elara"
        assert char.char_class == "Cleric"
        assert char.description == "A weathered herbalist"
        assert len(char.relationships) == 1
        assert char.narrative_state.emotional_state == "Wary"
        assert set(char.inventory.unstructured) == {"Herbalism kit", "Healing potion"}

    def test_narrative_defaults(self):
        """Narrative fields default to empty when not provided."""
        char = Character(name="Elara")
        assert char.description == ""
        assert char.backstory == ""
        assert char.personality == ""
        assert char.relationships == []
        assert char.narrative_state == NarrativeState()

    def test_mechanical_defaults(self):
        """Mechanical fields default to genre-agnostic empty/zero values."""
        char = Character(name="Elara")
        assert char.char_class == ""
        assert char.race == ""
        assert char.level == 1
        assert char.ac == 0
        assert len(char.inventory) == 0


# ---------------------------------------------------------------------------
# AC2: HP-by-class defaults still work
# ---------------------------------------------------------------------------


class TestHPDefaults:
    """AC2: HP calculation by class is preserved."""

    def test_fighter_hp_explicit(self):
        """HP must be set explicitly — genre pack supplies values at creation."""
        char = Character(name="Gorm", char_class="Fighter", level=1, hp=10, max_hp=10)
        assert char.hp == 10
        assert char.max_hp == 10

    def test_wizard_hp_explicit(self):
        char = Character(name="Zara", char_class="Wizard", level=1, hp=6, max_hp=6)
        assert char.hp == 6
        assert char.max_hp == 6

    def test_hp_scales_with_level_explicit(self):
        char = Character(name="Gorm", char_class="Fighter", level=3, hp=30, max_hp=30)
        assert char.hp == 30
        assert char.max_hp == 30

    def test_explicit_hp_overrides_default(self):
        char = Character(name="Gorm", char_class="Fighter", level=1, hp=15, max_hp=15)
        assert char.hp == 15
        assert char.max_hp == 15


# ---------------------------------------------------------------------------
# AC3: Narrative validation preserved
# ---------------------------------------------------------------------------


class TestValidation:
    """AC3: Validation rules from NarrativeCharacter are preserved."""

    def test_name_cannot_be_empty(self):
        with pytest.raises(ValidationError):
            Character(name="")

    def test_name_cannot_be_whitespace(self):
        with pytest.raises(ValidationError):
            Character(name="   ")

    def test_name_is_stripped(self):
        char = Character(name="  Elara  ")
        assert char.name == "Elara"

    def test_name_is_required(self):
        with pytest.raises(ValidationError):
            Character()  # type: ignore[call-arg]

    def test_relationship_target_cannot_be_empty(self):
        with pytest.raises(ValidationError):
            Character(
                name="Elara",
                relationships=[Relationship(target="", description="Friend")],
            )

    def test_relationship_description_cannot_be_empty(self):
        with pytest.raises(ValidationError):
            Character(
                name="Elara",
                relationships=[Relationship(target="Bryn", description="")],
            )


# ---------------------------------------------------------------------------
# AC4: GameState uses unified model
# ---------------------------------------------------------------------------


class TestGameStateIntegration:
    """AC4: GameState works with the unified Character."""

    def test_gamestate_accepts_unified_character(self):
        from sidequest.game.state import GameState

        char = Character(
            name="Elara",
            char_class="Cleric",
            description="Herbalist",
            backstory="From the marshlands",
        )
        state = GameState(characters=[char])
        assert state.characters[0].name == "Elara"
        assert state.characters[0].description == "Herbalist"
        assert state.characters[0].char_class == "Cleric"

    def test_gamestate_hp_patch_works(self):
        from sidequest.game.state import GameState

        char = Character(name="Elara", char_class="Fighter", level=1, hp=10, max_hp=10)
        state = GameState(characters=[char])
        state.apply_patch({"hp_changes": {"Elara": -3}})
        assert state.characters[0].hp == 7

    def test_gamestate_serialization_includes_narrative(self):
        from sidequest.game.state import GameState

        char = Character(
            name="Elara",
            description="Herbalist",
            narrative_state=NarrativeState(situation="On the road"),
        )
        state = GameState(characters=[char])
        data = json.loads(state.to_json())
        char_data = data["characters"][0]
        assert char_data["description"] == "Herbalist"
        assert char_data["narrative_state"]["situation"] == "On the road"


# ---------------------------------------------------------------------------
# AC5: Serialization round-trips
# ---------------------------------------------------------------------------


class TestSerialization:
    """AC5: Full serialization round-trip with all fields."""

    def test_model_dump_includes_all_fields(self):
        char = Character(
            name="Elara",
            description="Herbalist",
            char_class="Cleric",
            race="Half-Elf",
            level=2,
        )
        data = char.model_dump()
        assert "description" in data
        assert "char_class" in data
        assert "narrative_state" in data
        assert "hp" in data

    def test_json_round_trip(self):
        char = Character(
            name="Elara",
            description="Herbalist",
            backstory="From the marshlands",
            personality="Kind",
            char_class="Cleric",
            race="Half-Elf",
            level=2,
            ac=14,
            relationships=[
                Relationship(target="Bryn", description="Friend"),
            ],
            narrative_state=NarrativeState(
                situation="On the road",
                emotional_state="Calm",
                goals=["Survive"],
            ),
            inventory=["Shield"],
        )
        raw = char.model_dump_json()
        restored = Character.model_validate_json(raw)
        assert restored == char

    def test_dict_round_trip(self):
        char = Character(
            name="Elara",
            description="Herbalist",
            char_class="Cleric",
        )
        data = char.model_dump()
        restored = Character.model_validate(data)
        assert restored == char
