"""Tests for Character.statuses field — story 11-1.

AC1: Character(name="Test").statuses returns []
AC2: Character(name="Test", statuses=["blinded"]).statuses returns ["blinded"]
AC3: A Character with statuses round-trips through JSON serialization
AC4: Existing save files (missing statuses key) load without error using default []
"""

import json

import pytest

from sidequest.game.character import Character


# ---------------------------------------------------------------------------
# AC1: statuses field exists and defaults to empty list
# ---------------------------------------------------------------------------


class TestStatusesDefault:
    """AC1: statuses field is present and defaults to []."""

    def test_statuses_field_exists(self):
        char = Character(name="Test")
        assert hasattr(char, "statuses")

    def test_statuses_default_is_empty_list(self):
        char = Character(name="Test")
        assert char.statuses == []

    def test_statuses_default_is_a_list_not_none(self):
        char = Character(name="Test")
        assert char.statuses is not None
        assert isinstance(char.statuses, list)

    def test_statuses_included_in_model_dump(self):
        char = Character(name="Test")
        data = char.model_dump()
        assert "statuses" in data
        assert data["statuses"] == []

    def test_statuses_included_in_json_output(self):
        char = Character(name="Test")
        raw = json.loads(char.model_dump_json())
        assert "statuses" in raw
        assert raw["statuses"] == []

    def test_two_characters_do_not_share_statuses_list(self):
        """Mutable default must not be shared between instances."""
        char_a = Character(name="Alice")
        char_b = Character(name="Bob")
        char_a.statuses.append("blinded")
        assert char_b.statuses == [], (
            "Shared mutable default — statuses lists are aliased"
        )


# ---------------------------------------------------------------------------
# AC2: statuses can be set at construction and mutated
# ---------------------------------------------------------------------------


class TestStatusesConstruction:
    """AC2: statuses field accepts values at construction time."""

    def test_single_status_at_construction(self):
        char = Character(name="Test", statuses=["blinded"])
        assert char.statuses == ["blinded"]

    def test_multiple_statuses_at_construction(self):
        char = Character(name="Test", statuses=["blinded", "charmed by Lady Ashworth"])
        assert char.statuses == ["blinded", "charmed by Lady Ashworth"]

    def test_compound_status_strings_preserved(self):
        status = "charmed by Lady Ashworth"
        char = Character(name="Test", statuses=[status])
        assert char.statuses[0] == status

    def test_open_ended_status_string(self):
        """Statuses are free-form strings — any value is valid."""
        char = Character(name="Test", statuses=["believes they are a chicken"])
        assert char.statuses == ["believes they are a chicken"]

    def test_statuses_in_model_dump(self):
        char = Character(name="Test", statuses=["paranoid delusion"])
        data = char.model_dump()
        assert data["statuses"] == ["paranoid delusion"]


# ---------------------------------------------------------------------------
# AC3: JSON serialization round-trip with statuses populated
# ---------------------------------------------------------------------------


class TestStatusesSerializationRoundTrip:
    """AC3: Character with statuses survives JSON round-trip."""

    def test_json_round_trip_empty_statuses(self):
        char = Character(name="Test")
        restored = Character.model_validate_json(char.model_dump_json())
        assert restored.statuses == []

    def test_json_round_trip_single_status(self):
        char = Character(name="Test", statuses=["blinded"])
        restored = Character.model_validate_json(char.model_dump_json())
        assert restored.statuses == ["blinded"]

    def test_json_round_trip_multiple_statuses(self):
        char = Character(name="Test", statuses=["blinded", "charmed by Lady Ashworth"])
        restored = Character.model_validate_json(char.model_dump_json())
        assert restored.statuses == ["blinded", "charmed by Lady Ashworth"]

    def test_json_round_trip_preserves_order(self):
        statuses = ["paranoid delusion", "can read Ancient Runic", "blinded"]
        char = Character(name="Test", statuses=statuses)
        restored = Character.model_validate_json(char.model_dump_json())
        assert restored.statuses == statuses

    def test_dict_round_trip_with_statuses(self):
        char = Character(name="Test", statuses=["blinded"])
        data = char.model_dump()
        restored = Character.model_validate(data)
        assert restored.statuses == ["blinded"]

    def test_full_character_round_trip_with_statuses(self):
        """Round-trip a fully-populated character that also has statuses."""
        from sidequest.game.narrative_character import NarrativeState, Relationship

        char = Character(
            name="Kael",
            description="Silent tracker",
            char_class="Ranger",
            level=3,
            statuses=["blinded", "charmed by Lady Ashworth"],
            relationships=[Relationship(target="Mira", description="Childhood friend")],
            narrative_state=NarrativeState(situation="On the road"),
        )
        restored = Character.model_validate_json(char.model_dump_json())
        assert restored == char
        assert restored.statuses == ["blinded", "charmed by Lady Ashworth"]


# ---------------------------------------------------------------------------
# AC4: Backward compatibility — missing statuses key loads with default []
# ---------------------------------------------------------------------------


class TestStatusesBackwardCompatibility:
    """AC4: Save files without the statuses key load cleanly with default []."""

    def test_dict_without_statuses_key_uses_default(self):
        """Simulates a pre-11-1 save file dict that has no statuses key."""
        old_save = {
            "name": "Kael",
            "char_class": "Ranger",
            "race": "Elf",
            "level": 3,
            "hp": 24,
            "max_hp": 30,
            "ac": 14,
            "description": "",
            "backstory": "",
            "personality": "",
            "player_name": "",
            "relationships": [],
            "narrative_state": {},
            "inventory": [],
            # No "statuses" key — this is an old save
        }
        char = Character.model_validate(old_save)
        assert char.statuses == []

    def test_json_string_without_statuses_key_uses_default(self):
        """Simulates a pre-11-1 JSON save file."""
        old_json = json.dumps(
            {
                "name": "Elara",
                "char_class": "Cleric",
                "race": "Human",
                "level": 1,
                "hp": 8,
                "max_hp": 8,
                "ac": 10,
                "description": "",
                "backstory": "",
                "personality": "",
                "player_name": "",
                "relationships": [],
                "narrative_state": {},
                "inventory": [],
            }
        )
        char = Character.model_validate_json(old_json)
        assert char.statuses == []

    def test_missing_statuses_does_not_raise(self):
        """No exception should occur loading a save without statuses."""
        old_data = {"name": "Test"}
        try:
            char = Character.model_validate(old_data)
        except Exception as exc:
            pytest.fail(f"Loading character without statuses raised: {exc}")
        assert char.statuses == []


# ---------------------------------------------------------------------------
# GameState integration — statuses persist through save/load cycle
# ---------------------------------------------------------------------------


class TestGameStateStatusesPersistence:
    """statuses survive GameState.to_json() / GameState.from_json() cycle."""

    def test_gamestate_preserves_statuses_in_json(self):
        from sidequest.game.state import GameState

        char = Character(name="Kael", statuses=["blinded"])
        state = GameState(characters=[char])
        data = json.loads(state.to_json())
        assert data["characters"][0]["statuses"] == ["blinded"]

    def test_gamestate_round_trip_preserves_statuses(self):
        from sidequest.game.state import GameState

        char = Character(name="Kael", statuses=["blinded", "charmed by Lady Ashworth"])
        state = GameState(characters=[char])
        raw = state.to_json()
        restored = GameState.model_validate_json(raw)
        assert restored.characters[0].statuses == [
            "blinded",
            "charmed by Lady Ashworth",
        ]

    def test_gamestate_round_trip_empty_statuses(self):
        from sidequest.game.state import GameState

        char = Character(name="Kael")
        state = GameState(characters=[char])
        raw = state.to_json()
        restored = GameState.model_validate_json(raw)
        assert restored.characters[0].statuses == []
