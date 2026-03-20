"""Tests for NarrativeHook data model and Character integration.

Story 21-1: NarrativeHook data model and Character integration
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: NarrativeHook Pydantic model with type, source_scene, text, mechanical_key
  AC2: hooks: list[NarrativeHook] integrated into Character model
  AC3: Serialize/deserialize works correctly in save/load cycle
  AC4: Backward compatibility — old saves without hooks load with empty list
  AC5: All ACs have full test coverage
  AC6: No mechanical behavior changes — pure data modeling
"""

import json
from pathlib import Path

import pytest

from sidequest.game.character import Character


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_character(**overrides) -> Character:
    """Create a test character with sensible defaults."""
    defaults = {
        "name": "Aldric",
        "char_class": "Fighter",
        "race": "Human",
        "level": 1,
        "hp": 10,
        "max_hp": 10,
    }
    defaults.update(overrides)
    return Character(**defaults)


# ---------------------------------------------------------------------------
# AC1: NarrativeHook Pydantic model
# ---------------------------------------------------------------------------


class TestNarrativeHookModel:
    """NarrativeHook must be a Pydantic model with the specified fields."""

    def test_narrative_hook_importable(self):
        """NarrativeHook should be importable from sidequest.game.character."""
        from sidequest.game.character import NarrativeHook

        assert NarrativeHook is not None

    def test_hook_type_importable(self):
        """HookType enum should be importable from sidequest.game.character."""
        from sidequest.game.character import HookType

        assert HookType is not None

    def test_hook_type_has_all_values(self):
        """HookType must include all eight specified types."""
        from sidequest.game.character import HookType

        expected = {"origin", "wound", "relationship", "goal", "trait", "debt", "secret", "possession"}
        actual = {member.value for member in HookType}
        assert expected == actual

    def test_create_hook_with_all_fields(self):
        """NarrativeHook should accept type, source_scene, text, mechanical_key."""
        from sidequest.game.character import HookType, NarrativeHook

        hook = NarrativeHook(
            type=HookType.ORIGIN,
            source_scene="scene_1",
            text="Born in the northern wastes",
            mechanical_key="survival",
        )
        assert hook.type == HookType.ORIGIN
        assert hook.source_scene == "scene_1"
        assert hook.text == "Born in the northern wastes"
        assert hook.mechanical_key == "survival"

    def test_create_hook_without_mechanical_key(self):
        """mechanical_key should be optional (None by default)."""
        from sidequest.game.character import HookType, NarrativeHook

        hook = NarrativeHook(
            type=HookType.WOUND,
            source_scene="scene_2",
            text="Lost a hand in the siege of Morpork",
        )
        assert hook.mechanical_key is None

    def test_hook_type_validates(self):
        """Invalid hook type values should be rejected."""
        from sidequest.game.character import NarrativeHook

        with pytest.raises(ValueError):
            NarrativeHook(
                type="invalid_type",
                source_scene="scene_1",
                text="some text",
            )

    def test_hook_requires_source_scene(self):
        """source_scene is required — omitting it should raise."""
        from sidequest.game.character import HookType, NarrativeHook

        with pytest.raises(ValueError):
            NarrativeHook(type=HookType.GOAL, text="Find the treasure")

    def test_hook_requires_text(self):
        """text is required — omitting it should raise."""
        from sidequest.game.character import HookType, NarrativeHook

        with pytest.raises(ValueError):
            NarrativeHook(type=HookType.GOAL, source_scene="scene_1")

    def test_hook_is_pydantic_model(self):
        """NarrativeHook must be a Pydantic BaseModel."""
        from pydantic import BaseModel

        from sidequest.game.character import NarrativeHook

        assert issubclass(NarrativeHook, BaseModel)


# ---------------------------------------------------------------------------
# AC1 continued: Each hook type can be constructed
# ---------------------------------------------------------------------------


class TestAllHookTypes:
    """Every specified hook type must be constructible."""

    @pytest.mark.parametrize(
        "hook_type_str",
        ["origin", "wound", "relationship", "goal", "trait", "debt", "secret", "possession"],
    )
    def test_each_hook_type_constructible(self, hook_type_str: str):
        """Each of the eight hook types should create a valid NarrativeHook."""
        from sidequest.game.character import HookType, NarrativeHook

        hook = NarrativeHook(
            type=HookType(hook_type_str),
            source_scene="test_scene",
            text=f"Test text for {hook_type_str}",
        )
        assert hook.type.value == hook_type_str


# ---------------------------------------------------------------------------
# AC2: hooks field integrated into Character model
# ---------------------------------------------------------------------------


class TestCharacterHooksField:
    """Character model must have a hooks: list[NarrativeHook] field."""

    def test_character_has_hooks_field(self):
        """Character should have a 'hooks' attribute."""
        char = _make_character()
        assert hasattr(char, "hooks")

    def test_character_hooks_defaults_to_empty_list(self):
        """hooks should default to an empty list."""
        char = _make_character()
        assert char.hooks == []
        assert isinstance(char.hooks, list)

    def test_character_accepts_hooks_in_constructor(self):
        """Character should accept hooks in its constructor."""
        from sidequest.game.character import HookType, NarrativeHook

        hook = NarrativeHook(
            type=HookType.ORIGIN,
            source_scene="scene_1",
            text="Raised by dwarves",
        )
        char = _make_character(hooks=[hook])
        assert len(char.hooks) == 1
        assert char.hooks[0].text == "Raised by dwarves"

    def test_character_accepts_multiple_hooks(self):
        """Character should accept multiple hooks of different types."""
        from sidequest.game.character import HookType, NarrativeHook

        hooks = [
            NarrativeHook(type=HookType.ORIGIN, source_scene="s1", text="Born in Ankh-Morpork"),
            NarrativeHook(type=HookType.WOUND, source_scene="s2", text="Lost a friend"),
            NarrativeHook(type=HookType.GOAL, source_scene="s3", text="Find the Arkenstone"),
        ]
        char = _make_character(hooks=hooks)
        assert len(char.hooks) == 3

    def test_hooks_field_type_is_list_of_narrative_hook(self):
        """The hooks field should be typed as list[NarrativeHook]."""
        from sidequest.game.character import NarrativeHook

        field_info = Character.model_fields["hooks"]
        # The annotation should reference NarrativeHook in a list
        assert field_info is not None
        char = _make_character()
        assert isinstance(char.hooks, list)


# ---------------------------------------------------------------------------
# AC3: Serialize/deserialize round-trip
# ---------------------------------------------------------------------------


class TestHooksSerialization:
    """hooks must survive JSON serialization and deserialization."""

    def test_json_round_trip_empty_hooks(self):
        """Character with no hooks should round-trip cleanly."""
        char = _make_character()
        data = char.model_dump_json()
        restored = Character.model_validate_json(data)
        assert restored.hooks == []

    def test_json_round_trip_single_hook(self):
        """Character with one hook should round-trip correctly."""
        from sidequest.game.character import HookType, NarrativeHook

        hook = NarrativeHook(
            type=HookType.SECRET,
            source_scene="confession",
            text="Is actually a vampire",
            mechanical_key="undead",
        )
        char = _make_character(hooks=[hook])
        data = char.model_dump_json()
        restored = Character.model_validate_json(data)
        assert len(restored.hooks) == 1
        assert restored.hooks[0].type == HookType.SECRET
        assert restored.hooks[0].source_scene == "confession"
        assert restored.hooks[0].text == "Is actually a vampire"
        assert restored.hooks[0].mechanical_key == "undead"

    def test_json_round_trip_multiple_hooks(self):
        """Character with multiple hooks should round-trip preserving order."""
        from sidequest.game.character import HookType, NarrativeHook

        hooks = [
            NarrativeHook(type=HookType.ORIGIN, source_scene="s1", text="First"),
            NarrativeHook(type=HookType.DEBT, source_scene="s2", text="Second"),
            NarrativeHook(type=HookType.POSSESSION, source_scene="s3", text="Third"),
        ]
        char = _make_character(hooks=hooks)
        data = char.model_dump_json()
        restored = Character.model_validate_json(data)
        assert len(restored.hooks) == 3
        assert [h.text for h in restored.hooks] == ["First", "Second", "Third"]

    def test_dict_round_trip_with_hooks(self):
        """model_dump → model_validate should preserve hooks."""
        from sidequest.game.character import HookType, NarrativeHook

        hook = NarrativeHook(
            type=HookType.RELATIONSHIP,
            source_scene="tavern",
            text="Sworn brother of Carrot",
        )
        char = _make_character(hooks=[hook])
        data = char.model_dump()
        restored = Character.model_validate(data)
        assert len(restored.hooks) == 1
        assert restored.hooks[0].text == "Sworn brother of Carrot"

    def test_hook_appears_in_json_output(self):
        """hooks field should be present in the JSON output."""
        from sidequest.game.character import HookType, NarrativeHook

        hook = NarrativeHook(
            type=HookType.TRAIT,
            source_scene="intro",
            text="Charismatically simple",
        )
        char = _make_character(hooks=[hook])
        json_str = char.model_dump_json()
        parsed = json.loads(json_str)
        assert "hooks" in parsed
        assert len(parsed["hooks"]) == 1
        assert parsed["hooks"][0]["type"] == "trait"
        assert parsed["hooks"][0]["text"] == "Charismatically simple"


# ---------------------------------------------------------------------------
# AC3 continued: GameState save/load with hooks
# ---------------------------------------------------------------------------


class TestGameStateSaveLoadWithHooks:
    """GameState save/load must preserve character hooks."""

    def test_gamestate_round_trip_preserves_hooks(self, tmp_path: Path):
        """Saving and loading a GameState should preserve character hooks."""
        from sidequest.game.character import HookType, NarrativeHook
        from sidequest.game.state import GameState

        hook = NarrativeHook(
            type=HookType.WOUND,
            source_scene="battle_intro",
            text="Scarred by dragon fire",
            mechanical_key="fire_resistance",
        )
        char = _make_character(hooks=[hook])
        state = GameState(characters=[char])

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert len(loaded.characters) == 1
        assert len(loaded.characters[0].hooks) == 1
        loaded_hook = loaded.characters[0].hooks[0]
        assert loaded_hook.type == HookType.WOUND
        assert loaded_hook.source_scene == "battle_intro"
        assert loaded_hook.text == "Scarred by dragon fire"
        assert loaded_hook.mechanical_key == "fire_resistance"

    def test_gamestate_round_trip_empty_hooks(self, tmp_path: Path):
        """GameState with hookless characters should round-trip cleanly."""
        from sidequest.game.state import GameState

        char = _make_character()
        state = GameState(characters=[char])

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert loaded.characters[0].hooks == []

    def test_gamestate_multiple_characters_with_hooks(self, tmp_path: Path):
        """Multiple characters with different hooks should all survive save/load."""
        from sidequest.game.character import HookType, NarrativeHook
        from sidequest.game.state import GameState

        char1 = _make_character(
            name="Aldric",
            hooks=[
                NarrativeHook(type=HookType.ORIGIN, source_scene="s1", text="From the Shades"),
            ],
        )
        char2 = _make_character(
            name="Brynn",
            hooks=[
                NarrativeHook(type=HookType.GOAL, source_scene="s2", text="Become Archchancellor"),
                NarrativeHook(type=HookType.SECRET, source_scene="s3", text="Can see Death"),
            ],
        )
        state = GameState(characters=[char1, char2])

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert len(loaded.characters[0].hooks) == 1
        assert len(loaded.characters[1].hooks) == 2
        assert loaded.characters[1].hooks[1].text == "Can see Death"


# ---------------------------------------------------------------------------
# AC4: Backward compatibility
# ---------------------------------------------------------------------------


class TestBackwardCompatibility:
    """Old saves without hooks field must load with empty hooks list."""

    def test_character_from_dict_without_hooks(self):
        """A Character dict missing 'hooks' should deserialize with hooks=[]."""
        data = {
            "name": "Vimes",
            "char_class": "Fighter",
            "race": "Human",
            "level": 5,
            "hp": 50,
            "max_hp": 50,
            "ac": 14,
        }
        char = Character.model_validate(data)
        assert char.hooks == []

    def test_character_from_json_without_hooks(self):
        """JSON string without hooks field should deserialize with hooks=[]."""
        json_str = json.dumps({
            "name": "Vimes",
            "char_class": "Fighter",
            "race": "Human",
            "level": 5,
            "hp": 50,
            "max_hp": 50,
            "ac": 14,
        })
        char = Character.model_validate_json(json_str)
        assert char.hooks == []

    def test_gamestate_load_old_format_without_hooks(self, tmp_path: Path):
        """A saved GameState file without hooks should load characters with hooks=[]."""
        old_save = {
            "characters": [
                {
                    "name": "Angua",
                    "char_class": "Ranger",
                    "race": "Human",
                    "level": 4,
                    "hp": 32,
                    "max_hp": 32,
                    "ac": 13,
                }
            ],
            "location": "The Watch House",
            "time_of_day": "night",
        }
        save_path = tmp_path / "old_save.json"
        save_path.write_text(json.dumps(old_save))

        from sidequest.game.state import GameState

        loaded = GameState.load(save_path)
        assert loaded.characters[0].hooks == []
        assert loaded.characters[0].name == "Angua"


# ---------------------------------------------------------------------------
# AC6: No mechanical behavior changes
# ---------------------------------------------------------------------------


class TestNoMechanicalChanges:
    """Adding hooks must not alter existing Character behavior."""

    def test_hp_calculation_unchanged_without_hooks(self):
        """HP auto-calculation should work the same with or without hooks."""
        char_no_hooks = Character(name="Test", char_class="Wizard", level=2)
        from sidequest.game.character import HookType, NarrativeHook

        hook = NarrativeHook(type=HookType.TRAIT, source_scene="s1", text="Bookish")
        char_with_hooks = Character(name="Test", char_class="Wizard", level=2, hooks=[hook])
        assert char_no_hooks.hp == char_with_hooks.hp
        assert char_no_hooks.max_hp == char_with_hooks.max_hp

    def test_name_validation_unchanged(self):
        """Name validation should still reject blank names."""
        with pytest.raises(ValueError):
            _make_character(name="")

        with pytest.raises(ValueError):
            _make_character(name="   ")

    def test_inventory_migration_unchanged(self):
        """Inventory migration should still work with hooks present."""
        from sidequest.game.character import HookType, NarrativeHook

        hook = NarrativeHook(type=HookType.POSSESSION, source_scene="s1", text="Family sword")
        char = _make_character(
            inventory=["Sword", "Shield"],
            hooks=[hook],
        )
        assert "Sword" in char.inventory.unstructured
        assert len(char.hooks) == 1


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases for robustness of the NarrativeHook model."""

    def test_duplicate_hook_types_allowed(self):
        """A character can have multiple hooks of the same type."""
        from sidequest.game.character import HookType, NarrativeHook

        hooks = [
            NarrativeHook(type=HookType.RELATIONSHIP, source_scene="s1", text="Friend of Carrot"),
            NarrativeHook(type=HookType.RELATIONSHIP, source_scene="s2", text="Enemy of Vimes"),
        ]
        char = _make_character(hooks=hooks)
        assert len(char.hooks) == 2
        assert all(h.type == HookType.RELATIONSHIP for h in char.hooks)

    def test_hook_with_empty_mechanical_key_string(self):
        """mechanical_key can be an empty string (distinct from None)."""
        from sidequest.game.character import HookType, NarrativeHook

        hook = NarrativeHook(
            type=HookType.TRAIT,
            source_scene="s1",
            text="Brave",
            mechanical_key="",
        )
        assert hook.mechanical_key == ""

    def test_hook_with_long_text(self):
        """Hooks with long text should be accepted without truncation."""
        from sidequest.game.character import HookType, NarrativeHook

        long_text = "A " * 500 + "very long backstory."
        hook = NarrativeHook(
            type=HookType.ORIGIN,
            source_scene="epic_intro",
            text=long_text,
        )
        assert hook.text == long_text

    def test_hook_json_includes_null_mechanical_key(self):
        """When mechanical_key is None, it should serialize as null."""
        from sidequest.game.character import HookType, NarrativeHook

        hook = NarrativeHook(
            type=HookType.GOAL,
            source_scene="quest_start",
            text="Defeat the dragon",
        )
        data = json.loads(hook.model_dump_json())
        assert data["mechanical_key"] is None
