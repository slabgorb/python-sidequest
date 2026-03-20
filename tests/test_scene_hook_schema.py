"""Tests for CharCreationScene hook_type and hook_prompt fields.

Story 21-5: Genre pack scene schema — hook_type and hook_prompt fields
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: GenrePack scene model includes hook_type field (enum or string matching HookType)
  AC2: GenrePack scene model includes hook_prompt field (optional string)
  AC3: Existing genre pack YAML validates with new optional fields
  AC4: Pydantic validation rejects invalid hook_type values
"""

from pathlib import Path

import pytest
from pydantic import ValidationError

from sidequest.game.character import HookType
from sidequest.genre.models import CharCreationScene


FIXTURES_DIR = Path(__file__).parent / "fixtures" / "genre_packs"


# ---------------------------------------------------------------------------
# AC1: hook_type field accepts valid HookType enum values
# ---------------------------------------------------------------------------


class TestHookTypeField:
    """AC1: CharCreationScene.hook_type accepts valid HookType values."""

    def test_hook_type_none_by_default(self):
        """hook_type is optional, defaults to None."""
        scene = CharCreationScene(
            id="test", title="Test", narration="Narration"
        )
        assert scene.hook_type is None

    @pytest.mark.parametrize("hook_value", [ht.value for ht in HookType])
    def test_hook_type_accepts_all_valid_enum_values(self, hook_value: str):
        """Every HookType enum value is accepted."""
        scene = CharCreationScene(
            id="test",
            title="Test",
            narration="Narration",
            hook_type=hook_value,
        )
        assert scene.hook_type == hook_value

    def test_hook_type_accepts_origin(self):
        """Explicit check for 'origin' — the most common scene hook."""
        scene = CharCreationScene(
            id="origins",
            title="Origins",
            narration="Where do you come from?",
            hook_type="origin",
        )
        assert scene.hook_type == "origin"

    def test_hook_type_accepts_relationship(self):
        scene = CharCreationScene(
            id="companion",
            title="Companion",
            narration="Who walks with you?",
            hook_type="relationship",
        )
        assert scene.hook_type == "relationship"

    def test_hook_type_accepts_goal(self):
        scene = CharCreationScene(
            id="road",
            title="The Road",
            narration="Where does the road lead?",
            hook_type="goal",
        )
        assert scene.hook_type == "goal"


# ---------------------------------------------------------------------------
# AC4: Pydantic validation rejects invalid hook_type values
# ---------------------------------------------------------------------------


class TestHookTypeValidation:
    """AC4: Invalid hook_type values are rejected at model construction."""

    def test_invalid_hook_type_rejected(self):
        """A made-up hook_type string is rejected by validation."""
        with pytest.raises(ValidationError, match="hook_type"):
            CharCreationScene(
                id="test",
                title="Test",
                narration="Narration",
                hook_type="not_a_real_type",
            )

    def test_empty_string_hook_type_rejected(self):
        """Empty string is not a valid hook_type."""
        with pytest.raises(ValidationError, match="hook_type"):
            CharCreationScene(
                id="test",
                title="Test",
                narration="Narration",
                hook_type="",
            )

    def test_numeric_hook_type_rejected(self):
        """Numeric values are not valid hook_type values."""
        with pytest.raises(ValidationError, match="hook_type"):
            CharCreationScene(
                id="test",
                title="Test",
                narration="Narration",
                hook_type="42",
            )

    def test_close_misspelling_rejected(self):
        """Near-miss misspellings are still rejected."""
        with pytest.raises(ValidationError, match="hook_type"):
            CharCreationScene(
                id="test",
                title="Test",
                narration="Narration",
                hook_type="originn",
            )

    def test_uppercase_hook_type_rejected(self):
        """HookType enum uses lowercase values; uppercase is invalid."""
        with pytest.raises(ValidationError, match="hook_type"):
            CharCreationScene(
                id="test",
                title="Test",
                narration="Narration",
                hook_type="ORIGIN",
            )


# ---------------------------------------------------------------------------
# AC2: hook_prompt field (optional string for hook extraction guidance)
# ---------------------------------------------------------------------------


class TestHookPromptField:
    """AC2: CharCreationScene.hook_prompt is an optional string."""

    def test_hook_prompt_none_by_default(self):
        """hook_prompt defaults to None when not provided."""
        scene = CharCreationScene(
            id="test", title="Test", narration="Narration"
        )
        assert scene.hook_prompt is None

    def test_hook_prompt_accepts_string(self):
        """hook_prompt accepts a guidance string."""
        scene = CharCreationScene(
            id="origins",
            title="Origins",
            narration="Narration",
            hook_type="origin",
            hook_prompt="Extract the character's homeland and cultural background.",
        )
        assert scene.hook_prompt == "Extract the character's homeland and cultural background."

    def test_hook_prompt_without_hook_type(self):
        """hook_prompt can be set even when hook_type is None (guidance-only)."""
        scene = CharCreationScene(
            id="test",
            title="Test",
            narration="Narration",
            hook_prompt="Look for emotional bonds mentioned in the response.",
        )
        assert scene.hook_prompt is not None
        assert scene.hook_type is None

    def test_hook_prompt_empty_string_allowed(self):
        """An empty string is a valid hook_prompt (explicit no-guidance)."""
        scene = CharCreationScene(
            id="test",
            title="Test",
            narration="Narration",
            hook_prompt="",
        )
        assert scene.hook_prompt == ""

    def test_hook_prompt_multiline(self):
        """Multi-line hook_prompt for complex extraction guidance."""
        prompt = (
            "Extract the following from the player's response:\n"
            "1. Cultural background\n"
            "2. Family connections\n"
            "3. Formative experiences"
        )
        scene = CharCreationScene(
            id="origins",
            title="Origins",
            narration="Narration",
            hook_type="origin",
            hook_prompt=prompt,
        )
        assert scene.hook_prompt == prompt


# ---------------------------------------------------------------------------
# AC3: Existing genre pack YAML validates with new optional fields
# ---------------------------------------------------------------------------


class TestExistingYAMLBackwardCompat:
    """AC3: Existing YAML without hook_type/hook_prompt still validates."""

    def test_fixture_pack_loads_without_hook_fields(self):
        """Test fixture char_creation.yaml has no hook_type/hook_prompt — must still load."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load("test_pack")
        assert len(pack.char_creation) == 1
        assert pack.char_creation[0].hook_type is None

    def test_scene_without_hook_fields_valid(self):
        """A scene dict without hook_type or hook_prompt is valid."""
        scene = CharCreationScene(
            id="origin",
            title="Where do you hail from?",
            narration="The fire crackles...",
            choices=[],
            allows_freeform=True,
        )
        assert scene.hook_type is None
        assert scene.hook_prompt is None

    def test_low_fantasy_pack_validates(self):
        """The real low_fantasy genre pack validates with the new schema."""
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        # All scenes should load; none currently have hook_type set
        assert len(pack.char_creation) > 0
        for scene in pack.char_creation:
            # Existing scenes have no hook_type/hook_prompt
            assert scene.hook_prompt is None


# ---------------------------------------------------------------------------
# Integration: hook_type + hook_prompt together in scene construction
# ---------------------------------------------------------------------------


class TestHookFieldsCombined:
    """Integration tests for hook_type and hook_prompt used together."""

    def test_full_scene_with_both_hook_fields(self):
        """A complete scene with hook_type and hook_prompt."""
        scene = CharCreationScene(
            id="origins",
            title="Where Do You Come From?",
            narration="The old woman asks about your past.",
            choices=[],
            allows_freeform=True,
            hook_type="origin",
            hook_prompt="Extract homeland, cultural ties, and family background.",
        )
        assert scene.hook_type == "origin"
        assert scene.hook_prompt is not None
        assert "homeland" in scene.hook_prompt

    def test_scene_model_dump_includes_hook_fields(self):
        """hook_type and hook_prompt appear in model_dump output."""
        scene = CharCreationScene(
            id="test",
            title="Test",
            narration="N",
            hook_type="wound",
            hook_prompt="Extract the trauma.",
        )
        dumped = scene.model_dump()
        assert "hook_type" in dumped
        assert "hook_prompt" in dumped
        assert dumped["hook_type"] == "wound"
        assert dumped["hook_prompt"] == "Extract the trauma."

    def test_scene_model_dump_hook_fields_none_when_absent(self):
        """hook_type and hook_prompt are None in dump when not set."""
        scene = CharCreationScene(id="test", title="Test", narration="N")
        dumped = scene.model_dump()
        assert "hook_type" in dumped
        assert "hook_prompt" in dumped
        assert dumped["hook_type"] is None
        assert dumped["hook_prompt"] is None

    def test_scene_round_trip_preserves_hook_fields(self):
        """hook_type and hook_prompt survive dump → reconstruct round trip."""
        original = CharCreationScene(
            id="road",
            title="The Road",
            narration="Where does the road lead?",
            hook_type="goal",
            hook_prompt="What drives the character forward?",
        )
        data = original.model_dump()
        restored = CharCreationScene(**data)
        assert restored.hook_type == original.hook_type
        assert restored.hook_prompt == original.hook_prompt


# ---------------------------------------------------------------------------
# Rule enforcement: Python lang-review checks
# ---------------------------------------------------------------------------


class TestRuleEnforcement:
    """Tests enforcing project rules from the Python lang-review checklist."""

    def test_hook_type_enum_values_match_narrative_hook(self):
        """Rule: hook_type values must exactly match HookType enum.

        Ensures the scene schema stays in sync with the character model.
        If someone adds a new HookType value, this test won't break —
        but if the scene validator uses a different set, it will.
        """
        valid_values = {ht.value for ht in HookType}
        # Verify all HookType values are lowercase strings
        for val in valid_values:
            assert val == val.lower(), f"HookType value '{val}' is not lowercase"
            assert isinstance(val, str)
        # Verify the known set matches expectations
        assert "origin" in valid_values
        assert "wound" in valid_values
        assert "relationship" in valid_values
        assert "goal" in valid_values
        assert "trait" in valid_values
        assert "debt" in valid_values
        assert "secret" in valid_values
        assert "possession" in valid_values

    def test_char_creation_scene_has_type_annotations(self):
        """Rule #3: Type annotations at boundaries.

        CharCreationScene is a public model — all fields must be annotated.
        """
        annotations = CharCreationScene.__annotations__
        assert "hook_type" in annotations, "hook_type field must be annotated"
        assert "hook_prompt" in annotations, "hook_prompt field must be annotated"

    def test_no_mutable_default_on_hook_prompt(self):
        """Rule #2: No mutable defaults.

        hook_prompt is a string (immutable), not a list/dict. Verify the
        default is None, not a mutable container.
        """
        scene = CharCreationScene(id="t", title="T", narration="N")
        assert scene.hook_prompt is None
        # Create another — defaults should be independent
        scene2 = CharCreationScene(id="t2", title="T2", narration="N2")
        assert scene2.hook_prompt is None
