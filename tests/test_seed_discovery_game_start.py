"""Tests for story 23-6: seed_discovery_from_origins called at game start."""

from __future__ import annotations

import inspect
from unittest.mock import MagicMock

from sidequest.game.character import Character, HookType, NarrativeHook
from sidequest.game.state import GameState
from sidequest.genre.models import CartographyConfig, RegionDef


def _make_cartography(
    *,
    starting_region: str = "village",
    regions: dict[str, RegionDef] | None = None,
) -> CartographyConfig:
    if regions is None:
        regions = {
            "village": RegionDef(
                name="The Village",
                description="A quiet village.",
                adjacent=["forest"],
                origin=None,
            ),
            "forest": RegionDef(
                name="Dark Forest",
                description="A dark forest.",
                adjacent=["village", "mountains"],
                origin="the dark forest",
            ),
            "mountains": RegionDef(
                name="Northern Mountains",
                description="Cold peaks.",
                adjacent=["forest"],
                origin="the northern mountains",
            ),
        }
    return CartographyConfig(
        world_name="Test World",
        starting_region=starting_region,
        regions=regions,
    )


def _make_character(*, origin_text: str | None = None) -> Character:
    hooks = []
    if origin_text is not None:
        hooks.append(NarrativeHook(type=HookType.ORIGIN, text=origin_text, source_scene="test"))
    return Character(
        name="Test Hero",
        hooks=hooks,
    )


# --- AC1: _on_character_created calls seed_discovery_from_origins ---


class TestAC1CallsSeedDiscovery:
    """AC1: _on_character_created() calls seed_discovery_from_origins with cartography."""

    def test_wiring_exists_in_source(self):
        """The _on_character_created method contains the seed_discovery_from_origins call."""
        from sidequest.ui.app import SidequestApp

        source = inspect.getsource(SidequestApp._on_character_created)
        assert "seed_discovery_from_origins" in source

    def test_wiring_passes_cartography(self):
        """The call passes genre_pack.cartography as argument."""
        from sidequest.ui.app import SidequestApp

        source = inspect.getsource(SidequestApp._on_character_created)
        assert "self.genre_pack.cartography" in source


# --- AC2: Origin hook discovers region + adjacents ---


class TestAC2OriginDiscovery:
    """AC2: Character with ORIGIN hook discovers origin region and adjacents."""

    def test_origin_discovers_matching_region(self):
        carto = _make_cartography()
        char = _make_character(origin_text="the dark forest")
        state = GameState(characters=[char])
        state.seed_discovery_from_origins(carto)
        assert "forest" in state.discovered_regions

    def test_origin_discovers_adjacent_regions(self):
        carto = _make_cartography()
        char = _make_character(origin_text="the dark forest")
        state = GameState(characters=[char])
        state.seed_discovery_from_origins(carto)
        assert "village" in state.discovered_regions
        assert "mountains" in state.discovered_regions


# --- AC3: No matching origin falls back to starting_region ---


class TestAC3Fallback:
    """AC3: Character without matching origin falls back to starting_region."""

    def test_no_origin_hook_no_discovery(self):
        """Character with no ORIGIN hook doesn't crash, current_region still set."""
        carto = _make_cartography()
        char = _make_character(origin_text=None)
        state = GameState(characters=[char])
        state.seed_discovery_from_origins(carto)
        assert state.current_region == "village"

    def test_unmatched_origin_falls_back(self):
        """Origin text that doesn't match any region falls back to starting_region."""
        carto = _make_cartography()
        char = _make_character(origin_text="unknown lands")
        state = GameState(characters=[char])
        state.seed_discovery_from_origins(carto)
        assert "village" in state.discovered_regions


# --- AC4: current_region set to starting_region ---


class TestAC4CurrentRegion:
    """AC4: current_region is set to starting_region when cartography exists."""

    def test_current_region_set(self):
        carto = _make_cartography()
        char = _make_character(origin_text="the dark forest")
        state = GameState(characters=[char])
        state.seed_discovery_from_origins(carto)
        assert state.current_region == "village"

    def test_current_region_none_without_cartography(self):
        char = _make_character()
        state = GameState(characters=[char])
        state.seed_discovery_from_origins(None)
        assert state.current_region == ""


# --- AC5: No regression ---


class TestAC5NoRegression:
    """AC5: GameState created correctly, no regression."""

    def test_game_state_has_character(self):
        char = _make_character()
        state = GameState(characters=[char])
        assert len(state.characters) == 1
        assert state.characters[0].name == "Test Hero"

    def test_cancelled_character_creation(self):
        """Non-Character input is ignored."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp.__new__(SidequestApp)
        app.game_state = None

        app._on_character_created("not a character")
        assert not hasattr(app, "orchestrator") or app.game_state is None
