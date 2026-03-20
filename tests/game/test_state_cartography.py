"""Tests for GameState cartography integration and origin seeding.

Story 28-2: GameState integration and origin seeding

GameState gains current_region, discovered_regions, and discovered_routes fields.
apply_patch() handles current_region (with auto-discovery), discover_regions, and
discover_routes (both append-only dedup). Origin seeding populates starting knowledge
from character creation origins mapped to cartography regions.

Acceptance criteria:
  AC1: GameState has current_region, discovered_regions, discovered_routes fields
  AC2: apply_patch current_region sets region and auto-discovers it
  AC3: apply_patch discover_regions/routes are append-only dedup
  AC4: Origin seeding populates starting knowledge from character origins
  AC5: Save/load preserves discovery state
  AC6: Backward compat — no cartography means empty seed, no crash
"""

from __future__ import annotations

from pathlib import Path

import pytest

from sidequest.game.character import Character, HookType, NarrativeHook
from sidequest.game.state import GameState
from sidequest.genre.models import CartographyConfig, RegionDef, RouteDef


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_cartography() -> CartographyConfig:
    """Build a minimal CartographyConfig matching the low_fantasy world."""
    return CartographyConfig(
        world_name="The Shattered Realm",
        starting_region="heartland",
        regions={
            "heartland": RegionDef(
                name="The Heartland",
                description="Central plains",
                origin="hearthlands",
                adjacent=["iron_hills", "eastern_coast", "northern_mountains", "drowned_marches"],
            ),
            "iron_hills": RegionDef(
                name="The Iron Hills",
                description="Hill country",
                origin="stone_halls",
                adjacent=["heartland", "northern_mountains"],
            ),
            "eastern_coast": RegionDef(
                name="The Eastern Coast",
                description="Port towns",
                origin="river_towns",
                adjacent=["heartland", "drowned_marches"],
            ),
            "northern_mountains": RegionDef(
                name="The Northern Mountains",
                description="Snow peaks",
                origin="old_forest",
                adjacent=["heartland", "iron_hills"],
            ),
            "drowned_marches": RegionDef(
                name="The Drowned Marches",
                description="Wetland",
                # No origin — not a starting location
                adjacent=["heartland", "eastern_coast"],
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
            RouteDef(
                from_id="heartland",
                to_id="eastern_coast",
                name="River Road",
                distance="short",
                danger="safe",
            ),
        ],
    )


def _make_character(origin: str = "hearthlands") -> Character:
    """Build a Character with a given origin hook."""
    return Character(
        name="TestHero",
        hooks=[NarrativeHook(type=HookType.ORIGIN, source_scene="origins", text=origin)],
    )


# ---------------------------------------------------------------------------
# AC1: GameState has current_region, discovered_regions, discovered_routes
# ---------------------------------------------------------------------------


class TestGameStateDiscoveryFields:
    """AC1: New fields exist with correct defaults."""

    def test_current_region_defaults_to_empty_string(self):
        state = GameState()
        assert state.current_region == ""

    def test_discovered_regions_defaults_to_empty_list(self):
        state = GameState()
        assert state.discovered_regions == []

    def test_discovered_routes_defaults_to_empty_list(self):
        state = GameState()
        assert state.discovered_routes == []

    def test_fields_are_independent_across_instances(self):
        """No shared mutable default between instances."""
        a = GameState()
        b = GameState()
        a.discovered_regions.append("test_region")
        assert b.discovered_regions == []


# ---------------------------------------------------------------------------
# AC2: apply_patch current_region auto-discovers
# ---------------------------------------------------------------------------


class TestApplyPatchCurrentRegion:
    """AC2: Patching current_region updates position and auto-discovers."""

    def test_sets_current_region(self):
        state = GameState()
        state.apply_patch({"current_region": "iron_hills"})
        assert state.current_region == "iron_hills"

    def test_auto_discovers_region_on_arrival(self):
        state = GameState()
        state.apply_patch({"current_region": "iron_hills"})
        assert "iron_hills" in state.discovered_regions

    def test_auto_discover_no_duplicate_on_revisit(self):
        state = GameState()
        state.apply_patch({"current_region": "iron_hills"})
        state.apply_patch({"current_region": "heartland"})
        state.apply_patch({"current_region": "iron_hills"})
        assert state.discovered_regions.count("iron_hills") == 1

    def test_current_region_changes_on_subsequent_patch(self):
        state = GameState()
        state.apply_patch({"current_region": "iron_hills"})
        state.apply_patch({"current_region": "heartland"})
        assert state.current_region == "heartland"
        assert "iron_hills" in state.discovered_regions
        assert "heartland" in state.discovered_regions

    def test_empty_string_region_not_discovered(self):
        """Patching current_region to empty string shouldn't add '' to discovered."""
        state = GameState()
        state.apply_patch({"current_region": ""})
        assert state.discovered_regions == []


# ---------------------------------------------------------------------------
# AC3: discover_regions and discover_routes are append-only dedup
# ---------------------------------------------------------------------------


class TestApplyPatchDiscoverRegions:
    """AC3a: discover_regions follows lore_established append-only dedup."""

    def test_appends_new_regions(self):
        state = GameState()
        state.apply_patch({"discover_regions": ["eastern_coast", "northern_mountains"]})
        assert state.discovered_regions == ["eastern_coast", "northern_mountains"]

    def test_dedup_skips_existing(self):
        state = GameState()
        state.apply_patch({"discover_regions": ["eastern_coast", "northern_mountains"]})
        state.apply_patch({"discover_regions": ["northern_mountains", "drowned_marches"]})
        assert state.discovered_regions == [
            "eastern_coast",
            "northern_mountains",
            "drowned_marches",
        ]

    def test_empty_list_is_noop(self):
        state = GameState()
        state.apply_patch({"discover_regions": []})
        assert state.discovered_regions == []

    def test_interleaves_with_auto_discover(self):
        """Manual discover + auto-discover from current_region coexist."""
        state = GameState()
        state.apply_patch({"discover_regions": ["eastern_coast"]})
        state.apply_patch({"current_region": "iron_hills"})
        assert "eastern_coast" in state.discovered_regions
        assert "iron_hills" in state.discovered_regions


class TestApplyPatchDiscoverRoutes:
    """AC3b: discover_routes follows lore_established append-only dedup."""

    def test_appends_new_routes(self):
        state = GameState()
        state.apply_patch({"discover_routes": ["Old King's Road"]})
        assert state.discovered_routes == ["Old King's Road"]

    def test_dedup_skips_existing(self):
        state = GameState()
        state.apply_patch({"discover_routes": ["Old King's Road"]})
        state.apply_patch({"discover_routes": ["Old King's Road", "River Road"]})
        assert state.discovered_routes == ["Old King's Road", "River Road"]

    def test_empty_list_is_noop(self):
        state = GameState()
        state.apply_patch({"discover_routes": []})
        assert state.discovered_routes == []


# ---------------------------------------------------------------------------
# AC4: Origin seeding populates starting knowledge
# ---------------------------------------------------------------------------


class TestOriginSeeding:
    """AC4: seed_discovery_from_origins populates regions based on character origin."""

    def test_hearthlands_origin_discovers_heartland_and_adjacent(self):
        state = GameState()
        state.characters = [_make_character(origin="hearthlands")]
        carto = _make_cartography()

        state.seed_discovery_from_origins(carto)

        # Heartland is the origin-matched region
        assert "heartland" in state.discovered_regions
        # Adjacent regions should also be discovered
        assert "iron_hills" in state.discovered_regions
        assert "eastern_coast" in state.discovered_regions
        assert "northern_mountains" in state.discovered_regions
        assert "drowned_marches" in state.discovered_regions

    def test_stone_halls_origin_discovers_iron_hills_and_adjacent(self):
        state = GameState()
        state.characters = [_make_character(origin="stone_halls")]
        carto = _make_cartography()

        state.seed_discovery_from_origins(carto)

        assert "iron_hills" in state.discovered_regions
        assert "heartland" in state.discovered_regions
        assert "northern_mountains" in state.discovered_regions
        # eastern_coast is not adjacent to iron_hills
        assert "eastern_coast" not in state.discovered_regions

    def test_multi_character_union(self):
        """Two characters with different origins produce the union of both."""
        state = GameState()
        state.characters = [
            _make_character(origin="hearthlands"),
            _make_character(origin="stone_halls"),
        ]
        # Fix second char name for uniqueness
        state.characters[1].name = "TestHero2"
        carto = _make_cartography()

        state.seed_discovery_from_origins(carto)

        # Union of hearthlands (all 5 regions) + stone_halls (iron_hills, heartland, northern_mountains)
        assert "heartland" in state.discovered_regions
        assert "iron_hills" in state.discovered_regions
        assert "eastern_coast" in state.discovered_regions
        assert "northern_mountains" in state.discovered_regions
        assert "drowned_marches" in state.discovered_regions

    def test_multi_character_no_duplicates(self):
        """Union produces no duplicate entries."""
        state = GameState()
        state.characters = [
            _make_character(origin="hearthlands"),
            _make_character(origin="stone_halls"),
        ]
        state.characters[1].name = "TestHero2"
        carto = _make_cartography()

        state.seed_discovery_from_origins(carto)

        # heartland appears in both origins' adjacency — should appear only once
        assert state.discovered_regions.count("heartland") == 1

    def test_unknown_origin_falls_back_to_starting_region(self):
        """Character with origin that doesn't match any region gets starting_region."""
        state = GameState()
        state.characters = [_make_character(origin="unknown_place")]
        carto = _make_cartography()

        state.seed_discovery_from_origins(carto)

        assert "heartland" in state.discovered_regions  # starting_region fallback

    def test_no_characters_seeds_nothing(self):
        state = GameState()
        carto = _make_cartography()

        state.seed_discovery_from_origins(carto)

        assert state.discovered_regions == []

    def test_sets_current_region_to_starting_region(self):
        """Origin seeding should also set current_region to the starting region."""
        state = GameState()
        state.characters = [_make_character(origin="hearthlands")]
        carto = _make_cartography()

        state.seed_discovery_from_origins(carto)

        assert state.current_region == carto.starting_region


# ---------------------------------------------------------------------------
# AC5: Save/load preserves discovery state
# ---------------------------------------------------------------------------


class TestSaveLoadDiscovery:
    """AC5: Serialization round-trip preserves all new fields."""

    def test_round_trip_preserves_fields(self, tmp_path: Path):
        state = GameState()
        state.current_region = "iron_hills"
        state.discovered_regions = ["heartland", "iron_hills", "eastern_coast"]
        state.discovered_routes = ["Old King's Road", "River Road"]

        save_path = tmp_path / "test_state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert loaded.current_region == "iron_hills"
        assert loaded.discovered_regions == ["heartland", "iron_hills", "eastern_coast"]
        assert loaded.discovered_routes == ["Old King's Road", "River Road"]

    def test_round_trip_empty_fields(self, tmp_path: Path):
        """Default empty state survives round-trip."""
        state = GameState()
        save_path = tmp_path / "test_state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert loaded.current_region == ""
        assert loaded.discovered_regions == []
        assert loaded.discovered_routes == []


# ---------------------------------------------------------------------------
# AC6: Backward compatibility — no cartography means empty seed
# ---------------------------------------------------------------------------


class TestBackwardCompatibility:
    """AC6: Genre packs without cartography don't break origin seeding."""

    def test_null_cartography_seeds_nothing(self):
        state = GameState()
        state.characters = [_make_character(origin="hearthlands")]

        state.seed_discovery_from_origins(None)

        assert state.discovered_regions == []
        assert state.current_region == ""

    def test_cartography_with_no_matching_origin_uses_fallback(self):
        """Cartography exists but no region matches character origin."""
        state = GameState()
        state.characters = [_make_character(origin="nomad")]
        carto = _make_cartography()

        state.seed_discovery_from_origins(carto)

        # Fallback to starting_region
        assert "heartland" in state.discovered_regions
