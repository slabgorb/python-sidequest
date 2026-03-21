"""Tests for Genre Alignment Axes — data model and loader.

Story 26-1: Axis definition data model and loader
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Loader discovers and parses axes.yaml into GenrePack.axes
  AC2: Backward compatibility — missing axes.yaml → empty/default axes
  AC3: Validation — modifier keys must match definition pole names
  AC4: Validation — preset axis ids must exist in definitions
  AC5: Validation — axis ids must be unique
  AC6: Float bounds validation (0.0–1.0 for default and preset values)
  AC7: Poles constraint — exactly 2 strings
"""

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from sidequest.genre.models import (
    AxisConfig,
    AxisDefinition,
    AxisPreset,
)
from sidequest.genre import GenrePackLoader


FIXTURES_DIR = Path(__file__).parent / "fixtures" / "genre_packs"


def _make_axis(
    *,
    id: str = "gravity",
    name: str = "Gravity",
    description: str = "How grounded the world feels",
    poles: list[str] | None = None,
    default: float = 0.5,
    genre_specific: bool = False,
) -> dict:
    """Helper to build a valid axis definition dict."""
    return {
        "id": id,
        "name": name,
        "description": description,
        "poles": poles if poles is not None else ["high", "low"],
        "default": default,
        "genre_specific": genre_specific,
    }


def _make_axes_yaml(
    *,
    definitions: list[dict] | None = None,
    modifiers: dict | None = None,
    presets: list[dict] | None = None,
) -> dict:
    """Helper to build a valid axes.yaml structure."""
    return {
        "definitions": definitions or [_make_axis()],
        "modifiers": modifiers or {},
        "presets": presets or [],
    }


def _write_axes_yaml(pack_dir: Path, data: dict) -> None:
    """Write axes.yaml into a genre pack directory."""
    (pack_dir / "axes.yaml").write_text(yaml.dump(data), encoding="utf-8")


# ---------------------------------------------------------------------------
# AC1: Loader discovers and parses axes.yaml
# ---------------------------------------------------------------------------


class TestAxesLoading:
    """AC1: GenrePackLoader loads axes.yaml into GenrePack.axes."""

    def test_axes_field_populated(self, tmp_path: Path):
        """axes.yaml is loaded into GenrePack.axes."""
        pack_dir = _create_minimal_pack(tmp_path, "test_axes")
        axes_data = _make_axes_yaml()
        _write_axes_yaml(pack_dir, axes_data)

        loader = GenrePackLoader(tmp_path)
        pack = loader.load("test_axes")

        assert pack.axes is not None
        assert isinstance(pack.axes, AxisConfig)

    def test_definitions_parsed(self, tmp_path: Path):
        """axes.definitions contains AxisDefinition objects."""
        pack_dir = _create_minimal_pack(tmp_path, "test_axes")
        axes_data = _make_axes_yaml(
            definitions=[
                _make_axis(id="gravity", poles=["high", "low"]),
                _make_axis(id="whimsy", name="Whimsy", poles=["serious", "silly"]),
            ]
        )
        _write_axes_yaml(pack_dir, axes_data)

        loader = GenrePackLoader(tmp_path)
        pack = loader.load("test_axes")

        assert len(pack.axes.definitions) == 2
        assert isinstance(pack.axes.definitions[0], AxisDefinition)
        assert pack.axes.definitions[0].id == "gravity"
        assert pack.axes.definitions[1].id == "whimsy"

    def test_modifiers_parsed(self, tmp_path: Path):
        """axes.modifiers maps axis_id → {pole_name: text}."""
        pack_dir = _create_minimal_pack(tmp_path, "test_axes")
        axes_data = _make_axes_yaml(
            definitions=[_make_axis(id="gravity", poles=["high", "low"])],
            modifiers={
                "gravity": {
                    "high": "The world is serious and grounded.",
                    "low": "Physics are loose and magical.",
                }
            },
        )
        _write_axes_yaml(pack_dir, axes_data)

        loader = GenrePackLoader(tmp_path)
        pack = loader.load("test_axes")

        assert "gravity" in pack.axes.modifiers
        assert pack.axes.modifiers["gravity"]["high"] == "The world is serious and grounded."

    def test_presets_parsed(self, tmp_path: Path):
        """axes.presets contains AxisPreset objects."""
        pack_dir = _create_minimal_pack(tmp_path, "test_axes")
        axes_data = _make_axes_yaml(
            definitions=[_make_axis(id="gravity")],
            presets=[
                {
                    "name": "pratchett",
                    "description": "Discworld-style humorous fantasy",
                    "values": {"gravity": 0.3},
                }
            ],
        )
        _write_axes_yaml(pack_dir, axes_data)

        loader = GenrePackLoader(tmp_path)
        pack = loader.load("test_axes")

        assert len(pack.axes.presets) == 1
        assert isinstance(pack.axes.presets[0], AxisPreset)
        assert pack.axes.presets[0].name == "pratchett"
        assert pack.axes.presets[0].values["gravity"] == 0.3


# ---------------------------------------------------------------------------
# AC2: Backward compatibility — missing axes.yaml
# ---------------------------------------------------------------------------


class TestAxesBackwardCompatibility:
    """AC2: Missing axes.yaml results in empty/default axes."""

    def test_missing_axes_yaml_no_error(self, tmp_path: Path):
        """Pack without axes.yaml loads without error."""
        _create_minimal_pack(tmp_path, "no_axes")

        loader = GenrePackLoader(tmp_path)
        loader.load("no_axes")  # Should not raise — axes is optional

    def test_missing_axes_yaml_default_value(self, tmp_path: Path):
        """Pack without axes.yaml has axes set to default (None or empty AxisConfig)."""
        _create_minimal_pack(tmp_path, "no_axes")

        loader = GenrePackLoader(tmp_path)
        pack = loader.load("no_axes")

        # axes should be None or an empty AxisConfig
        if pack.axes is not None:
            assert len(pack.axes.definitions) == 0
            assert len(pack.axes.modifiers) == 0
            assert len(pack.axes.presets) == 0

    def test_other_fields_still_load(self, tmp_path: Path):
        """Other genre pack fields load normally when axes.yaml missing."""
        _create_minimal_pack(tmp_path, "no_axes")

        loader = GenrePackLoader(tmp_path)
        pack = loader.load("no_axes")

        assert pack.meta.name == "Test Pack"
        assert pack.lore.world_name == "Test World"


# ---------------------------------------------------------------------------
# AC3: Validation — modifier keys match definition pole names
# ---------------------------------------------------------------------------


class TestModifierKeyValidation:
    """AC3: Modifier keys must match the axis's pole names."""

    def test_valid_modifier_keys(self, tmp_path: Path):
        """Modifier keys matching poles should pass validation."""
        pack_dir = _create_minimal_pack(tmp_path, "test_axes")
        axes_data = _make_axes_yaml(
            definitions=[_make_axis(id="gravity", poles=["high", "low"])],
            modifiers={
                "gravity": {
                    "high": "Serious tone",
                    "low": "Light tone",
                }
            },
        )
        _write_axes_yaml(pack_dir, axes_data)

        loader = GenrePackLoader(tmp_path)
        loader.load("test_axes")  # Should not raise

    def test_wrong_modifier_keys_raises(self, tmp_path: Path):
        """Modifier keys not matching poles should raise ValidationError."""
        pack_dir = _create_minimal_pack(tmp_path, "test_axes")
        axes_data = _make_axes_yaml(
            definitions=[_make_axis(id="gravity", poles=["high", "low"])],
            modifiers={
                "gravity": {
                    "high": "Serious tone",
                    "wrong": "This key doesn't match a pole",
                }
            },
        )
        _write_axes_yaml(pack_dir, axes_data)

        loader = GenrePackLoader(tmp_path)
        with pytest.raises((ValidationError, ValueError)):
            loader.load("test_axes")

    def test_modifier_for_unknown_axis_raises(self, tmp_path: Path):
        """Modifier referencing an axis not in definitions should raise."""
        pack_dir = _create_minimal_pack(tmp_path, "test_axes")
        axes_data = _make_axes_yaml(
            definitions=[_make_axis(id="gravity", poles=["high", "low"])],
            modifiers={
                "nonexistent": {
                    "high": "Nope",
                    "low": "Nope",
                }
            },
        )
        _write_axes_yaml(pack_dir, axes_data)

        loader = GenrePackLoader(tmp_path)
        with pytest.raises((ValidationError, ValueError)):
            loader.load("test_axes")


# ---------------------------------------------------------------------------
# AC4: Validation — preset axis ids must exist in definitions
# ---------------------------------------------------------------------------


class TestPresetAxisValidation:
    """AC4: Preset values must reference defined axis ids."""

    def test_valid_preset_references(self, tmp_path: Path):
        """Preset referencing only defined axes should pass."""
        pack_dir = _create_minimal_pack(tmp_path, "test_axes")
        axes_data = _make_axes_yaml(
            definitions=[
                _make_axis(id="gravity"),
                _make_axis(id="whimsy", poles=["serious", "silly"]),
            ],
            presets=[
                {
                    "name": "balanced",
                    "description": "Even keel",
                    "values": {"gravity": 0.5, "whimsy": 0.5},
                }
            ],
        )
        _write_axes_yaml(pack_dir, axes_data)

        loader = GenrePackLoader(tmp_path)
        loader.load("test_axes")  # Should not raise

    def test_preset_references_undefined_axis_raises(self, tmp_path: Path):
        """Preset referencing undefined axis should raise ValidationError."""
        pack_dir = _create_minimal_pack(tmp_path, "test_axes")
        axes_data = _make_axes_yaml(
            definitions=[_make_axis(id="gravity")],
            presets=[
                {
                    "name": "broken",
                    "description": "References nonexistent axis",
                    "values": {"gravity": 0.3, "nonexistent": 0.5},
                }
            ],
        )
        _write_axes_yaml(pack_dir, axes_data)

        loader = GenrePackLoader(tmp_path)
        with pytest.raises((ValidationError, ValueError)):
            loader.load("test_axes")


# ---------------------------------------------------------------------------
# AC5: Validation — axis ids must be unique
# ---------------------------------------------------------------------------


class TestAxisIdUniqueness:
    """AC5: Duplicate axis ids should raise ValidationError."""

    def test_unique_ids_pass(self, tmp_path: Path):
        """Distinct axis ids should pass validation."""
        pack_dir = _create_minimal_pack(tmp_path, "test_axes")
        axes_data = _make_axes_yaml(
            definitions=[
                _make_axis(id="gravity"),
                _make_axis(id="whimsy", poles=["serious", "silly"]),
            ]
        )
        _write_axes_yaml(pack_dir, axes_data)

        loader = GenrePackLoader(tmp_path)
        loader.load("test_axes")  # Should not raise

    def test_duplicate_ids_raises(self, tmp_path: Path):
        """Two definitions with same id should raise ValidationError."""
        pack_dir = _create_minimal_pack(tmp_path, "test_axes")
        axes_data = _make_axes_yaml(
            definitions=[
                _make_axis(id="gravity"),
                _make_axis(id="gravity", name="Gravity Duplicate"),
            ]
        )
        _write_axes_yaml(pack_dir, axes_data)

        loader = GenrePackLoader(tmp_path)
        with pytest.raises((ValidationError, ValueError)):
            loader.load("test_axes")


# ---------------------------------------------------------------------------
# AC6: Float bounds validation (0.0–1.0)
# ---------------------------------------------------------------------------


class TestFloatBoundsValidation:
    """AC6: default and preset values must be in [0.0, 1.0]."""

    def test_default_at_bounds(self):
        """Default values at 0.0 and 1.0 should be valid."""
        axis_low = AxisDefinition(**_make_axis(default=0.0))
        assert axis_low.default == 0.0

        axis_high = AxisDefinition(**_make_axis(default=1.0))
        assert axis_high.default == 1.0

    def test_default_above_1_raises(self):
        """Default > 1.0 should raise ValidationError."""
        with pytest.raises(ValidationError):
            AxisDefinition(**_make_axis(default=1.5))

    def test_default_below_0_raises(self):
        """Default < 0.0 should raise ValidationError."""
        with pytest.raises(ValidationError):
            AxisDefinition(**_make_axis(default=-0.1))

    def test_preset_value_above_1_raises(self):
        """Preset value > 1.0 should raise ValidationError."""
        with pytest.raises(ValidationError):
            AxisPreset(
                name="broken",
                description="Bad value",
                values={"gravity": 1.5},
            )

    def test_preset_value_below_0_raises(self):
        """Preset value < 0.0 should raise ValidationError."""
        with pytest.raises(ValidationError):
            AxisPreset(
                name="broken",
                description="Bad value",
                values={"gravity": -0.1},
            )

    def test_preset_valid_values(self):
        """Preset values in [0.0, 1.0] should pass."""
        preset = AxisPreset(
            name="valid",
            description="Good values",
            values={"gravity": 0.0, "whimsy": 1.0, "magic": 0.5},
        )
        assert preset.values["gravity"] == 0.0
        assert preset.values["whimsy"] == 1.0


# ---------------------------------------------------------------------------
# AC7: Poles constraint — exactly 2 strings
# ---------------------------------------------------------------------------


class TestPolesConstraint:
    """AC7: poles must contain exactly 2 strings."""

    def test_two_poles_valid(self):
        """Exactly 2 poles should pass validation."""
        axis = AxisDefinition(**_make_axis(poles=["high", "low"]))
        assert axis.poles == ["high", "low"]

    def test_one_pole_raises(self):
        """Only 1 pole should raise ValidationError."""
        with pytest.raises(ValidationError):
            AxisDefinition(**_make_axis(poles=["only_one"]))

    def test_three_poles_raises(self):
        """3 poles should raise ValidationError."""
        with pytest.raises(ValidationError):
            AxisDefinition(**_make_axis(poles=["a", "b", "c"]))

    def test_zero_poles_raises(self):
        """Empty poles list should raise ValidationError."""
        with pytest.raises(ValidationError):
            AxisDefinition(**_make_axis(poles=[]))


# ---------------------------------------------------------------------------
# Model unit tests (not loader-dependent)
# ---------------------------------------------------------------------------


class TestAxisDefinitionModel:
    """Unit tests for AxisDefinition Pydantic model."""

    def test_valid_axis_definition(self):
        """A well-formed AxisDefinition should parse correctly."""
        axis = AxisDefinition(**_make_axis())
        assert axis.id == "gravity"
        assert axis.name == "Gravity"
        assert axis.description == "How grounded the world feels"
        assert axis.poles == ["high", "low"]
        assert axis.default == 0.5
        assert axis.genre_specific is False

    def test_genre_specific_flag(self):
        """genre_specific=True should be preserved."""
        axis = AxisDefinition(**_make_axis(genre_specific=True))
        assert axis.genre_specific is True

    def test_missing_id_raises(self):
        """id is required."""
        data = _make_axis()
        del data["id"]
        with pytest.raises(ValidationError):
            AxisDefinition(**data)

    def test_missing_name_raises(self):
        """name is required."""
        data = _make_axis()
        del data["name"]
        with pytest.raises(ValidationError):
            AxisDefinition(**data)


class TestAxisPresetModel:
    """Unit tests for AxisPreset Pydantic model."""

    def test_valid_preset(self):
        """A well-formed AxisPreset should parse correctly."""
        preset = AxisPreset(
            name="pratchett",
            description="Discworld-style humorous fantasy",
            values={"gravity": 0.3, "whimsy": 0.8},
        )
        assert preset.name == "pratchett"
        assert preset.values["gravity"] == 0.3

    def test_missing_name_raises(self):
        """name is required."""
        with pytest.raises(ValidationError):
            AxisPreset(description="No name", values={"gravity": 0.5})

    def test_missing_description_raises(self):
        """description is required."""
        with pytest.raises(ValidationError):
            AxisPreset(name="test", values={"gravity": 0.5})

    def test_empty_values_valid(self):
        """Empty values dict should be valid."""
        preset = AxisPreset(name="blank", description="No axes set", values={})
        assert preset.values == {}


class TestAxisConfigModel:
    """Unit tests for AxisConfig container model."""

    def test_empty_config(self):
        """AxisConfig with all defaults should work."""
        config = AxisConfig()
        assert config.definitions == []
        assert config.modifiers == {}
        assert config.presets == []

    def test_full_config(self):
        """AxisConfig with all fields populated."""
        config = AxisConfig(
            definitions=[AxisDefinition(**_make_axis())],
            modifiers={"gravity": {"high": "Serious", "low": "Playful"}},
            presets=[
                AxisPreset(
                    name="test",
                    description="Test preset",
                    values={"gravity": 0.5},
                )
            ],
        )
        assert len(config.definitions) == 1
        assert "gravity" in config.modifiers
        assert len(config.presets) == 1


class TestGenrePackAxesField:
    """GenrePack should have an axes field."""

    def test_genre_pack_has_axes_field(self, tmp_path: Path):
        """GenrePack model should accept an axes field."""
        _create_minimal_pack(tmp_path, "test_axes")
        loader = GenrePackLoader(tmp_path)
        pack = loader.load("test_axes")
        # axes field should exist (even if None or empty)
        assert hasattr(pack, "axes")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _create_minimal_pack(base_dir: Path, pack_name: str) -> Path:
    """Create a minimal valid genre pack directory for testing."""
    pack_dir = base_dir / pack_name
    pack_dir.mkdir(parents=True, exist_ok=True)

    # Required files
    (pack_dir / "pack.yaml").write_text(
        yaml.dump({
            "name": "Test Pack",
            "version": "1.0.0",
            "description": "A test genre pack",
            "min_sidequest_version": "0.1.0",
        })
    )
    (pack_dir / "lore.yaml").write_text(
        yaml.dump({"world_name": "Test World", "history": "Test lore"})
    )
    (pack_dir / "rules.yaml").write_text(
        yaml.dump({"stat_generation": "point_buy"})
    )
    (pack_dir / "prompts.yaml").write_text(
        yaml.dump({"narrator": "Test narrator prompt"})
    )

    return pack_dir


# --- Tests for axis preset utility functions ---


class TestAxisPresetUtilities:
    """Tests for default_axis_values, axis_values_from_preset, axis_values_from_snapshot."""

    @pytest.fixture
    def axis_config(self):
        return AxisConfig(
            definitions=[
                AxisDefinition(id="comedy", name="Comedy", description="test", poles=["serious", "comedic"], default=0.3),
                AxisDefinition(id="gravity", name="Gravity", description="test", poles=["light", "heavy"], default=0.6),
            ],
            presets=[
                AxisPreset(name="Pratchett", description="Witty", values={"comedy": 0.85, "gravity": 0.3}),
                AxisPreset(name="Abercrombie", description="Dark", values={"comedy": 0.15, "gravity": 0.9}),
            ],
        )

    def test_default_axis_values(self, axis_config):
        from sidequest.genre.axes import default_axis_values

        vals = default_axis_values(axis_config)
        assert len(vals) == 2
        by_id = {v.axis_id: v.value for v in vals}
        assert by_id["comedy"] == 0.3
        assert by_id["gravity"] == 0.6

    def test_default_axis_values_none_config(self):
        from sidequest.genre.axes import default_axis_values

        assert default_axis_values(None) == []

    def test_axis_values_from_preset(self, axis_config):
        from sidequest.genre.axes import axis_values_from_preset

        vals = axis_values_from_preset("Pratchett", axis_config)
        assert vals is not None
        by_id = {v.axis_id: v.value for v in vals}
        assert by_id["comedy"] == 0.85
        assert by_id["gravity"] == 0.3

    def test_axis_values_from_preset_case_insensitive(self, axis_config):
        from sidequest.genre.axes import axis_values_from_preset

        vals = axis_values_from_preset("pratchett", axis_config)
        assert vals is not None

    def test_axis_values_from_preset_not_found(self, axis_config):
        from sidequest.genre.axes import axis_values_from_preset

        assert axis_values_from_preset("nonexistent", axis_config) is None

    def test_axis_values_from_snapshot(self, axis_config):
        from sidequest.genre.axes import axis_values_from_snapshot

        snapshot = {"comedy": 0.5, "gravity": 0.7}
        vals = axis_values_from_snapshot(snapshot, axis_config)
        by_id = {v.axis_id: v.value for v in vals}
        assert by_id["comedy"] == 0.5
        assert by_id["gravity"] == 0.7

    def test_axis_values_from_snapshot_uses_defaults_for_missing(self, axis_config):
        from sidequest.genre.axes import axis_values_from_snapshot

        snapshot = {"comedy": 0.9}  # gravity missing
        vals = axis_values_from_snapshot(snapshot, axis_config)
        by_id = {v.axis_id: v.value for v in vals}
        assert by_id["comedy"] == 0.9
        assert by_id["gravity"] == 0.6  # default
