"""Tests for the World Forge — scaffolding, axis config, draft management."""

from pathlib import Path

import pytest
import yaml

from sidequest.forge import (
    _build_generation_context,
    _save_draft,
    _slugify,
)
from sidequest.genre.models import (
    AxisConfig,
    AxisDefinition,
    Legend,
    Lore,
    TerrainScar,
    WorldConfig,
    WorldMeta,
)


class TestSlugify:
    def test_basic(self):
        assert _slugify("The Shattered Reach") == "the_shattered_reach"

    def test_apostrophes(self):
        assert _slugify("Dragon's Keep") == "dragons_keep"

    def test_hyphens(self):
        assert _slugify("Iron-Coast") == "iron_coast"

    def test_already_slug(self):
        assert _slugify("iron_coast") == "iron_coast"


class TestBuildGenerationContext:
    def test_with_axes(self):
        config = AxisConfig(
            definitions=[
                AxisDefinition(
                    id="comedy", name="Comedy", description="Humor level",
                    poles=["serious", "comedic"], default=0.3,
                ),
            ],
        )
        ctx = _build_generation_context(config, {"comedy": 0.9})
        assert "comedic" in ctx
        assert "TONE" in ctx

    def test_low_value_gets_first_pole(self):
        config = AxisConfig(
            definitions=[
                AxisDefinition(
                    id="gravity", name="Gravity", description="Weight",
                    poles=["light", "heavy"], default=0.5,
                ),
            ],
        )
        ctx = _build_generation_context(config, {"gravity": 0.1})
        assert "light" in ctx

    def test_mid_value_gets_balance(self):
        config = AxisConfig(
            definitions=[
                AxisDefinition(
                    id="outlook", name="Outlook", description="Mood",
                    poles=["bleak", "hopeful"], default=0.5,
                ),
            ],
        )
        ctx = _build_generation_context(config, {"outlook": 0.5})
        assert "Balance" in ctx

    def test_none_config(self):
        assert _build_generation_context(None, {}) == ""


class TestSaveDraft:
    def test_saves_world_yaml(self, tmp_path):
        world = WorldConfig(
            meta=WorldMeta(
                name="Test World",
                slug="test_world",
                description="A test.",
                axis_snapshot={"comedy": 0.5},
            ),
            lore=Lore(world_name="Test World"),
        )
        legends = [
            Legend(
                name="The Test",
                era="Now",
                summary="Testing happened.",
                terrain_scars=[
                    TerrainScar(type="crater", name="The Bug", description="A deep hole."),
                ],
            ),
        ]

        # Monkey-patch DRAFT_BASE for test
        import sidequest.forge as forge_module
        original = forge_module.DRAFT_BASE
        forge_module.DRAFT_BASE = tmp_path
        try:
            draft_dir = _save_draft(world, legends, "low_fantasy")
        finally:
            forge_module.DRAFT_BASE = original

        assert (draft_dir / "world.yaml").exists()
        assert (draft_dir / "lore.yaml").exists()
        assert (draft_dir / "legends.yaml").exists()

        # Verify YAML content
        world_data = yaml.safe_load((draft_dir / "world.yaml").read_text())
        assert world_data["name"] == "Test World"
        assert world_data["slug"] == "test_world"
        assert world_data["axis_snapshot"]["comedy"] == 0.5

        legends_data = yaml.safe_load((draft_dir / "legends.yaml").read_text())
        assert len(legends_data) == 1
        assert legends_data[0]["name"] == "The Test"

    def test_saves_cultures_when_present(self, tmp_path):
        from sidequest.genre.models import CultureConfig

        world = WorldConfig(
            meta=WorldMeta(name="Cultural World", slug="cultural"),
            lore=Lore(world_name="Cultural World"),
            cultures=[CultureConfig(name="TestCulture", description="A culture.")],
        )

        import sidequest.forge as forge_module
        original = forge_module.DRAFT_BASE
        forge_module.DRAFT_BASE = tmp_path
        try:
            draft_dir = _save_draft(world, [], "low_fantasy")
        finally:
            forge_module.DRAFT_BASE = original

        assert (draft_dir / "cultures.yaml").exists()
        cultures_data = yaml.safe_load((draft_dir / "cultures.yaml").read_text())
        assert cultures_data[0]["name"] == "TestCulture"
