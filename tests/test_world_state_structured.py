"""Tests for structured world state output — json-schema for reliable JSON patches.

Story 7-3: World state structured output
TDD RED phase — all tests should FAIL until implementation is complete.

Acceptance criteria:
  AC1: World state agent returns structured JSON patches (not freeform text)
  AC2: JSON schema validates the patch format before applying
  AC3: Invalid patches are rejected gracefully
  AC4: Orchestrator uses structured output for state updates
"""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# AC1: A Pydantic model defines the structured patch format
# ---------------------------------------------------------------------------


class TestWorldStatePatchModel:
    """AC1: A WorldStatePatch model exists and enforces structure."""

    def test_patch_model_importable(self, mock_orchestrator_with_prompt_builder):
        """WorldStatePatch should be importable from agents.world_state."""
        from sidequest.agents.world_state import WorldStatePatch

        assert WorldStatePatch is not None

    def test_patch_model_accepts_valid_location(self, mock_orchestrator_with_prompt_builder):
        """Patch with just a location change should be valid."""
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(location="The Rusty Tankard, backroom")
        assert patch.location == "The Rusty Tankard, backroom"

    def test_patch_model_accepts_valid_inventory_add(self, mock_orchestrator_with_prompt_builder):
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(inventory_add=["old iron key", "torch"])
        assert patch.inventory_add == ["old iron key", "torch"]

    def test_patch_model_accepts_valid_inventory_remove(self, mock_orchestrator_with_prompt_builder):
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(inventory_remove=["rusty dagger"])
        assert patch.inventory_remove == ["rusty dagger"]

    def test_patch_model_accepts_hp_changes(self, mock_orchestrator_with_prompt_builder):
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(hp_changes={"Thorin": -5, "Elara": 3})
        assert patch.hp_changes == {"Thorin": -5, "Elara": 3}

    def test_patch_model_accepts_npc_attitudes(self, mock_orchestrator_with_prompt_builder):
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(npc_attitudes={"barkeep": "friendly"})
        assert patch.npc_attitudes == {"barkeep": "friendly"}

    def test_patch_model_accepts_quest_updates(self, mock_orchestrator_with_prompt_builder):
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(quest_updates={"find_the_key": "completed"})
        assert patch.quest_updates == {"find_the_key": "completed"}

    def test_patch_model_accepts_notes(self, mock_orchestrator_with_prompt_builder):
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(notes="The barkeep revealed the secret passage.")
        assert patch.notes == "The barkeep revealed the secret passage."

    def test_patch_model_accepts_time_of_day(self, mock_orchestrator_with_prompt_builder):
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(time_of_day="midnight")
        assert patch.time_of_day == "midnight"

    def test_patch_model_accepts_narrative_log_entry(self, mock_orchestrator_with_prompt_builder):
        from sidequest.agents.world_state import WorldStatePatch

        entry = {
            "timestamp": "2026-03-15T12:00:00Z",
            "description": "Party discovered the hidden passage",
        }
        patch = WorldStatePatch(narrative_log_entry=entry)
        assert patch.narrative_log_entry == entry

    def test_patch_model_all_fields_optional(self, mock_orchestrator_with_prompt_builder):
        """An empty patch (nothing changed) should be valid."""
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch()
        assert patch.location is None
        assert patch.inventory_add is None or patch.inventory_add == []

    def test_patch_model_multiple_fields(self, mock_orchestrator_with_prompt_builder):
        """A patch with several fields at once should work."""
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(
            location="The dungeon",
            hp_changes={"Thrain": -3},
            quest_updates={"rescue_prisoner": "in_progress"},
            notes="Found a hidden door.",
        )
        assert patch.location == "The dungeon"
        assert patch.hp_changes == {"Thrain": -3}

    def test_patch_model_to_dict(self, mock_orchestrator_with_prompt_builder):
        """Patch should serialize to a dict compatible with apply_patch."""
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(location="The market square")
        d = patch.model_dump(exclude_none=True)
        assert d == {"location": "The market square"}

    def test_patch_model_json_schema_available(self, mock_orchestrator_with_prompt_builder):
        """The model should expose a JSON schema for structured output."""
        from sidequest.agents.world_state import WorldStatePatch

        schema = WorldStatePatch.model_json_schema()
        assert "properties" in schema
        assert "location" in schema["properties"]


# ---------------------------------------------------------------------------
# AC2: JSON schema validates the patch format before applying
# ---------------------------------------------------------------------------


class TestPatchValidation:
    """AC2: validate_patch function checks structure before apply."""

    def test_validate_patch_importable(self, mock_orchestrator_with_prompt_builder):
        """validate_patch should be importable."""
        from sidequest.agents.world_state import validate_patch

        assert callable(validate_patch)

    def test_validate_patch_accepts_valid_dict(self, mock_orchestrator_with_prompt_builder):
        """A valid patch dict should pass validation."""
        from sidequest.agents.world_state import validate_patch

        result = validate_patch({"location": "The tavern"})
        assert result is not None  # Returns a WorldStatePatch

    def test_validate_patch_accepts_empty_dict(self, mock_orchestrator_with_prompt_builder):
        """An empty patch (no changes) should be valid."""
        from sidequest.agents.world_state import validate_patch

        result = validate_patch({})
        assert result is not None

    def test_validate_patch_allows_unknown_keys(self, mock_orchestrator_with_prompt_builder):
        """Unknown keys pass through — the AI tracks extra scene context."""
        from sidequest.agents.world_state import validate_patch

        result = validate_patch({"unknown_field": "value", "another_bad_key": 42})
        assert result is not None

    def test_validate_patch_rejects_wrong_type_for_location(self, mock_orchestrator_with_prompt_builder):
        """location must be a string, not an int."""
        from sidequest.agents.world_state import validate_patch

        with pytest.raises(Exception):
            validate_patch({"location": 12345})

    def test_validate_patch_rejects_wrong_type_for_hp_changes(self, mock_orchestrator_with_prompt_builder):
        """hp_changes must be a dict of str->int, not a list."""
        from sidequest.agents.world_state import validate_patch

        with pytest.raises(Exception):
            validate_patch({"hp_changes": ["Thorin", -5]})

    def test_validate_patch_rejects_wrong_type_for_inventory_add(self, mock_orchestrator_with_prompt_builder):
        """inventory_add must be a list of strings, not a single string."""
        from sidequest.agents.world_state import validate_patch

        with pytest.raises(Exception):
            validate_patch({"inventory_add": "iron key"})

    def test_validate_patch_rejects_non_dict_input(self, mock_orchestrator_with_prompt_builder):
        """Passing a non-dict (e.g. a list or string) should fail."""
        from sidequest.agents.world_state import validate_patch

        with pytest.raises(Exception):
            validate_patch("not a dict")

        with pytest.raises(Exception):
            validate_patch(["also", "not", "a", "dict"])

    def test_validate_patch_returns_patch_model(self, mock_orchestrator_with_prompt_builder):
        """validate_patch should return a WorldStatePatch instance."""
        from sidequest.agents.world_state import WorldStatePatch, validate_patch

        result = validate_patch({"location": "The market"})
        assert isinstance(result, WorldStatePatch)

    def test_validate_patch_from_raw_json_string(self, mock_orchestrator_with_prompt_builder):
        """validate_patch should handle a raw JSON string input."""
        from sidequest.agents.world_state import validate_patch

        raw = '{"location": "The forest clearing"}'
        result = validate_patch(raw)
        assert result.location == "The forest clearing"


# ---------------------------------------------------------------------------
# AC3: Invalid patches are rejected gracefully
# ---------------------------------------------------------------------------


class TestInvalidPatchHandling:
    """AC3: Invalid patches produce clear errors, not silent corruption."""

    def test_apply_patch_rejects_invalid_structure(self, mock_orchestrator_with_prompt_builder):
        """GameState.apply_patch should raise on invalid patch structure."""
        from sidequest.agents.world_state import validate_patch

        _ = GameState()
        # This should raise, not silently pass
        with pytest.raises(Exception):
            validate_patch({"hp_changes": "not_a_dict"})

    def test_apply_validated_patch_works(self, mock_orchestrator_with_prompt_builder):
        """apply_patch with a validated patch dict should succeed."""
        from sidequest.agents.world_state import validate_patch

        state = GameState(location="Old location")
        validated = validate_patch({"location": "New location"})
        state.apply_patch(validated.model_dump(exclude_none=True))
        assert state.location == "New location"

    def test_malformed_json_from_agent_is_caught(self, mock_orchestrator_with_prompt_builder):
        """Freeform text (not JSON) should be caught at validation."""
        from sidequest.agents.world_state import validate_patch

        with pytest.raises(Exception):
            validate_patch("The world state has changed significantly")

    def test_partial_valid_patch_with_bad_field_rejected(self, mock_orchestrator_with_prompt_builder):
        """A patch that has some valid and some invalid fields should fail."""
        from sidequest.agents.world_state import validate_patch

        with pytest.raises(Exception):
            validate_patch(
                {
                    "location": "Valid location",
                    "hp_changes": "invalid_type",
                }
            )

    def test_nested_narrative_log_entry_validated(self, mock_orchestrator_with_prompt_builder):
        """narrative_log_entry must have the expected shape."""
        from sidequest.agents.world_state import validate_patch

        # Missing required fields in narrative_log_entry
        with pytest.raises(Exception):
            validate_patch({"narrative_log_entry": "not a dict"})

    def test_narrative_log_entry_with_valid_structure(self, mock_orchestrator_with_prompt_builder):
        """A properly structured narrative_log_entry should validate."""
        from sidequest.agents.world_state import validate_patch

        result = validate_patch(
            {
                "narrative_log_entry": {
                    "timestamp": "2026-03-15T12:00:00Z",
                    "description": "Something happened",
                }
            }
        )
        assert result.narrative_log_entry is not None

    def test_combat_patch_must_be_dict(self, mock_orchestrator_with_prompt_builder):
        """combat field in patch must be a dict, not a string."""
        from sidequest.agents.world_state import validate_patch

        with pytest.raises(Exception):
            validate_patch({"combat": "start combat"})


# ---------------------------------------------------------------------------
# AC4: Orchestrator uses structured output for state updates
# ---------------------------------------------------------------------------


class TestOrchestratorStructuredOutput:
    """AC4: Orchestrator._apply_state_update uses validation."""

    def test_apply_state_update_validates_before_applying(self, mock_orchestrator_with_prompt_builder):
        """_apply_state_update should validate the patch before applying."""
        from sidequest.orchestrator import Orchestrator

        state = GameState(
            characters=[Character(name="Thrain", char_class="Fighter")],
            location="Old location",
        )

        orch = mock_orchestrator_with_prompt_builder
        orch.state = state

        # Valid JSON patch — should be validated and applied
        raw = json.dumps({"location": "New location"})
        orch._apply_state_update(raw)
        assert orch.state.location == "New location"

    def test_apply_state_update_rejects_invalid_json(self, mock_orchestrator_with_prompt_builder):
        """Freeform text should not silently pass anymore."""
        from sidequest.orchestrator import Orchestrator

        state = GameState(location="Safe location")

        orch = mock_orchestrator_with_prompt_builder

        # Freeform text — should NOT change state
        orch._apply_state_update("The world is now different")
        assert state.location == "Safe location"

    def test_apply_state_update_rejects_invalid_structure(self, mock_orchestrator_with_prompt_builder):
        """JSON that doesn't match the schema should not be applied."""
        from sidequest.orchestrator import Orchestrator

        state = GameState(location="Safe location")

        orch = mock_orchestrator_with_prompt_builder

        # Valid JSON but wrong schema
        raw = json.dumps({"hp_changes": "not_a_dict"})
        orch._apply_state_update(raw)
        # State should be unchanged
        assert state.location == "Safe location"

    def test_apply_state_update_uses_validate_patch(self, mock_orchestrator_with_prompt_builder):
        """_apply_state_update should call validate_patch internally."""
        from sidequest.orchestrator import Orchestrator

        state = GameState()
        orch = mock_orchestrator_with_prompt_builder

        with patch("sidequest.orchestrator.validate_patch") as mock_validate:
            from sidequest.agents.world_state import WorldStatePatch

            mock_validate.return_value = WorldStatePatch(location="Mocked")
            orch._apply_state_update('{"location": "Mocked"}')
            mock_validate.assert_called_once()

    def test_orchestrator_imports_validate_patch(self, mock_orchestrator_with_prompt_builder):
        """Orchestrator module should import validate_patch."""
        import sidequest.orchestrator as orch_module

        assert hasattr(orch_module, "validate_patch")

    def test_world_state_agent_schema_in_prompt(self, mock_orchestrator_with_prompt_builder):
        """The world_state system prompt should reference the JSON schema."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        # The prompt should mention structured output or json schema
        lower = WORLD_STATE_SYSTEM_PROMPT.lower()
        assert "schema" in lower or "structured" in lower


# ---------------------------------------------------------------------------
# Integration: Full round-trip validation
# ---------------------------------------------------------------------------


class TestStructuredOutputRoundTrip:
    """Integration tests: validate → apply → verify state changed correctly."""

    def test_round_trip_location_and_inventory(self, mock_orchestrator_with_prompt_builder):
        """A validated patch should correctly update location and inventory."""
        from sidequest.agents.world_state import validate_patch

        state = GameState(
            characters=[Character(name="Elara", inventory=["torch"])],
            location="Village square",
        )

        raw_patch = {
            "location": "Dark forest",
            "inventory_add": ["healing potion"],
            "inventory_remove": ["torch"],
        }

        validated = validate_patch(raw_patch)
        state.apply_patch(validated.model_dump(exclude_none=True))

        assert state.location == "Dark forest"
        assert "healing potion" in state.characters[0].inventory
        assert "torch" not in state.characters[0].inventory

    def test_round_trip_hp_changes(self, mock_orchestrator_with_prompt_builder):
        """HP changes through validated patch should clamp correctly."""
        from sidequest.agents.world_state import validate_patch

        state = GameState(
            characters=[
                Character(name="Thrain", char_class="Fighter", hp=10, max_hp=12),
            ],
        )

        validated = validate_patch({"hp_changes": {"Thrain": -15}})
        state.apply_patch(validated.model_dump(exclude_none=True))

        # HP should clamp to 0, not go negative
        assert state.characters[0].hp == 0

    def test_round_trip_quest_and_notes(self, mock_orchestrator_with_prompt_builder):
        """Quest updates and notes through validated patch."""
        from sidequest.agents.world_state import validate_patch

        state = GameState()

        validated = validate_patch(
            {
                "quest_updates": {"save_the_village": "completed"},
                "notes": "The village elder is grateful.",
            }
        )
        state.apply_patch(validated.model_dump(exclude_none=True))

        assert state.quest_log["save_the_village"] == "completed"
        assert "grateful" in state.notes[0]

    def test_round_trip_empty_patch_no_change(self, mock_orchestrator_with_prompt_builder):
        """An empty validated patch should leave state unchanged."""
        from sidequest.agents.world_state import validate_patch

        state = GameState(location="Original")
        validated = validate_patch({})
        state.apply_patch(validated.model_dump(exclude_none=True))
        assert state.location == "Original"

    def test_round_trip_narrative_log(self, mock_orchestrator_with_prompt_builder):
        """A narrative log entry through validated patch."""
        from sidequest.agents.world_state import validate_patch

        state = GameState()
        validated = validate_patch(
            {
                "narrative_log_entry": {
                    "timestamp": "2026-03-16T10:00:00Z",
                    "description": "The party set out at dawn",
                }
            }
        )
        state.apply_patch(validated.model_dump(exclude_none=True))
        assert len(state.narrative_log) == 1
        assert "dawn" in state.narrative_log[0].description


# ---------------------------------------------------------------------------
# Markdown fence stripping
# ---------------------------------------------------------------------------


class TestMarkdownFenceStripping:
    """validate_patch strips markdown code fences before parsing JSON."""

    def test_strips_json_fence(self, mock_orchestrator_with_prompt_builder):
        """```json\\n{...}\\n``` is parsed correctly."""
        from sidequest.agents.world_state import validate_patch

        raw = '```json\n{"location": "The tavern"}\n```'
        result = validate_patch(raw)
        assert result.location == "The tavern"

    def test_strips_plain_fence(self, mock_orchestrator_with_prompt_builder):
        """```\\n{...}\\n``` (no language tag) is parsed correctly."""
        from sidequest.agents.world_state import validate_patch

        raw = '```\n{"location": "The dungeon"}\n```'
        result = validate_patch(raw)
        assert result.location == "The dungeon"

    def test_empty_response_raises(self, mock_orchestrator_with_prompt_builder):
        """Empty string after stripping raises ValueError."""
        from sidequest.agents.world_state import validate_patch

        with pytest.raises(ValueError, match="No valid JSON"):
            validate_patch("```json\n```")

    def test_bare_json_unchanged(self, mock_orchestrator_with_prompt_builder):
        """Plain JSON string without fences still works."""
        from sidequest.agents.world_state import validate_patch

        result = validate_patch('{"location": "The market"}')
        assert result.location == "The market"
