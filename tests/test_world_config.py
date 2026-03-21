"""Tests for WorldConfig, Legend, resolve(), and loader world discovery."""

from datetime import datetime
from pathlib import Path

import pytest

from sidequest.genre.models import (
    AudioConfig,
    CartographyConfig,
    CultureConfig,
    GenrePack,
    Legend,
    Lore,
    NpcArchetype,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    TerrainScar,
    TropeDefinition,
    VisualStyle,
    WorldConfig,
    WorldMeta,
)
from sidequest.genre.resolve import resolve


# --- Fixtures ---


def _genre_pack(**overrides) -> GenrePack:
    defaults = dict(
        meta=PackMeta(
            name="Low Fantasy",
            version="1.0.0",
            description="Test genre",
            min_sidequest_version="0.1.0",
        ),
        lore=Lore(world_name="Genre Default World"),
        rules=RulesConfig(tone="gritty", lethality="high", magic_level="low"),
        prompts=PromptExtensions(),
        archetypes=[
            NpcArchetype(name="Grizzled Veteran", description="A war-worn fighter"),
            NpcArchetype(name="Hedge Witch", description="A folk healer"),
        ],
        cultures=[
            CultureConfig(name="Brevonne", description="River folk"),
        ],
        tropes=[
            TropeDefinition(
                id="betrayal",
                name="The Betrayal",
                description="Someone betrays the party",
                category="conflict",
            ),
        ],
    )
    defaults.update(overrides)
    return GenrePack(**defaults)


def _world_config(**overrides) -> WorldConfig:
    defaults = dict(
        meta=WorldMeta(
            name="The Shattered Reach",
            slug="shattered_reach",
            description="A fractured realm.",
        ),
        lore=Lore(
            world_name="The Shattered Reach",
            geography="A river valley hemmed by mountains.",
        ),
    )
    defaults.update(overrides)
    return WorldConfig(**defaults)


# --- Model Tests ---


class TestWorldMeta:
    def test_basic_creation(self):
        meta = WorldMeta(name="Test World", slug="test_world")
        assert meta.name == "Test World"
        assert meta.slug == "test_world"
        assert meta.description == ""
        assert meta.axis_snapshot == {}

    def test_with_axis_snapshot(self):
        meta = WorldMeta(
            name="Dark World",
            slug="dark_world",
            axis_snapshot={"comedy": 0.1, "gravity": 0.9},
        )
        assert meta.axis_snapshot["gravity"] == 0.9

    def test_with_created_at(self):
        now = datetime(2026, 3, 21, 12, 0, 0)
        meta = WorldMeta(name="New World", slug="new_world", created_at=now)
        assert meta.created_at == now


class TestLegend:
    def test_basic_legend(self):
        legend = Legend(
            name="The Sundering",
            era="800 years ago",
            summary="A mage-king tried to bind a god.",
        )
        assert legend.name == "The Sundering"
        assert legend.era == "800 years ago"
        assert legend.terrain_scars == []
        assert legend.affected_cultures == []

    def test_legend_with_terrain_scars(self):
        legend = Legend(
            name="The Shattering of Kor",
            era="800 years ago",
            summary="Magical backlash split the continent.",
            cultural_impact="Dwarves still distrust mages.",
            terrain_scars=[
                TerrainScar(
                    type="crater_lake",
                    region="drowned_marches",
                    name="The God's Eye",
                    description="A perfectly circular lake of still water.",
                ),
                TerrainScar(
                    type="dead_zone",
                    region="heartland",
                    name="The Ashfield",
                    description="Nothing grows here. The soil is glass.",
                ),
            ],
        )
        assert len(legend.terrain_scars) == 2
        assert legend.terrain_scars[0].type == "crater_lake"
        assert legend.terrain_scars[1].name == "The Ashfield"

    def test_legend_with_faction_grudges(self):
        legend = Legend(
            name="The Siege of Korvath",
            era="500 years ago",
            summary="The hill clans besieged the river kingdom.",
            faction_grudges=[
                {"from": "Nordmark", "to": "Brevonne", "reason": "Unpaid war debts"},
            ],
        )
        assert len(legend.faction_grudges) == 1

    def test_legend_defaults(self):
        legend = Legend(name="Minor Event", era="100 years ago", summary="Something happened.")
        assert legend.cultural_impact == ""
        assert legend.affected_cultures == []
        assert legend.lost_arts == []
        assert legend.monuments == []
        assert legend.terrain_scars == []


class TestTerrainScar:
    def test_basic_scar(self):
        scar = TerrainScar(type="crater", name="The Wound")
        assert scar.type == "crater"
        assert scar.name == "The Wound"
        assert scar.region == ""
        assert scar.description == ""


class TestWorldConfig:
    def test_basic_world(self):
        world = _world_config()
        assert world.meta.name == "The Shattered Reach"
        assert world.lore.world_name == "The Shattered Reach"
        assert world.cartography is None
        assert world.history is None
        assert world.legends == []

    def test_world_with_legends(self):
        world = _world_config(
            legends=[
                Legend(
                    name="The Sundering",
                    era="800 years ago",
                    summary="Continent split.",
                    terrain_scars=[
                        TerrainScar(type="rift", name="The Great Divide"),
                    ],
                ),
            ],
        )
        assert len(world.legends) == 1
        assert len(world.legends[0].terrain_scars) == 1

    def test_world_with_cultures(self):
        world = _world_config(
            cultures=[
                CultureConfig(name="Brevonne", description="World-specific Brevonne"),
            ],
        )
        assert len(world.cultures) == 1

    def test_world_with_archetypes(self):
        world = _world_config(
            archetypes=[
                NpcArchetype(
                    name="Grizzled Veteran",
                    description="World-specific veteran named Volnak",
                ),
            ],
        )
        assert world.archetypes[0].name == "Grizzled Veteran"


# --- Resolve Tests ---


class TestResolve:
    def test_resolve_without_world_returns_genre(self):
        genre = _genre_pack()
        resolved = resolve(genre, None)
        assert resolved.lore.world_name == "Genre Default World"
        assert len(resolved.archetypes) == 2
        assert len(resolved.cultures) == 1

    def test_resolve_replaces_lore(self):
        genre = _genre_pack()
        world = _world_config()
        resolved = resolve(genre, world)
        assert resolved.lore.world_name == "The Shattered Reach"
        assert resolved.lore.geography == "A river valley hemmed by mountains."

    def test_resolve_inherits_rules(self):
        genre = _genre_pack()
        world = _world_config()
        resolved = resolve(genre, world)
        assert resolved.rules.tone == "gritty"
        assert resolved.rules.lethality == "high"

    def test_resolve_inherits_prompts(self):
        genre = _genre_pack()
        world = _world_config()
        resolved = resolve(genre, world)
        assert resolved.prompts is not None

    def test_resolve_extends_cultures(self):
        """World cultures extend genre cultures. Same-name overrides."""
        genre = _genre_pack()
        world = _world_config(
            cultures=[
                CultureConfig(name="Khorvath", description="Steppe warriors"),
            ],
        )
        resolved = resolve(genre, world)
        names = {c.name for c in resolved.cultures}
        assert "Brevonne" in names  # from genre
        assert "Khorvath" in names  # from world
        assert len(resolved.cultures) == 2

    def test_resolve_world_culture_overrides_genre(self):
        """World culture with same name as genre culture replaces it."""
        genre = _genre_pack()
        world = _world_config(
            cultures=[
                CultureConfig(name="Brevonne", description="World-specific Brevonne"),
            ],
        )
        resolved = resolve(genre, world)
        assert len(resolved.cultures) == 1
        assert resolved.cultures[0].description == "World-specific Brevonne"

    def test_resolve_extends_archetypes(self):
        genre = _genre_pack()
        world = _world_config(
            archetypes=[
                NpcArchetype(name="Bandit Chief", description="A world-specific villain"),
            ],
        )
        resolved = resolve(genre, world)
        names = {a.name for a in resolved.archetypes}
        assert "Grizzled Veteran" in names
        assert "Hedge Witch" in names
        assert "Bandit Chief" in names

    def test_resolve_world_archetype_overrides_genre(self):
        genre = _genre_pack()
        world = _world_config(
            archetypes=[
                NpcArchetype(
                    name="Grizzled Veteran",
                    description="Volnak Sztel, a Khorvath steppe warrior",
                ),
            ],
        )
        resolved = resolve(genre, world)
        veterans = [a for a in resolved.archetypes if a.name == "Grizzled Veteran"]
        assert len(veterans) == 1
        assert "Volnak" in veterans[0].description

    def test_resolve_extends_tropes(self):
        genre = _genre_pack()
        world = _world_config(
            tropes=[
                TropeDefinition(
                    id="siege",
                    name="The Siege",
                    description="A city is under siege",
                    category="conflict",
                ),
            ],
        )
        resolved = resolve(genre, world)
        ids = {t.id for t in resolved.tropes}
        assert "betrayal" in ids
        assert "siege" in ids

    def test_resolve_replaces_cartography(self):
        genre = _genre_pack()
        world = _world_config(
            cartography=CartographyConfig(
                world_name="Shattered Reach",
                starting_region="heartland",
            ),
        )
        resolved = resolve(genre, world)
        assert resolved.cartography is not None
        assert resolved.cartography.world_name == "Shattered Reach"

    def test_resolve_merges_visual_style(self):
        genre = _genre_pack(
            visual_style=VisualStyle(preferred_model="flux"),
        )
        world = _world_config(
            visual_style=VisualStyle(preferred_model="sdxl"),
        )
        resolved = resolve(genre, world)
        assert resolved.visual_style.preferred_model == "sdxl"

    def test_resolve_genre_visual_style_when_world_has_none(self):
        genre = _genre_pack(
            visual_style=VisualStyle(preferred_model="flux"),
        )
        world = _world_config()
        resolved = resolve(genre, world)
        assert resolved.visual_style.preferred_model == "flux"

    def test_resolve_preserves_genre_inventory(self):
        genre = _genre_pack()
        world = _world_config()
        resolved = resolve(genre, world)
        assert resolved.inventory == genre.inventory

    def test_resolve_preserves_genre_axes(self):
        genre = _genre_pack()
        world = _world_config()
        resolved = resolve(genre, world)
        assert resolved.axes == genre.axes


# --- Loader Tests ---


FIXTURES_DIR = Path(__file__).parent / "fixtures" / "genre_packs"
LOW_FANTASY_DIR = Path(__file__).parent.parent / "genre_packs"


class TestLoaderWorldDiscovery:
    def test_list_worlds_finds_worlds(self):
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        worlds = loader.list_worlds("test_pack")
        assert "test_world" in worlds

    def test_list_worlds_empty_when_no_worlds_dir(self):
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        worlds = loader.list_worlds("another_pack")
        assert worlds == []

    def test_load_world_returns_world_config(self):
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        world = loader.load_world("test_pack", "test_world")
        assert world.meta.name == "Test World"
        assert world.meta.slug == "test_world"
        assert world.lore.world_name == "The Test Realm"

    def test_load_world_has_legends(self):
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        world = loader.load_world("test_pack", "test_world")
        assert len(world.legends) == 1
        assert world.legends[0].name == "The Great Refactor"
        assert len(world.legends[0].terrain_scars) == 1
        assert world.legends[0].terrain_scars[0].name == "The Merge Conflict"

    def test_load_world_not_found_raises(self):
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        with pytest.raises(FileNotFoundError, match="nonexistent"):
            loader.load_world("test_pack", "nonexistent")

    def test_load_with_world_resolves(self):
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        resolved = loader.load("test_pack", world="test_world")
        # Lore should come from world
        assert resolved.lore.world_name == "The Test Realm"
        # Cultures should come from genre (test_pack has cultures, world doesn't)
        assert len(resolved.cultures) == 1
        assert resolved.cultures[0].name == "TestCulture"

    def test_load_without_world_backward_compat(self):
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load("test_pack")
        # Should load flat layout as before
        assert pack.lore.world_name == "Testlandia"

    def test_low_fantasy_list_worlds(self):
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(genre_packs_dir=LOW_FANTASY_DIR)
        # low_fantasy doesn't have worlds/ yet (not migrated)
        worlds = loader.list_worlds("low_fantasy")
        assert worlds == []

    def test_low_fantasy_loads_flat(self):
        from sidequest.genre import GenrePackLoader

        loader = GenrePackLoader(genre_packs_dir=LOW_FANTASY_DIR)
        pack = loader.load("low_fantasy")
        assert pack.lore.world_name == "The Shattered Reach"
