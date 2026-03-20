"""Tests for cartography data model and loader (Story 28-1).

TDD RED phase — all tests should FAIL until implementation exists.
"""

import pytest
from pathlib import Path
from pydantic import ValidationError


# --- AC1: Data models load and validate from YAML ---


class TestTravelDistanceEnum:
    """TravelDistance enum has correct string values."""

    def test_import(self):
        from sidequest.genre.models import TravelDistance
        assert TravelDistance is not None

    def test_short_value(self):
        from sidequest.genre.models import TravelDistance
        assert TravelDistance.SHORT == "short"

    def test_medium_value(self):
        from sidequest.genre.models import TravelDistance
        assert TravelDistance.MEDIUM == "medium"

    def test_long_value(self):
        from sidequest.genre.models import TravelDistance
        assert TravelDistance.LONG == "long"

    def test_only_three_members(self):
        from sidequest.genre.models import TravelDistance
        assert len(TravelDistance) == 3


class TestDangerLevelEnum:
    """DangerLevel enum has correct string values."""

    def test_import(self):
        from sidequest.genre.models import DangerLevel
        assert DangerLevel is not None

    def test_safe_value(self):
        from sidequest.genre.models import DangerLevel
        assert DangerLevel.SAFE == "safe"

    def test_moderate_value(self):
        from sidequest.genre.models import DangerLevel
        assert DangerLevel.MODERATE == "moderate"

    def test_dangerous_value(self):
        from sidequest.genre.models import DangerLevel
        assert DangerLevel.DANGEROUS == "dangerous"

    def test_deadly_value(self):
        from sidequest.genre.models import DangerLevel
        assert DangerLevel.DEADLY == "deadly"

    def test_four_members(self):
        from sidequest.genre.models import DangerLevel
        assert len(DangerLevel) == 4


class TestRegionDef:
    """RegionDef Pydantic model tests."""

    def test_import(self):
        from sidequest.genre.models import RegionDef
        assert RegionDef is not None

    def test_loads_all_fields(self):
        from sidequest.genre.models import RegionDef
        region = RegionDef(
            name="Heartland",
            description="The fertile central plains.",
            origin="origins",
            adjacent=["iron_hills", "eastern_coast"],
        )
        assert region.name == "Heartland"
        assert region.description == "The fertile central plains."
        assert region.origin == "origins"
        assert region.adjacent == ["iron_hills", "eastern_coast"]

    def test_origin_is_optional(self):
        from sidequest.genre.models import RegionDef
        region = RegionDef(
            name="Drowned Marches",
            description="A desolate swampland.",
            adjacent=["heartland"],
        )
        assert region.origin is None

    def test_adjacent_defaults_to_empty(self):
        from sidequest.genre.models import RegionDef
        region = RegionDef(
            name="Island",
            description="An isolated island.",
        )
        assert region.adjacent == []

    def test_extra_fields_allowed(self):
        """ConfigDict(extra='allow') lets genre packs extend the model."""
        from sidequest.genre.models import RegionDef
        region = RegionDef(
            name="Test",
            description="Test",
            custom_field="custom_value",
        )
        assert region.custom_field == "custom_value"


class TestRouteDef:
    """RouteDef Pydantic model tests."""

    def test_import(self):
        from sidequest.genre.models import RouteDef
        assert RouteDef is not None

    def test_loads_all_fields(self):
        from sidequest.genre.models import RouteDef
        route = RouteDef(
            from_id="heartland",
            to_id="iron_hills",
            name="Old King's Road",
            distance="medium",
            danger="moderate",
            description="A well-worn trade road through rolling hills.",
        )
        assert route.from_id == "heartland"
        assert route.to_id == "iron_hills"
        assert route.name == "Old King's Road"
        assert route.distance == "medium"
        assert route.danger == "moderate"
        assert route.description == "A well-worn trade road through rolling hills."

    def test_description_optional(self):
        from sidequest.genre.models import RouteDef
        route = RouteDef(
            from_id="a",
            to_id="b",
            name="Path",
            distance="short",
            danger="safe",
        )
        assert route.description is None or route.description == ""

    def test_invalid_distance_rejected(self):
        from sidequest.genre.models import RouteDef
        with pytest.raises(ValidationError):
            RouteDef(
                from_id="a",
                to_id="b",
                name="Bad",
                distance="infinite",
                danger="safe",
            )

    def test_invalid_danger_rejected(self):
        from sidequest.genre.models import RouteDef
        with pytest.raises(ValidationError):
            RouteDef(
                from_id="a",
                to_id="b",
                name="Bad",
                distance="short",
                danger="apocalyptic",
            )

    def test_extra_fields_allowed(self):
        from sidequest.genre.models import RouteDef
        route = RouteDef(
            from_id="a",
            to_id="b",
            name="Path",
            distance="short",
            danger="safe",
            terrain="forest",
        )
        assert route.terrain == "forest"


class TestCartographyConfig:
    """CartographyConfig Pydantic model tests."""

    def test_import(self):
        from sidequest.genre.models import CartographyConfig
        assert CartographyConfig is not None

    def test_loads_full_config(self):
        from sidequest.genre.models import CartographyConfig, RegionDef, RouteDef
        config = CartographyConfig(
            world_name="The Realm",
            starting_region="heartland",
            map_style="ancient parchment map",
            map_resolution=[1024, 1024],
            regions={
                "heartland": RegionDef(
                    name="Heartland",
                    description="Central plains.",
                    adjacent=["iron_hills"],
                ),
                "iron_hills": RegionDef(
                    name="Iron Hills",
                    description="Mining region.",
                    adjacent=["heartland"],
                ),
            },
            routes=[
                RouteDef(
                    from_id="heartland",
                    to_id="iron_hills",
                    name="Old King's Road",
                    distance="medium",
                    danger="moderate",
                ),
            ],
        )
        assert config.world_name == "The Realm"
        assert config.starting_region == "heartland"
        assert len(config.regions) == 2
        assert len(config.routes) == 1

    def test_extra_fields_allowed(self):
        from sidequest.genre.models import CartographyConfig
        config = CartographyConfig(
            world_name="Test",
            starting_region="a",
            regions={},
            routes=[],
            custom_setting="value",
        )
        assert config.custom_setting == "value"

    def test_map_style_optional(self):
        from sidequest.genre.models import CartographyConfig
        config = CartographyConfig(
            world_name="Test",
            starting_region="a",
            regions={},
            routes=[],
        )
        assert config.map_style is None or isinstance(config.map_style, str)

    def test_map_resolution_optional(self):
        from sidequest.genre.models import CartographyConfig
        config = CartographyConfig(
            world_name="Test",
            starting_region="a",
            regions={},
            routes=[],
        )
        assert config.map_resolution is None or isinstance(config.map_resolution, list)


class TestGenrePackCartographyField:
    """GenrePack gains optional cartography field."""

    def test_genre_pack_has_cartography_field(self):
        from sidequest.genre.models import GenrePack
        assert "cartography" in GenrePack.model_fields

    def test_cartography_defaults_to_none(self):
        """GenrePack.cartography should default to None."""
        from sidequest.genre.models import GenrePack
        field = GenrePack.model_fields["cartography"]
        assert field.default is None


# --- AC2: Loader discovers and loads cartography.yaml ---


class TestLoaderFileMap:
    """_FILE_MAP has entry for cartography.yaml."""

    def test_cartography_in_file_map(self):
        from sidequest.genre.loader import _FILE_MAP
        assert "cartography.yaml" in _FILE_MAP

    def test_cartography_is_optional(self):
        from sidequest.genre.loader import _FILE_MAP
        entry = _FILE_MAP["cartography.yaml"]
        # is_required is index 2 in the tuple
        is_required = entry[2]
        assert is_required is False

    def test_cartography_is_not_list(self):
        from sidequest.genre.loader import _FILE_MAP
        entry = _FILE_MAP["cartography.yaml"]
        # is_list is index 3 in the tuple
        is_list = entry[3]
        assert is_list is False


class TestLoaderCartographyLoading:
    """Loader loads cartography.yaml when present."""

    def test_low_fantasy_has_cartography(self):
        from sidequest.genre.loader import GenrePackLoader
        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        assert pack.cartography is not None

    def test_pack_without_cartography_loads_none(self, tmp_path):
        """Genre pack without cartography.yaml loads with cartography=None."""
        from sidequest.genre.loader import GenrePackLoader
        # Create a minimal genre pack without cartography
        pack_dir = tmp_path / "minimal_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: minimal\ntagline: test\ndescription: test\nversion: '1.0'\n"
        )
        (pack_dir / "lore.yaml").write_text(
            "world_name: test\ngeography: test\nhistory: test\nculture: test\nmagic: test\n"
        )
        (pack_dir / "rules.yaml").write_text(
            "combat_style: theater_of_mind\nlethality: medium\ntone: neutral\n"
            "advancement: milestone\nmagic_level: low\n"
        )
        (pack_dir / "prompts.yaml").write_text(
            "narrator_voice: test\ncombat_narrator: test\n"
            "world_state_system: test\nnpc_system: test\n"
        )
        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("minimal_pack")
        assert pack.cartography is None


# --- AC3: Cross-validation catches bad data ---


class TestCrossValidation:
    """Cross-validation catches invalid references."""

    def _make_config(self, **overrides):
        from sidequest.genre.models import (
            CartographyConfig, RegionDef, RouteDef,
        )
        defaults = dict(
            world_name="Test",
            starting_region="heartland",
            regions={
                "heartland": RegionDef(
                    name="Heartland",
                    description="Plains.",
                    adjacent=["iron_hills"],
                ),
                "iron_hills": RegionDef(
                    name="Iron Hills",
                    description="Hills.",
                    adjacent=["heartland"],
                ),
            },
            routes=[
                RouteDef(
                    from_id="heartland",
                    to_id="iron_hills",
                    name="Road",
                    distance="medium",
                    danger="moderate",
                ),
            ],
        )
        defaults.update(overrides)
        return CartographyConfig(**defaults)

    def test_valid_config_passes(self):
        config = self._make_config()
        # validate_references should not raise
        config.validate_references()

    def test_invalid_adjacent_region_raises(self):
        from sidequest.genre.models import RegionDef
        config = self._make_config(
            regions={
                "heartland": RegionDef(
                    name="Heartland",
                    description="Plains.",
                    adjacent=["nonexistent_region"],
                ),
            },
            routes=[],
        )
        with pytest.raises(ValueError, match="nonexistent_region"):
            config.validate_references()

    def test_invalid_route_from_id_raises(self):
        from sidequest.genre.models import RouteDef
        config = self._make_config(
            routes=[
                RouteDef(
                    from_id="nonexistent",
                    to_id="heartland",
                    name="Bad Route",
                    distance="short",
                    danger="safe",
                ),
            ],
        )
        with pytest.raises(ValueError, match="nonexistent"):
            config.validate_references()

    def test_invalid_route_to_id_raises(self):
        from sidequest.genre.models import RouteDef
        config = self._make_config(
            routes=[
                RouteDef(
                    from_id="heartland",
                    to_id="nonexistent",
                    name="Bad Route",
                    distance="short",
                    danger="safe",
                ),
            ],
        )
        with pytest.raises(ValueError, match="nonexistent"):
            config.validate_references()

    def test_duplicate_routes_raises(self):
        from sidequest.genre.models import RouteDef
        config = self._make_config(
            routes=[
                RouteDef(
                    from_id="heartland",
                    to_id="iron_hills",
                    name="Road 1",
                    distance="medium",
                    danger="moderate",
                ),
                RouteDef(
                    from_id="heartland",
                    to_id="iron_hills",
                    name="Road 2",
                    distance="short",
                    danger="safe",
                ),
            ],
        )
        with pytest.raises(ValueError, match="[Dd]uplicate"):
            config.validate_references()

    def test_self_loop_route_raises(self):
        """Route with from_id == to_id should fail validation."""
        from sidequest.genre.models import RouteDef
        config = self._make_config(
            routes=[
                RouteDef(
                    from_id="heartland",
                    to_id="heartland",
                    name="Going Nowhere",
                    distance="short",
                    danger="safe",
                ),
            ],
        )
        with pytest.raises(ValueError, match="self-loop|same region"):
            config.validate_references()

    def test_invalid_origin_raises(self):
        """Region origin must reference valid char_creation scene ID."""
        from sidequest.genre.models import RegionDef
        config = self._make_config(
            regions={
                "heartland": RegionDef(
                    name="Heartland",
                    description="Plains.",
                    origin="nonexistent_scene",
                    adjacent=[],
                ),
            },
            routes=[],
        )
        # validate_references needs char_creation scene IDs passed in
        with pytest.raises(ValueError, match="nonexistent_scene"):
            config.validate_references(char_creation_ids={"origins", "crucible"})

    def test_origin_validation_skipped_when_none(self):
        """Regions without origin field should pass validation."""
        from sidequest.genre.models import RegionDef
        config = self._make_config(
            regions={
                "heartland": RegionDef(
                    name="Heartland",
                    description="Plains.",
                    adjacent=[],
                ),
            },
            routes=[],
        )
        # Should not raise even with char_creation_ids provided
        config.validate_references(char_creation_ids={"origins"})

    def test_empty_regions_raises(self):
        """World with no regions should fail validation."""
        config = self._make_config(regions={}, routes=[])
        with pytest.raises(ValueError, match="no regions|empty"):
            config.validate_references()


# --- AC4: low_fantasy cartography.yaml ships with 5 regions and 6 routes ---


class TestLowFantasyCartography:
    """low_fantasy genre pack has correct cartography data."""

    @pytest.fixture
    def pack(self):
        from sidequest.genre.loader import GenrePackLoader
        loader = GenrePackLoader()
        return loader.load("low_fantasy")

    def test_cartography_loaded(self, pack):
        assert pack.cartography is not None

    def test_five_regions(self, pack):
        assert len(pack.cartography.regions) == 5

    def test_region_ids(self, pack):
        expected = {"heartland", "iron_hills", "eastern_coast",
                    "northern_mountains", "drowned_marches"}
        assert set(pack.cartography.regions.keys()) == expected

    def test_six_routes(self, pack):
        assert len(pack.cartography.routes) == 6

    def test_route_names(self, pack):
        route_names = {r.name for r in pack.cartography.routes}
        expected = {
            "Old King's Road", "River Road", "South Track",
            "Mountain Pass", "Miners' Trail", "Marsh Road",
        }
        assert route_names == expected

    def test_heartland_is_starting_region(self, pack):
        assert pack.cartography.starting_region == "heartland"

    def test_origins_reference_valid_scenes(self, pack):
        """All region origins reference valid char_creation scene IDs."""
        scene_ids = {scene.id for scene in pack.char_creation}
        for region_id, region in pack.cartography.regions.items():
            if region.origin is not None:
                assert region.origin in scene_ids, (
                    f"Region '{region_id}' origin '{region.origin}' "
                    f"not in char_creation scenes: {scene_ids}"
                )

    def test_all_regions_reachable(self, pack):
        """No isolated subgraph — every region reachable from starting_region."""
        regions = pack.cartography.regions
        routes = pack.cartography.routes

        # Build adjacency from routes
        adjacency: dict[str, set[str]] = {r: set() for r in regions}
        for route in routes:
            adjacency[route.from_id].add(route.to_id)
            adjacency[route.to_id].add(route.from_id)

        # BFS from starting region
        visited: set[str] = set()
        queue = [pack.cartography.starting_region]
        while queue:
            current = queue.pop(0)
            if current in visited:
                continue
            visited.add(current)
            queue.extend(adjacency.get(current, set()) - visited)

        assert visited == set(regions.keys()), (
            f"Unreachable regions: {set(regions.keys()) - visited}"
        )

    def test_route_distances_and_dangers(self, pack):
        """Verify specific route attributes from PRD."""
        routes_by_name = {r.name: r for r in pack.cartography.routes}

        road = routes_by_name["Old King's Road"]
        assert road.from_id == "heartland"
        assert road.to_id == "iron_hills"
        assert road.distance == "medium"
        assert road.danger == "moderate"

        river = routes_by_name["River Road"]
        assert river.distance == "short"
        assert river.danger == "safe"

        south = routes_by_name["South Track"]
        assert south.distance == "medium"
        assert south.danger == "dangerous"

    def test_world_name_set(self, pack):
        assert pack.cartography.world_name is not None
        assert len(pack.cartography.world_name) > 0
