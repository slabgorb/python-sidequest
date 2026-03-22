"""Tests for renderer data models.

Story 3-1: Renderer abstraction and async game loop
RED phase — these tests define the data models for the render pipeline.

Models:
  - RenderTier: enum of 6 image tiers with distinct latency/quality tradeoffs
  - StageCue: backend-agnostic render request (what to draw)
  - RenderResult: render output (where the image is, how long it took)

Acceptance criteria covered:
  AC1: RenderTier enum has exactly 6 tiers matching epic spec
  AC2: StageCue is a Pydantic model with required tier/subject and optional fields
  AC3: RenderResult is a Pydantic model capturing image path, dimensions, timing
  AC4: Both models serialize to JSON and back with full fidelity
"""

from pathlib import Path

import pytest
from pydantic import ValidationError

from sidequest.renderer.models import RenderResult, RenderTier, StageCue


# ---------------------------------------------------------------------------
# AC1: RenderTier enum
# ---------------------------------------------------------------------------


class TestRenderTier:
    """RenderTier enum has exactly 5 tiers from the epic spec."""

    def test_has_tactical_sketch(self):
        assert RenderTier.TACTICAL_SKETCH == "tactical_sketch"

    def test_has_scene_illustration(self):
        assert RenderTier.SCENE_ILLUSTRATION == "scene_illustration"

    def test_has_portrait(self):
        assert RenderTier.PORTRAIT == "portrait"

    def test_has_landscape(self):
        assert RenderTier.LANDSCAPE == "landscape"

    def test_has_cartography(self):
        assert RenderTier.CARTOGRAPHY == "cartography"

    def test_exactly_seven_tiers(self):
        assert len(RenderTier) == 7

    def test_tier_is_string_enum(self):
        """Tiers are string enums for JSON serialization."""
        assert isinstance(RenderTier.TACTICAL_SKETCH, str)


# ---------------------------------------------------------------------------
# AC2: StageCue model
# ---------------------------------------------------------------------------


class TestStageCueRequired:
    """StageCue requires tier and subject."""

    def test_minimal_cue(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A grizzled dwarf")
        assert cue.tier == RenderTier.PORTRAIT
        assert cue.subject == "A grizzled dwarf"

    def test_tier_is_required(self):
        with pytest.raises(ValidationError):
            StageCue(subject="A dwarf")  # type: ignore[call-arg]

    def test_subject_is_required(self):
        with pytest.raises(ValidationError):
            StageCue(tier=RenderTier.PORTRAIT)  # type: ignore[call-arg]


class TestStageCueDefaults:
    """StageCue optional fields have sensible defaults."""

    def test_mood_defaults_empty(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        assert cue.mood == ""

    def test_location_defaults_empty(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        assert cue.location == ""

    def test_characters_defaults_empty_list(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        assert cue.characters == []

    def test_tags_defaults_empty_list(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        assert cue.tags == []

    def test_seed_defaults_none(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        assert cue.seed is None

    def test_metadata_defaults_empty_dict(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        assert cue.metadata == {}


class TestStageCueFullCreation:
    """StageCue with all fields populated."""

    def test_full_cue(self):
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A tavern brawl",
            mood="chaotic",
            location="The Rusty Anchor",
            characters=["Brokk", "Elda"],
            tags=["action", "indoor", "firelight"],
            seed=42,
            metadata={"style": "oil_painting"},
        )
        assert cue.tier == RenderTier.SCENE_ILLUSTRATION
        assert cue.subject == "A tavern brawl"
        assert cue.mood == "chaotic"
        assert cue.location == "The Rusty Anchor"
        assert cue.characters == ["Brokk", "Elda"]
        assert cue.tags == ["action", "indoor", "firelight"]
        assert cue.seed == 42
        assert cue.metadata == {"style": "oil_painting"}


# ---------------------------------------------------------------------------
# AC3: RenderResult model
# ---------------------------------------------------------------------------


class TestRenderResultRequired:
    """RenderResult requires all fields (no optional fields in result)."""

    def test_minimal_result(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        result = RenderResult(
            image_path=Path("/tmp/render_001.png"),
            width=512,
            height=512,
            generation_time_ms=1500,
            tier=RenderTier.PORTRAIT,
            cue=cue,
            worker="sdxl",
        )
        assert result.image_path == Path("/tmp/render_001.png")
        assert result.width == 512
        assert result.height == 512
        assert result.generation_time_ms == 1500
        assert result.tier == RenderTier.PORTRAIT
        assert result.cue is cue
        assert result.worker == "sdxl"

    def test_image_path_is_required(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        with pytest.raises(ValidationError):
            RenderResult(  # type: ignore[call-arg]
                width=512,
                height=512,
                generation_time_ms=0,
                tier=RenderTier.PORTRAIT,
                cue=cue,
                worker="null",
            )

    def test_worker_is_required(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        with pytest.raises(ValidationError):
            RenderResult(  # type: ignore[call-arg]
                image_path=Path("/dev/null"),
                width=0,
                height=0,
                generation_time_ms=0,
                tier=RenderTier.PORTRAIT,
                cue=cue,
            )


class TestRenderResultValues:
    """RenderResult captures meaningful values from different tiers."""

    def test_null_renderer_result(self):
        """NullRenderer produces zero-dimension, zero-time results."""
        cue = StageCue(tier=RenderTier.TACTICAL_SKETCH, subject="Battle grid")
        result = RenderResult(
            image_path=Path("/dev/null"),
            width=0,
            height=0,
            generation_time_ms=0,
            tier=RenderTier.TACTICAL_SKETCH,
            cue=cue,
            worker="null",
        )
        assert result.width == 0
        assert result.height == 0
        assert result.generation_time_ms == 0
        assert result.worker == "null"

    def test_result_preserves_cue(self):
        """RenderResult contains the original StageCue for traceability."""
        cue = StageCue(
            tier=RenderTier.LANDSCAPE,
            subject="Misty mountains",
            mood="epic",
            tags=["mountains", "mist"],
        )
        result = RenderResult(
            image_path=Path("/tmp/landscape.png"),
            width=1024,
            height=768,
            generation_time_ms=30000,
            tier=RenderTier.LANDSCAPE,
            cue=cue,
            worker="flux",
        )
        assert result.cue.subject == "Misty mountains"
        assert result.cue.mood == "epic"
        assert result.cue.tags == ["mountains", "mist"]


# ---------------------------------------------------------------------------
# AC4: JSON serialization round-trip
# ---------------------------------------------------------------------------


class TestStageCueSerialization:
    """StageCue serializes to JSON and back with full fidelity."""

    def test_json_round_trip(self):
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A tavern brawl",
            mood="chaotic",
            location="The Rusty Anchor",
            characters=["Brokk", "Elda"],
            tags=["action", "indoor"],
            seed=42,
            metadata={"style": "oil_painting"},
        )
        raw = cue.model_dump_json()
        restored = StageCue.model_validate_json(raw)
        assert restored == cue

    def test_dict_round_trip(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        data = cue.model_dump()
        restored = StageCue.model_validate(data)
        assert restored == cue

    def test_tier_serializes_as_string(self):
        cue = StageCue(tier=RenderTier.CARTOGRAPHY, subject="World map")
        data = cue.model_dump()
        assert data["tier"] == "cartography"


class TestRenderResultSerialization:
    """RenderResult serializes to JSON and back with full fidelity."""

    def test_json_round_trip(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        result = RenderResult(
            image_path=Path("/tmp/render.png"),
            width=512,
            height=512,
            generation_time_ms=1500,
            tier=RenderTier.PORTRAIT,
            cue=cue,
            worker="sdxl",
        )
        raw = result.model_dump_json()
        restored = RenderResult.model_validate_json(raw)
        assert restored.image_path == result.image_path
        assert restored.width == result.width
        assert restored.cue == result.cue
        assert restored.worker == result.worker

    def test_dict_round_trip(self):
        cue = StageCue(tier=RenderTier.TACTICAL_SKETCH, subject="Grid")
        result = RenderResult(
            image_path=Path("/dev/null"),
            width=0,
            height=0,
            generation_time_ms=0,
            tier=RenderTier.TACTICAL_SKETCH,
            cue=cue,
            worker="null",
        )
        data = result.model_dump()
        restored = RenderResult.model_validate(data)
        assert restored.generation_time_ms == 0
        assert restored.tier == RenderTier.TACTICAL_SKETCH
