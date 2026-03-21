"""Tests for operator tone command — RED phase for story 26-6.

The /tone command lets operators adjust tone axis values mid-session:
  /tone preset Pratchett   — apply a named preset
  /tone set comedy 0.8     — adjust a single axis
  /tone show               — display current axis values
"""

from __future__ import annotations

import pytest

from sidequest.game.state import GameState
from sidequest.genre.models import (
    AxisConfig,
    AxisDefinition,
    AxisPreset,
    AxisValue,
    GenrePack,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _axis_defs() -> list[AxisDefinition]:
    return [
        AxisDefinition(
            id="comedy",
            name="Comedy",
            description="serious vs comedic",
            poles=["serious", "comedic"],
            default=0.3,
        ),
        AxisDefinition(
            id="gravity",
            name="Gravity",
            description="light vs heavy",
            poles=["light", "heavy"],
            default=0.6,
        ),
        AxisDefinition(
            id="outlook",
            name="Outlook",
            description="bleak vs hopeful",
            poles=["bleak", "hopeful"],
            default=0.4,
        ),
    ]


def _presets() -> list[AxisPreset]:
    return [
        AxisPreset(
            name="Pratchett",
            description="Witty and warm",
            values={"comedy": 0.85, "gravity": 0.3, "outlook": 0.7},
        ),
        AxisPreset(
            name="Abercrombie",
            description="Dark and gritty",
            values={"comedy": 0.15, "gravity": 0.9, "outlook": 0.15},
        ),
        AxisPreset(
            name="Balanced",
            description="Middle ground",
            values={"comedy": 0.4, "gravity": 0.5, "outlook": 0.5},
        ),
    ]


def _axis_config() -> AxisConfig:
    return AxisConfig(
        definitions=_axis_defs(),
        modifiers={},
        presets=_presets(),
    )


def _state_with_axes() -> GameState:
    """GameState pre-loaded with default axis values."""
    state = GameState()
    state.axis_values = [
        AxisValue(axis_id="comedy", value=0.3),
        AxisValue(axis_id="gravity", value=0.6),
        AxisValue(axis_id="outlook", value=0.4),
    ]
    return state


# ---------------------------------------------------------------------------
# AC1: Module and handler importable
# ---------------------------------------------------------------------------


class TestToneCommandImport:
    """The tone command module exists and exposes the expected interface."""

    def test_import_tone_command_handler(self) -> None:
        from sidequest.slash_commands.tone import handle_tone

        assert callable(handle_tone)

    def test_import_register_tone_command(self) -> None:
        from sidequest.slash_commands.tone import register_tone_command

        assert callable(register_tone_command)

    def test_register_adds_tone_to_router(self) -> None:
        from sidequest.slash_commands.router import SlashCommandRouter
        from sidequest.slash_commands.tone import register_tone_command

        router = SlashCommandRouter()
        register_tone_command(router, _axis_config())

        result = router.match("/tone show")
        assert result is not None
        cmd_name, _ = result
        assert cmd_name == "tone"


# ---------------------------------------------------------------------------
# AC2: Preset selection — /tone preset <name>
# ---------------------------------------------------------------------------


class TestTonePresetSelection:
    """Operator can apply a named preset to GameState axis values."""

    def test_apply_valid_preset(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_preset

        state = _state_with_axes()
        result = handle_tone_preset(state, "Pratchett", _axis_config())

        assert isinstance(result, str)
        # Verify axis values were updated
        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.85
        assert vals["gravity"] == 0.3
        assert vals["outlook"] == 0.7

    def test_apply_preset_case_insensitive(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_preset

        state = _state_with_axes()
        result = handle_tone_preset(state, "pratchett", _axis_config())

        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.85

    def test_invalid_preset_name_rejected(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_preset

        state = _state_with_axes()
        result = handle_tone_preset(state, "Tolkien", _axis_config())

        assert "unknown" in result.lower() or "not found" in result.lower()
        # State unchanged
        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.3  # original default

    def test_preset_application_is_atomic(self) -> None:
        """All axes from preset are applied, not just some."""
        from sidequest.slash_commands.tone import handle_tone_preset

        state = _state_with_axes()
        handle_tone_preset(state, "Abercrombie", _axis_config())

        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.15
        assert vals["gravity"] == 0.9
        assert vals["outlook"] == 0.15

    def test_preset_response_mentions_preset_name(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_preset

        state = _state_with_axes()
        result = handle_tone_preset(state, "Pratchett", _axis_config())

        assert "pratchett" in result.lower()


# ---------------------------------------------------------------------------
# AC3: Manual adjustment — /tone set <axis> <value>
# ---------------------------------------------------------------------------


class TestToneManualAdjustment:
    """Operator can adjust individual axes by name."""

    def test_set_valid_axis_value(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_set

        state = _state_with_axes()
        result = handle_tone_set(state, "comedy", 0.8, _axis_config())

        assert isinstance(result, str)
        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.8
        # Other axes unchanged
        assert vals["gravity"] == 0.6
        assert vals["outlook"] == 0.4

    def test_set_boundary_zero(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_set

        state = _state_with_axes()
        result = handle_tone_set(state, "comedy", 0.0, _axis_config())

        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.0

    def test_set_boundary_one(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_set

        state = _state_with_axes()
        result = handle_tone_set(state, "comedy", 1.0, _axis_config())

        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 1.0

    def test_reject_negative_value(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_set

        state = _state_with_axes()
        result = handle_tone_set(state, "comedy", -0.1, _axis_config())

        assert "range" in result.lower() or "0.0" in result
        # State unchanged
        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.3

    def test_reject_value_above_one(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_set

        state = _state_with_axes()
        result = handle_tone_set(state, "comedy", 1.5, _axis_config())

        assert "range" in result.lower() or "1.0" in result
        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.3

    def test_reject_invalid_axis_name(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_set

        state = _state_with_axes()
        result = handle_tone_set(state, "whimsy", 0.5, _axis_config())

        assert "unknown" in result.lower() or "whimsy" in result.lower()
        # Suggest available axes
        assert "comedy" in result.lower() or "available" in result.lower()

    def test_set_axis_case_insensitive(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_set

        state = _state_with_axes()
        handle_tone_set(state, "Comedy", 0.9, _axis_config())

        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.9


# ---------------------------------------------------------------------------
# AC4: Current state display — /tone show
# ---------------------------------------------------------------------------


class TestToneShow:
    """Operator can query current axis values."""

    def test_show_returns_axis_info(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_show

        state = _state_with_axes()
        result = handle_tone_show(state, _axis_config())

        assert isinstance(result, str)
        # Should mention each axis
        assert "comedy" in result.lower()
        assert "gravity" in result.lower()
        assert "outlook" in result.lower()

    def test_show_includes_current_values(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_show

        state = _state_with_axes()
        result = handle_tone_show(state, _axis_config())

        assert "0.3" in result
        assert "0.6" in result
        assert "0.4" in result

    def test_show_includes_poles(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_show

        state = _state_with_axes()
        result = handle_tone_show(state, _axis_config())

        assert "serious" in result.lower()
        assert "comedic" in result.lower()

    def test_show_lists_available_presets(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_show

        state = _state_with_axes()
        result = handle_tone_show(state, _axis_config())

        assert "pratchett" in result.lower()
        assert "abercrombie" in result.lower()
        assert "balanced" in result.lower()


# ---------------------------------------------------------------------------
# AC5: State persistence — changes persist via apply_patch
# ---------------------------------------------------------------------------


class TestToneStatePersistence:
    """Axis adjustments update GameState so they persist on save."""

    def test_preset_updates_axis_values_in_state(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_preset

        state = _state_with_axes()
        handle_tone_preset(state, "Pratchett", _axis_config())

        # Verify axis_values list is updated (not replaced)
        assert len(state.axis_values) == 3
        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.85

    def test_set_updates_axis_values_in_state(self) -> None:
        from sidequest.slash_commands.tone import handle_tone_set

        state = _state_with_axes()
        handle_tone_set(state, "comedy", 0.75, _axis_config())

        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.75

    def test_empty_state_initializes_axis_values(self) -> None:
        """When state has no axis_values, setting one initializes the list."""
        from sidequest.slash_commands.tone import handle_tone_set

        state = GameState()  # empty axis_values
        assert len(state.axis_values) == 0

        handle_tone_set(state, "comedy", 0.5, _axis_config())

        assert len(state.axis_values) >= 1
        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.5

    def test_preset_on_empty_state_initializes_all_axes(self) -> None:
        """When state has no axis_values, preset creates them all."""
        from sidequest.slash_commands.tone import handle_tone_preset

        state = GameState()
        handle_tone_preset(state, "Pratchett", _axis_config())

        assert len(state.axis_values) == 3
        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.85
        assert vals["gravity"] == 0.3
        assert vals["outlook"] == 0.7


# ---------------------------------------------------------------------------
# AC6: Validation and error handling
# ---------------------------------------------------------------------------


class TestToneValidation:
    """Invalid inputs produce helpful error messages."""

    def test_no_subcommand_shows_help(self) -> None:
        """Bare /tone with no args shows usage help."""
        from sidequest.slash_commands.tone import handle_tone

        state = _state_with_axes()
        result = handle_tone(state, "", _axis_config())

        assert isinstance(result, str)
        assert "preset" in result.lower() or "set" in result.lower() or "show" in result.lower()

    def test_unknown_subcommand(self) -> None:
        from sidequest.slash_commands.tone import handle_tone

        state = _state_with_axes()
        result = handle_tone(state, "explode", _axis_config())

        assert "unknown" in result.lower() or "invalid" in result.lower()

    def test_preset_missing_name(self) -> None:
        """'/tone preset' with no name shows available presets."""
        from sidequest.slash_commands.tone import handle_tone

        state = _state_with_axes()
        result = handle_tone(state, "preset", _axis_config())

        assert "pratchett" in result.lower() or "available" in result.lower()

    def test_set_missing_value(self) -> None:
        """'/tone set comedy' with no value shows error."""
        from sidequest.slash_commands.tone import handle_tone

        state = _state_with_axes()
        result = handle_tone(state, "set comedy", _axis_config())

        assert "value" in result.lower() or "usage" in result.lower()

    def test_set_non_numeric_value(self) -> None:
        """'/tone set comedy abc' rejects non-numeric value."""
        from sidequest.slash_commands.tone import handle_tone

        state = _state_with_axes()
        result = handle_tone(state, "set comedy abc", _axis_config())

        assert "number" in result.lower() or "numeric" in result.lower() or "invalid" in result.lower()


# ---------------------------------------------------------------------------
# AC6 continued: Graceful degradation
# ---------------------------------------------------------------------------


class TestToneGracefulDegradation:
    """Command degrades gracefully when genre/axes config is missing."""

    def test_no_axes_config(self) -> None:
        """When AxisConfig is None, command returns helpful error."""
        from sidequest.slash_commands.tone import handle_tone

        state = _state_with_axes()
        result = handle_tone(state, "show", None)

        assert isinstance(result, str)
        assert "no" in result.lower() and "ax" in result.lower()

    def test_empty_definitions(self) -> None:
        """AxisConfig with no definitions returns helpful error."""
        from sidequest.slash_commands.tone import handle_tone

        state = _state_with_axes()
        empty_config = AxisConfig(definitions=[], modifiers={}, presets=[])
        result = handle_tone(state, "show", empty_config)

        assert isinstance(result, str)
        assert "no" in result.lower()

    def test_no_presets_available(self) -> None:
        """When no presets defined, listing presets says so."""
        from sidequest.slash_commands.tone import handle_tone_show

        state = _state_with_axes()
        no_presets_config = AxisConfig(
            definitions=_axis_defs(), modifiers={}, presets=[]
        )
        result = handle_tone_show(state, no_presets_config)

        assert "no preset" in result.lower() or "none" in result.lower()


# ---------------------------------------------------------------------------
# Integration: /tone dispatched through SlashCommandRouter
# ---------------------------------------------------------------------------


class TestToneRouterIntegration:
    """The tone command works end-to-end through the router."""

    def test_dispatch_tone_show(self) -> None:
        from sidequest.slash_commands.router import SlashCommandRouter
        from sidequest.slash_commands.tone import register_tone_command

        router = SlashCommandRouter()
        register_tone_command(router, _axis_config())

        state = _state_with_axes()
        match = router.match("/tone show")
        assert match is not None
        cmd, args = match
        result = router.dispatch(cmd, args, state)

        assert "comedy" in result.lower()

    def test_dispatch_tone_preset(self) -> None:
        from sidequest.slash_commands.router import SlashCommandRouter
        from sidequest.slash_commands.tone import register_tone_command

        router = SlashCommandRouter()
        register_tone_command(router, _axis_config())

        state = _state_with_axes()
        match = router.match("/tone preset Pratchett")
        assert match is not None
        cmd, args = match
        result = router.dispatch(cmd, args, state)

        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.85

    def test_dispatch_tone_set(self) -> None:
        from sidequest.slash_commands.router import SlashCommandRouter
        from sidequest.slash_commands.tone import register_tone_command

        router = SlashCommandRouter()
        register_tone_command(router, _axis_config())

        state = _state_with_axes()
        match = router.match("/tone set comedy 0.9")
        assert match is not None
        cmd, args = match
        router.dispatch(cmd, args, state)

        vals = {av.axis_id: av.value for av in state.axis_values}
        assert vals["comedy"] == 0.9
