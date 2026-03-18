"""Tests for the narrative character model.

Story E1-1: Narrative character model
RED phase — these tests should ALL FAIL until implementation.

Covers acceptance criteria:
  AC1: name, description, background/backstory
  AC2: relationships (connections to other characters)
  AC3: narrative state (current situation, emotional state, goals)
  AC4: Pydantic-based with type hints
  AC5: validation (name cannot be empty, etc.)
  AC6: test coverage for all fields and validation rules
"""

import pytest
from pydantic import ValidationError

from sidequest.game.narrative_character import (
    NarrativeCharacter,
    NarrativeState,
    Relationship,
)


# ---------------------------------------------------------------------------
# AC1: Core identity fields — name, description, background/backstory
# ---------------------------------------------------------------------------


class TestCoreIdentity:
    """AC1: Character model supports name, description, background/backstory."""

    def test_create_character_with_required_fields(self):
        char = NarrativeCharacter(name="Elara")
        assert char.name == "Elara"

    def test_character_has_description(self):
        char = NarrativeCharacter(
            name="Elara",
            description="A weathered herbalist with calloused hands",
        )
        assert char.description == "A weathered herbalist with calloused hands"

    def test_character_has_backstory(self):
        char = NarrativeCharacter(
            name="Elara",
            backstory="Raised in the marshlands, she learned herb-lore from her grandmother.",
        )
        assert (
            char.backstory
            == "Raised in the marshlands, she learned herb-lore from her grandmother."
        )

    def test_description_defaults_to_empty_string(self):
        char = NarrativeCharacter(name="Elara")
        assert char.description == ""

    def test_backstory_defaults_to_empty_string(self):
        char = NarrativeCharacter(name="Elara")
        assert char.backstory == ""

    def test_character_has_personality(self):
        """Characters should have a personality field for narrative flavor."""
        char = NarrativeCharacter(
            name="Elara",
            personality="Cautious but kind, slow to trust strangers",
        )
        assert char.personality == "Cautious but kind, slow to trust strangers"

    def test_personality_defaults_to_empty_string(self):
        char = NarrativeCharacter(name="Elara")
        assert char.personality == ""


# ---------------------------------------------------------------------------
# AC2: Relationships — connections to other characters
# ---------------------------------------------------------------------------


class TestRelationships:
    """AC2: Character model supports relationships."""

    def test_relationship_has_target_and_description(self):
        rel = Relationship(target="Bryn", description="Childhood friend, now estranged")
        assert rel.target == "Bryn"
        assert rel.description == "Childhood friend, now estranged"

    def test_character_has_relationships_list(self):
        char = NarrativeCharacter(
            name="Elara",
            relationships=[
                Relationship(target="Bryn", description="Trusted ally"),
            ],
        )
        assert len(char.relationships) == 1
        assert char.relationships[0].target == "Bryn"

    def test_relationships_default_to_empty_list(self):
        char = NarrativeCharacter(name="Elara")
        assert char.relationships == []

    def test_multiple_relationships(self):
        char = NarrativeCharacter(
            name="Elara",
            relationships=[
                Relationship(target="Bryn", description="Old friend"),
                Relationship(target="Maren", description="Rival herbalist"),
                Relationship(target="Thom", description="Owes her a debt"),
            ],
        )
        assert len(char.relationships) == 3
        targets = [r.target for r in char.relationships]
        assert "Bryn" in targets
        assert "Maren" in targets
        assert "Thom" in targets

    def test_relationship_requires_target(self):
        with pytest.raises(ValidationError):
            Relationship(description="Some relationship")  # type: ignore[call-arg]

    def test_relationship_requires_description(self):
        with pytest.raises(ValidationError):
            Relationship(target="Bryn")  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# AC3: Narrative state — current situation, emotional state, goals
# ---------------------------------------------------------------------------


class TestNarrativeState:
    """AC3: Character model supports narrative state."""

    def test_narrative_state_has_situation(self):
        state = NarrativeState(situation="Hiding in the ruins of an old chapel")
        assert state.situation == "Hiding in the ruins of an old chapel"

    def test_narrative_state_has_emotional_state(self):
        state = NarrativeState(emotional_state="Anxious, expecting pursuit")
        assert state.emotional_state == "Anxious, expecting pursuit"

    def test_narrative_state_has_goals(self):
        state = NarrativeState(
            goals=["Find the lost herb garden", "Avoid the baron's men"]
        )
        assert len(state.goals) == 2

    def test_narrative_state_defaults(self):
        state = NarrativeState()
        assert state.situation == ""
        assert state.emotional_state == ""
        assert state.goals == []

    def test_character_has_narrative_state(self):
        char = NarrativeCharacter(
            name="Elara",
            narrative_state=NarrativeState(
                situation="Travelling the north road",
                emotional_state="Wary",
                goals=["Reach the village before nightfall"],
            ),
        )
        assert char.narrative_state.situation == "Travelling the north road"
        assert char.narrative_state.emotional_state == "Wary"
        assert char.narrative_state.goals == ["Reach the village before nightfall"]

    def test_character_gets_default_narrative_state(self):
        char = NarrativeCharacter(name="Elara")
        assert char.narrative_state is not None
        assert char.narrative_state.situation == ""
        assert char.narrative_state.goals == []


# ---------------------------------------------------------------------------
# AC4: Pydantic-based with type hints
# ---------------------------------------------------------------------------


class TestPydanticIntegration:
    """AC4: Model is Pydantic-based with type hints for IDE support."""

    def test_is_pydantic_model(self):
        from pydantic import BaseModel

        assert issubclass(NarrativeCharacter, BaseModel)

    def test_narrative_state_is_pydantic_model(self):
        from pydantic import BaseModel

        assert issubclass(NarrativeState, BaseModel)

    def test_relationship_is_pydantic_model(self):
        from pydantic import BaseModel

        assert issubclass(Relationship, BaseModel)

    def test_model_serializes_to_dict(self):
        char = NarrativeCharacter(
            name="Elara",
            description="Herbalist",
            backstory="From the marshlands",
            relationships=[Relationship(target="Bryn", description="Friend")],
            narrative_state=NarrativeState(
                situation="On the road",
                emotional_state="Calm",
                goals=["Survive"],
            ),
        )
        data = char.model_dump()
        assert data["name"] == "Elara"
        assert data["description"] == "Herbalist"
        assert data["backstory"] == "From the marshlands"
        assert len(data["relationships"]) == 1
        assert data["narrative_state"]["situation"] == "On the road"

    def test_model_serializes_to_json(self):
        import json

        char = NarrativeCharacter(name="Elara")
        raw = char.model_dump_json()
        parsed = json.loads(raw)
        assert parsed["name"] == "Elara"

    def test_model_deserializes_from_dict(self):
        data = {
            "name": "Elara",
            "description": "Herbalist",
            "backstory": "",
            "personality": "",
            "relationships": [],
            "narrative_state": {
                "situation": "",
                "emotional_state": "",
                "goals": [],
            },
        }
        char = NarrativeCharacter.model_validate(data)
        assert char.name == "Elara"
        assert char.description == "Herbalist"


# ---------------------------------------------------------------------------
# AC5: Validation — name cannot be empty, etc.
# ---------------------------------------------------------------------------


class TestValidation:
    """AC5: Model includes validation rules."""

    def test_name_cannot_be_empty_string(self):
        with pytest.raises(ValidationError):
            NarrativeCharacter(name="")

    def test_name_cannot_be_whitespace_only(self):
        with pytest.raises(ValidationError):
            NarrativeCharacter(name="   ")

    def test_name_is_required(self):
        with pytest.raises(ValidationError):
            NarrativeCharacter()  # type: ignore[call-arg]

    def test_name_gets_stripped(self):
        """Leading/trailing whitespace should be stripped from name."""
        char = NarrativeCharacter(name="  Elara  ")
        assert char.name == "Elara"

    def test_goals_must_be_list_of_strings(self):
        with pytest.raises(ValidationError):
            NarrativeState(goals="not a list")  # type: ignore[arg-type]

    def test_relationships_must_be_list(self):
        with pytest.raises(ValidationError):
            NarrativeCharacter(name="Elara", relationships="not a list")  # type: ignore[arg-type]

    def test_relationship_target_cannot_be_empty(self):
        with pytest.raises(ValidationError):
            Relationship(target="", description="Some connection")

    def test_relationship_description_cannot_be_empty(self):
        with pytest.raises(ValidationError):
            Relationship(target="Bryn", description="")


# ---------------------------------------------------------------------------
# AC6: Edge cases and completeness
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """AC6: Additional coverage for robustness."""

    def test_character_with_all_fields_populated(self):
        """Full character creation — the happy path with everything set."""
        char = NarrativeCharacter(
            name="Elara",
            description="A weathered herbalist with calloused hands",
            backstory="Raised in the marshlands by her grandmother",
            personality="Cautious but kind",
            relationships=[
                Relationship(target="Bryn", description="Trusted friend"),
                Relationship(target="Maren", description="Rival"),
            ],
            narrative_state=NarrativeState(
                situation="Camped outside the village walls",
                emotional_state="Uneasy",
                goals=["Find safe passage", "Locate the herb garden"],
            ),
        )
        assert char.name == "Elara"
        assert len(char.relationships) == 2
        assert len(char.narrative_state.goals) == 2

    def test_two_characters_are_independent(self):
        """Mutation of one character must not affect another."""
        char1 = NarrativeCharacter(name="Elara")
        char2 = NarrativeCharacter(name="Bryn")
        char1.narrative_state.goals.append("Find herbs")
        assert char1.narrative_state.goals == ["Find herbs"]
        assert char2.narrative_state.goals == []

    def test_character_equality_by_fields(self):
        """Two characters with same fields should be equal (Pydantic default)."""
        char1 = NarrativeCharacter(name="Elara", description="Herbalist")
        char2 = NarrativeCharacter(name="Elara", description="Herbalist")
        assert char1 == char2

    def test_character_inequality(self):
        char1 = NarrativeCharacter(name="Elara")
        char2 = NarrativeCharacter(name="Bryn")
        assert char1 != char2

    def test_long_backstory_accepted(self):
        """No arbitrary length limits on narrative fields."""
        long_backstory = "A " * 5000 + "long story."
        char = NarrativeCharacter(name="Elara", backstory=long_backstory)
        assert len(char.backstory) > 10000
