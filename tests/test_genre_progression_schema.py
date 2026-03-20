"""Tests for genre pack progression schema — AffinityDefinition, WealthTier, ProgressionConfig.

Story 24-2: Genre pack progression schema
TDD RED phase — these tests should FAIL until implementation is complete.

Acceptance criteria:
  AC1: Pydantic models defined and importable
  AC2: GenrePack has progression field
  AC3: Loader handles progression.yaml
  AC4: low_fantasy progression data loads and validates
"""

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from sidequest.genre.models import (
    AffinityDefinition,
    GenrePack,
    ProgressionConfig,
    WealthTier,
)
from sidequest.genre.loader import GenrePackLoader


# ---------------------------------------------------------------------------
# AC1: Pydantic models defined and importable
# ---------------------------------------------------------------------------


class TestAffinityDefinition:
    """AC1: AffinityDefinition model with correct fields."""

    def test_valid_construction(self):
        aff = AffinityDefinition(
            name="Iron",
            description="Combat prowess",
            triggers=["strikes", "blocks"],
            tier_thresholds=[5, 12, 25],
        )
        assert aff.name == "Iron"
        assert aff.description == "Combat prowess"
        assert aff.triggers == ["strikes", "blocks"]
        assert aff.tier_thresholds == [5, 12, 25]

    def test_tier_thresholds_too_short_raises(self):
        """tier_thresholds must be exactly 3 elements."""
        with pytest.raises(ValidationError):
            AffinityDefinition(
                name="Iron",
                description="Combat",
                triggers=["strikes"],
                tier_thresholds=[5, 12],
            )

    def test_tier_thresholds_too_long_raises(self):
        """tier_thresholds must be exactly 3 elements."""
        with pytest.raises(ValidationError):
            AffinityDefinition(
                name="Iron",
                description="Combat",
                triggers=["strikes"],
                tier_thresholds=[5, 12, 25, 40],
            )

    def test_tier_thresholds_empty_raises(self):
        with pytest.raises(ValidationError):
            AffinityDefinition(
                name="Iron",
                description="Combat",
                triggers=["strikes"],
                tier_thresholds=[],
            )

    def test_extra_fields_allowed(self):
        """ConfigDict(extra='allow') lets future pack extensions through."""
        aff = AffinityDefinition(
            name="Iron",
            description="Combat",
            triggers=["strikes"],
            tier_thresholds=[5, 12, 25],
            future_field="hello",
        )
        assert aff.name == "Iron"

    def test_is_basemodel(self):
        from pydantic import BaseModel

        assert issubclass(AffinityDefinition, BaseModel)


class TestWealthTier:
    """AC1: WealthTier model with correct fields."""

    def test_valid_construction_with_max(self):
        wt = WealthTier(max_gold=50, label="modest")
        assert wt.max_gold == 50
        assert wt.label == "modest"

    def test_null_max_gold_for_top_tier(self):
        """None = uncapped top tier."""
        wt = WealthTier(max_gold=None, label="noble")
        assert wt.max_gold is None
        assert wt.label == "noble"

    def test_zero_max_gold_valid(self):
        """Zero is a legitimate upper bound (destitute)."""
        wt = WealthTier(max_gold=0, label="destitute")
        assert wt.max_gold == 0

    def test_is_basemodel(self):
        from pydantic import BaseModel

        assert issubclass(WealthTier, BaseModel)


class TestProgressionConfig:
    """AC1: ProgressionConfig model with correct fields and defaults."""

    def test_construction_with_defaults(self):
        pc = ProgressionConfig(
            affinities=[],
            milestone_categories=[],
        )
        assert pc.affinities == []
        assert pc.milestone_categories == []
        assert pc.milestones_per_level == 3
        assert pc.max_level == 10
        assert pc.level_bonuses == {}
        assert pc.wealth_tiers == []

    def test_full_construction(self):
        aff = AffinityDefinition(
            name="Iron",
            description="Combat",
            triggers=["strikes"],
            tier_thresholds=[5, 12, 25],
        )
        wt = WealthTier(max_gold=100, label="comfortable")
        pc = ProgressionConfig(
            affinities=[aff],
            milestone_categories=["survival", "discovery"],
            milestones_per_level=4,
            max_level=20,
            level_bonuses={"stat_points": 1},
            wealth_tiers=[wt],
        )
        assert len(pc.affinities) == 1
        assert pc.affinities[0].name == "Iron"
        assert pc.milestones_per_level == 4
        assert pc.max_level == 20
        assert len(pc.wealth_tiers) == 1

    def test_extra_fields_allowed(self):
        pc = ProgressionConfig(
            affinities=[],
            milestone_categories=[],
            future_key="value",
        )
        assert pc.affinities == []

    def test_is_basemodel(self):
        from pydantic import BaseModel

        assert issubclass(ProgressionConfig, BaseModel)


# ---------------------------------------------------------------------------
# AC2: GenrePack has progression field
# ---------------------------------------------------------------------------


class TestGenrePackProgressionField:
    """AC2: GenrePack.progression is ProgressionConfig | None, defaults to None."""

    def test_progression_field_exists(self):
        """progression is in GenrePack.model_fields."""
        assert "progression" in GenrePack.model_fields

    def test_default_is_none(self):
        """GenrePack without progression key has progression=None."""
        from sidequest.genre.models import PackMeta, Lore, RulesConfig, PromptExtensions

        pack = GenrePack(
            meta=PackMeta(name="test", version="1.0", description="test"),
            lore=Lore(world_name="test"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
        )
        assert pack.progression is None

    def test_explicit_progression(self):
        """GenrePack with progression=ProgressionConfig stores the config."""
        from sidequest.genre.models import PackMeta, Lore, RulesConfig, PromptExtensions

        pc = ProgressionConfig(
            affinities=[
                AffinityDefinition(
                    name="Iron",
                    description="Combat",
                    triggers=["strikes"],
                    tier_thresholds=[5, 12, 25],
                )
            ],
            milestone_categories=["survival"],
        )
        pack = GenrePack(
            meta=PackMeta(name="test", version="1.0", description="test"),
            lore=Lore(world_name="test"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            progression=pc,
        )
        assert isinstance(pack.progression, ProgressionConfig)
        assert pack.progression.affinities[0].name == "Iron"


# ---------------------------------------------------------------------------
# AC3: Loader handles progression.yaml
# ---------------------------------------------------------------------------


class TestLoaderProgressionYaml:
    """AC3: GenrePackLoader handles optional progression.yaml."""

    def test_file_map_has_progression_entry(self):
        from sidequest.genre.loader import _FILE_MAP

        assert "progression.yaml" in _FILE_MAP
        model_cls, field_name, is_required, is_list, item_cls = _FILE_MAP[
            "progression.yaml"
        ]
        assert model_cls is ProgressionConfig
        assert field_name == "progression"
        assert is_required is False
        assert is_list is False
        assert item_cls is None

    def test_pack_without_progression_yaml_loads(self, tmp_path: Path):
        """A pack dir without progression.yaml loads fine; progression is None."""
        pack_dir = tmp_path / "genre_packs" / "test_pack"
        pack_dir.mkdir(parents=True)
        # Write minimal required files
        (pack_dir / "pack.yaml").write_text(
            yaml.dump({"name": "test", "version": "1.0", "description": "test"})
        )
        (pack_dir / "lore.yaml").write_text(yaml.dump({"world_name": "test"}))
        (pack_dir / "rules.yaml").write_text(yaml.dump({}))
        (pack_dir / "prompts.yaml").write_text(yaml.dump({}))

        loader = GenrePackLoader(genre_packs_dir=tmp_path / "genre_packs")
        pack = loader.load("test_pack")
        assert pack.progression is None

    def test_malformed_progression_yaml_raises(self, tmp_path: Path):
        """Malformed progression.yaml raises ValueError mentioning the filename."""
        pack_dir = tmp_path / "genre_packs" / "bad_pack"
        pack_dir.mkdir(parents=True)
        (pack_dir / "pack.yaml").write_text(
            yaml.dump({"name": "bad", "version": "1.0", "description": "bad"})
        )
        (pack_dir / "lore.yaml").write_text(yaml.dump({"world_name": "bad"}))
        (pack_dir / "rules.yaml").write_text(yaml.dump({}))
        (pack_dir / "prompts.yaml").write_text(yaml.dump({}))
        # Write invalid progression — affinities should be a list, not a string
        (pack_dir / "progression.yaml").write_text(
            yaml.dump({"affinities": "not a list", "milestone_categories": []})
        )

        loader = GenrePackLoader(genre_packs_dir=tmp_path / "genre_packs")
        with pytest.raises(ValueError, match="progression.yaml"):
            loader.load("bad_pack")

    def test_progression_config_importable_from_loader(self):
        """ProgressionConfig is in loader.py's import list."""
        from sidequest.genre import loader

        assert hasattr(loader, "ProgressionConfig") or "ProgressionConfig" in dir(
            loader
        )


# ---------------------------------------------------------------------------
# AC4: low_fantasy progression data loads and validates
# ---------------------------------------------------------------------------


class TestLowFantasyProgressionData:
    """AC4: GenrePackLoader().load('low_fantasy') returns populated progression."""

    @pytest.fixture()
    def pack(self):
        """Load the real low_fantasy pack."""
        return GenrePackLoader().load("low_fantasy")

    def test_progression_not_none(self, pack):
        assert pack.progression is not None

    def test_eight_affinities(self, pack):
        assert len(pack.progression.affinities) == 8

    def test_affinity_names(self, pack):
        names = {a.name for a in pack.progression.affinities}
        expected = {
            "Iron",
            "Shadow",
            "Lore",
            "Wild",
            "Faith",
            "Silver Tongue",
            "Craft",
            "Vigil",
        }
        assert names == expected

    def test_all_affinities_have_three_thresholds(self, pack):
        for aff in pack.progression.affinities:
            assert len(aff.tier_thresholds) == 3, (
                f"{aff.name} has {len(aff.tier_thresholds)} thresholds, expected 3"
            )

    def test_all_affinities_have_triggers(self, pack):
        for aff in pack.progression.affinities:
            assert len(aff.triggers) >= 2, (
                f"{aff.name} has {len(aff.triggers)} triggers, expected >= 2"
            )

    def test_six_milestone_categories(self, pack):
        assert len(pack.progression.milestone_categories) == 6

    def test_milestones_per_level(self, pack):
        assert pack.progression.milestones_per_level == 3

    def test_max_level(self, pack):
        assert pack.progression.max_level == 10

    def test_wealth_tiers_exist(self, pack):
        assert len(pack.progression.wealth_tiers) >= 5

    def test_top_wealth_tier_uncapped(self, pack):
        """The last wealth tier should have max_gold=None (uncapped)."""
        top = pack.progression.wealth_tiers[-1]
        assert top.max_gold is None

    def test_existing_pack_load_unbroken(self):
        """Adding progression.yaml must not break existing low_fantasy loading."""
        pack = GenrePackLoader().load("low_fantasy")
        # These existing fields must still work
        assert pack.meta.name == "Low Fantasy"
        assert pack.lore.world_name is not None
        assert pack.rules is not None
