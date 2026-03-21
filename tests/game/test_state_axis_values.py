"""Tests for axis values in GameState.

Story 26-2: Axis values in GameState

GameState gains an axis_values field (list[AxisValue]) that stores the current
tone/style configuration for a session. Values are initialized from GenrePack
axis defaults, updated via apply_patch(), and survive save/load round-trips.

Acceptance criteria:
  AC1: GameState initialized with GenrePack axis defaults
  AC2: apply_patch() with axis_values performs partial merge by axis_id
  AC3: Save/load round-trip preserves axis_values
"""

from __future__ import annotations

from pathlib import Path

import pytest

from sidequest.game.state import GameState
from sidequest.genre.models import (
    AxisConfig,
    AxisDefinition,
    AxisValue,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_axis_definitions() -> list[AxisDefinition]:
    """Three axes mimicking a low_fantasy genre pack."""
    return [
        AxisDefinition(
            id="comedy",
            name="Comedy",
            description="How comedic the tone is",
            poles=["serious", "comedic"],
            default=0.7,
        ),
        AxisDefinition(
            id="gravity",
            name="Gravity",
            description="Weight of consequences",
            poles=["light", "heavy"],
            default=0.5,
        ),
        AxisDefinition(
            id="outlook",
            name="Outlook",
            description="General world outlook",
            poles=["grim", "hopeful"],
            default=0.5,
        ),
    ]


def _axis_values_from_definitions(
    definitions: list[AxisDefinition],
) -> list[AxisValue]:
    """Build AxisValue list from definitions using their defaults."""
    return [
        AxisValue(axis_id=defn.id, value=defn.default)
        for defn in definitions
    ]


def _make_genre_pack_with_axes() -> GenrePack:
    """Minimal GenrePack with axis definitions."""
    return GenrePack(
        meta=PackMeta(name="test", version="0.1.0", description="test pack"),
        lore=Lore(world_name="Test World"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        axes=AxisConfig(definitions=_make_axis_definitions()),
    )


# ---------------------------------------------------------------------------
# AC-1: Initialization from defaults
# ---------------------------------------------------------------------------


class TestAxisValuesInitialization:
    """GameState.axis_values populated from GenrePack axis defaults."""

    def test_axis_values_from_genre_pack_defaults(self) -> None:
        """axis_values contains one AxisValue per axis definition with default values."""
        definitions = _make_axis_definitions()
        axis_values = _axis_values_from_definitions(definitions)
        state = GameState(axis_values=axis_values)

        assert len(state.axis_values) == 3

        by_id = {av.axis_id: av.value for av in state.axis_values}
        assert by_id["comedy"] == pytest.approx(0.7)
        assert by_id["gravity"] == pytest.approx(0.5)
        assert by_id["outlook"] == pytest.approx(0.5)

    def test_axis_values_default_empty(self) -> None:
        """GameState with no axis_values defaults to an empty list."""
        state = GameState()
        assert state.axis_values == []

    def test_axis_values_are_axis_value_instances(self) -> None:
        """Each element in axis_values is an AxisValue model instance."""
        definitions = _make_axis_definitions()
        axis_values = _axis_values_from_definitions(definitions)
        state = GameState(axis_values=axis_values)

        for av in state.axis_values:
            assert isinstance(av, AxisValue)
            assert isinstance(av.axis_id, str)
            assert isinstance(av.value, float)


# ---------------------------------------------------------------------------
# AC-2: apply_patch partial update
# ---------------------------------------------------------------------------


class TestAxisValuesApplyPatch:
    """apply_patch merges axis_values by axis_id."""

    def _make_state_with_axes(self) -> GameState:
        """GameState pre-populated with three axes."""
        return GameState(
            axis_values=[
                AxisValue(axis_id="comedy", value=0.2),
                AxisValue(axis_id="gravity", value=0.8),
                AxisValue(axis_id="outlook", value=0.5),
            ]
        )

    def test_partial_update_changes_only_specified_axes(self) -> None:
        """Patching comedy=0.9 leaves gravity and outlook unchanged."""
        state = self._make_state_with_axes()

        state.apply_patch({
            "axis_values": [{"axis_id": "comedy", "value": 0.9}],
        })

        by_id = {av.axis_id: av.value for av in state.axis_values}
        assert by_id["comedy"] == pytest.approx(0.9)
        assert by_id["gravity"] == pytest.approx(0.8)
        assert by_id["outlook"] == pytest.approx(0.5)

    def test_update_multiple_axes_at_once(self) -> None:
        """Patching two axes simultaneously merges both."""
        state = self._make_state_with_axes()

        state.apply_patch({
            "axis_values": [
                {"axis_id": "comedy", "value": 0.1},
                {"axis_id": "outlook", "value": 0.9},
            ],
        })

        by_id = {av.axis_id: av.value for av in state.axis_values}
        assert by_id["comedy"] == pytest.approx(0.1)
        assert by_id["gravity"] == pytest.approx(0.8)
        assert by_id["outlook"] == pytest.approx(0.9)

    def test_patch_with_empty_axis_values_is_noop(self) -> None:
        """An empty axis_values list in the patch changes nothing."""
        state = self._make_state_with_axes()
        original = {av.axis_id: av.value for av in state.axis_values}

        state.apply_patch({"axis_values": []})

        after = {av.axis_id: av.value for av in state.axis_values}
        assert after == original

    def test_patch_rejects_out_of_bounds_value(self) -> None:
        """Patching with value > 1.0 must raise ValidationError."""
        from pydantic import ValidationError

        state = self._make_state_with_axes()

        with pytest.raises(ValidationError):
            state.apply_patch({
                "axis_values": [{"axis_id": "comedy", "value": 5.0}],
            })

        # Value must remain unchanged
        by_id = {av.axis_id: av.value for av in state.axis_values}
        assert by_id["comedy"] == pytest.approx(0.2)

    def test_patch_rejects_negative_value(self) -> None:
        """Patching with value < 0.0 must raise ValidationError."""
        from pydantic import ValidationError

        state = self._make_state_with_axes()

        with pytest.raises(ValidationError):
            state.apply_patch({
                "axis_values": [{"axis_id": "comedy", "value": -0.5}],
            })

        by_id = {av.axis_id: av.value for av in state.axis_values}
        assert by_id["comedy"] == pytest.approx(0.2)

    def test_patch_without_axis_values_key_is_noop(self) -> None:
        """A patch dict with no axis_values key doesn't touch existing values."""
        state = self._make_state_with_axes()
        original = {av.axis_id: av.value for av in state.axis_values}

        state.apply_patch({"location": "tavern"})

        after = {av.axis_id: av.value for av in state.axis_values}
        assert after == original


# ---------------------------------------------------------------------------
# AC-3: Save/load round-trip
# ---------------------------------------------------------------------------


class TestAxisValuesSaveLoad:
    """axis_values survive JSON serialization round-trip."""

    def test_save_load_preserves_axis_values(self, tmp_path: Path) -> None:
        """Save and reload GameState — axis_values are identical."""
        state = GameState(
            axis_values=[
                AxisValue(axis_id="comedy", value=0.3),
                AxisValue(axis_id="gravity", value=0.6),
            ]
        )

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert len(loaded.axis_values) == 2
        by_id = {av.axis_id: av.value for av in loaded.axis_values}
        assert by_id["comedy"] == pytest.approx(0.3)
        assert by_id["gravity"] == pytest.approx(0.6)

    def test_save_load_empty_axis_values(self, tmp_path: Path) -> None:
        """Empty axis_values round-trips as empty list."""
        state = GameState()
        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert loaded.axis_values == []

    def test_axis_values_in_json_output(self) -> None:
        """to_json includes axis_values in the serialized output."""
        state = GameState(
            axis_values=[
                AxisValue(axis_id="comedy", value=0.7),
            ]
        )
        json_str = state.to_json()
        assert "axis_values" in json_str
        assert "comedy" in json_str
        assert "0.7" in json_str
