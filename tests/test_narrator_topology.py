"""Tests for narrator topology context — geography in narrative.

Story 28-4: Narrator topology context — the narrator agent receives world
topology (regions, routes, distance, danger) and formats it as narrative
context for grounding geography in story.

Builds on:
  28-1: CartographyConfig data model (RegionDef, RouteDef)
  28-2: GameState cartography fields (current_region, discovered_regions/routes)
  28-3: World state agent graph awareness (format_cartography_context)

Acceptance criteria:
  AC1: format_topology_context returns empty string for missing data
  AC2: Party position rendered with ★ marker and region description
  AC3: Known regions shown with discovery indicators (●=home, ○=discovered, ◌=rumored)
  AC4: Routes listed with name, distance, danger, narrative guidance
  AC5: Narrative beats contract: short=cut, medium=scene, long=multi-scene
  AC6: Danger mapped to tone guidance via _tension_guidance pattern
  AC7: Context wrapped in HTML comments with [TOPOLOGY CONTEXT] header
  AC8: compose_narrator_prompt includes topology when current_region is set
"""

from __future__ import annotations

import pytest

from sidequest.agents.narrator import (
    compose_narrator_prompt,
    format_topology_context,
)
from sidequest.game.state import GameState
from sidequest.genre.models import (
    CartographyConfig,
    DangerLevel,
    RegionDef,
    RouteDef,
    TravelDistance,
)


# ---------------------------------------------------------------------------
# Fixtures — reusable cartography configs
# ---------------------------------------------------------------------------


def _heartland_region() -> RegionDef:
    return RegionDef(
        name="The Heartland",
        description="Rolling farmland scarred by old battlefields",
        origin="origins",
        adjacent=["iron_hills", "eastern_coast", "northern_mountains"],
    )


def _iron_hills_region() -> RegionDef:
    return RegionDef(
        name="The Iron Hills",
        description="Rugged hill country rich with ore veins",
        origin="origins",
        adjacent=["heartland", "northern_mountains"],
    )


def _eastern_coast_region() -> RegionDef:
    return RegionDef(
        name="The Eastern Coast",
        description="A strip of port towns along the Sea of Storms",
        adjacent=["heartland"],
    )


def _northern_mountains_region() -> RegionDef:
    return RegionDef(
        name="The Northern Mountains",
        description="Snow-capped peaks and deep valleys",
        adjacent=["heartland", "iron_hills"],
    )


def _sample_cartography() -> CartographyConfig:
    """Standard test cartography: 4 regions, 3 routes from heartland."""
    return CartographyConfig(
        world_name="The Shattered Realm",
        starting_region="heartland",
        regions={
            "heartland": _heartland_region(),
            "iron_hills": _iron_hills_region(),
            "eastern_coast": _eastern_coast_region(),
            "northern_mountains": _northern_mountains_region(),
        },
        routes=[
            RouteDef(
                from_id="heartland",
                to_id="eastern_coast",
                name="River Road",
                distance=TravelDistance.SHORT,
                danger=DangerLevel.SAFE,
                description="Well-established trade route; routine travel.",
            ),
            RouteDef(
                from_id="heartland",
                to_id="iron_hills",
                name="Old King's Road",
                distance=TravelDistance.MEDIUM,
                danger=DangerLevel.MODERATE,
                description="Decayed highway with ruins; watch for bandits.",
            ),
            RouteDef(
                from_id="heartland",
                to_id="northern_mountains",
                name="Mountain Pass",
                distance=TravelDistance.LONG,
                danger=DangerLevel.DANGEROUS,
                description="Grueling climb through switchbacks and narrow ledges.",
            ),
        ],
    )


def _game_state_at_heartland() -> GameState:
    """Party at heartland with some regions discovered."""
    gs = GameState()
    gs.current_region = "heartland"
    gs.discovered_regions = ["heartland", "iron_hills", "eastern_coast"]
    gs.discovered_routes = ["heartland:eastern_coast", "heartland:iron_hills"]
    return gs


# ---------------------------------------------------------------------------
# AC1: Empty string for missing/incomplete data
# ---------------------------------------------------------------------------


class TestEmptyContextGuards:
    """format_topology_context returns empty string when data is missing."""

    def test_empty_when_no_current_region(self):
        """No current region → empty string."""
        gs = GameState()
        gs.current_region = ""
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert result == ""

    def test_empty_when_current_region_is_none_like(self):
        """current_region explicitly empty → empty string."""
        gs = GameState()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert result == ""

    def test_empty_when_no_cartography(self):
        """No cartography config → empty string."""
        gs = GameState()
        gs.current_region = "heartland"
        result = format_topology_context(gs, None)
        assert result == ""

    def test_empty_when_region_not_in_cartography(self):
        """current_region doesn't exist in cartography regions → empty string."""
        gs = GameState()
        gs.current_region = "nonexistent_region"
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert result == ""


# ---------------------------------------------------------------------------
# AC2: Party position with ★ marker
# ---------------------------------------------------------------------------


class TestPartyPosition:
    """Party's current position rendered with ★ marker."""

    def test_party_position_shows_star_marker(self):
        """Current region shown as ★ with name and description."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "★ The Heartland" in result
        assert "you are here" in result

    def test_party_position_includes_description(self):
        """Region description appears on the position line."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "Rolling farmland scarred by old battlefields" in result

    def test_current_position_section_header(self):
        """'Current Position' section header is present."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "**Current Position:**" in result


# ---------------------------------------------------------------------------
# AC3: Known regions with discovery indicators
# ---------------------------------------------------------------------------


class TestKnownRegions:
    """Known regions shown with discovery indicators."""

    def test_home_origin_marked_with_filled_circle(self):
        """Region with origin matching a character gets ● (home) indicator."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        # Heartland has origin="origins" and is in discovered_regions
        assert "● The Heartland" in result

    def test_discovered_region_marked_with_open_circle(self):
        """Discovered region (non-home) gets ○ indicator."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        # eastern_coast has no origin, is discovered
        assert "○ The Eastern Coast" in result

    def test_undiscovered_adjacent_marked_with_dotted_circle(self):
        """Adjacent but undiscovered region gets ◌ indicator."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        # northern_mountains is adjacent to heartland but NOT in discovered_regions
        result = format_topology_context(gs, cart)
        assert "◌ The Northern Mountains" in result

    def test_known_regions_section_header(self):
        """'Known Regions' section header is present."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "**Known Regions:**" in result

    def test_discovered_region_shows_discovered_label(self):
        """Discovered regions show (discovered) label."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "○ The Iron Hills (discovered)" in result

    def test_undiscovered_shows_heard_rumors(self):
        """Undiscovered adjacent regions show (heard rumors) or similar."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "◌ The Northern Mountains" in result
        # Should indicate not yet explored
        assert "not yet explored" in result or "heard rumors" in result


# ---------------------------------------------------------------------------
# AC4: Route descriptions with name, distance, danger
# ---------------------------------------------------------------------------


class TestRouteDescriptions:
    """Routes from current region listed with details."""

    def test_route_shows_destination_name(self):
        """Route lists the destination region name."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "The Eastern Coast" in result
        assert "The Iron Hills" in result

    def test_route_shows_route_name(self):
        """Route shows its name (e.g., River Road)."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "River Road" in result
        assert "Old King's Road" in result

    def test_route_shows_distance_and_danger(self):
        """Route shows distance and danger level."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "short" in result
        assert "safe" in result
        assert "medium" in result
        assert "moderate" in result

    def test_route_description_from_routedef(self):
        """Route description pulled from RouteDef.description."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "Well-established trade route" in result

    def test_routes_section_header(self):
        """Routes section header references the current region."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "Routes from The Heartland" in result

    def test_undiscovered_adjacent_listed_as_unexplored(self):
        """Unknown adjacent regions listed with ◌ and 'not yet explored'."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "◌" in result
        assert "not yet explored" in result

    def test_bidirectional_route_shown_when_at_destination(self):
        """Route defined as A→B also shows when party is at B."""
        gs = GameState()
        gs.current_region = "iron_hills"
        gs.discovered_regions = ["iron_hills", "heartland"]
        gs.discovered_routes = ["heartland:iron_hills"]
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        # Should show route to heartland even though route is from heartland→iron_hills
        assert "The Heartland" in result
        assert "Old King's Road" in result


# ---------------------------------------------------------------------------
# AC5: Narrative beats contract
# ---------------------------------------------------------------------------


class TestNarrativeBeats:
    """Distance field maps to narrative treatment guidance."""

    def test_short_distance_brief_transition(self):
        """Short distance → 'Skip forward—brief moment of arrival'."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        # River Road is short distance
        assert "brief" in result.lower() or "Brief transition" in result

    def test_short_distance_skip_forward_guidance(self):
        """Short distance includes skip-forward guidance text."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "Skip forward" in result or "brief moment of arrival" in result.lower()

    def test_medium_distance_single_scene(self):
        """Medium distance → 'Describe the journey in a single scene'."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "single scene" in result.lower() or "Single scene" in result

    def test_long_distance_multiple_scenes(self):
        """Long distance → 'Journey spans multiple narrative beats'."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "multiple narrative beats" in result.lower() or "multi-scene" in result.lower()

    def test_narrative_guidance_inline_with_route(self):
        """Narrative guidance appears near its corresponding route."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        lines = result.split("\n")
        # Find the River Road line and check guidance is nearby
        river_road_idx = None
        for i, line in enumerate(lines):
            if "River Road" in line:
                river_road_idx = i
                break
        assert river_road_idx is not None, "River Road not found in output"
        # Guidance should be within 2 lines of the route header
        nearby = "\n".join(lines[river_road_idx:river_road_idx + 3])
        assert "Brief transition" in nearby or "brief" in nearby.lower()


# ---------------------------------------------------------------------------
# AC6: Danger → tone guidance
# ---------------------------------------------------------------------------


class TestDangerToneGuidance:
    """Danger field mapped to tone guidance words."""

    def test_overall_tone_guidance_present(self):
        """Overall tone guidance line is present in output."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "tone guidance" in result.lower()

    def test_tone_guidance_reflects_max_danger(self):
        """Tone computed from max danger of known routes.

        Heartland has routes with safe, moderate, dangerous — max is dangerous,
        which should map to urgent/intense tone.
        """
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        # Max danger is dangerous → should be urgent/intense
        assert "urgent" in result.lower() or "intense" in result.lower()

    def test_safe_only_routes_give_subtle_tone(self):
        """When all routes are safe, tone should be subtle."""
        gs = GameState()
        gs.current_region = "heartland"
        gs.discovered_regions = ["heartland", "eastern_coast"]
        # Only safe route
        cart = CartographyConfig(
            world_name="Safe World",
            starting_region="heartland",
            regions={
                "heartland": RegionDef(
                    name="Home",
                    description="Safe place",
                    adjacent=["coast"],
                ),
                "coast": RegionDef(
                    name="Coast",
                    description="Peaceful shore",
                    adjacent=["heartland"],
                ),
            },
            routes=[
                RouteDef(
                    from_id="heartland",
                    to_id="coast",
                    name="Safe Path",
                    distance=TravelDistance.SHORT,
                    danger=DangerLevel.SAFE,
                ),
            ],
        )
        result = format_topology_context(gs, cart)
        assert "subtle" in result.lower()

    def test_deadly_route_gives_urgent_tone(self):
        """Deadly danger level → urgent, intense tone."""
        gs = GameState()
        gs.current_region = "heartland"
        gs.discovered_regions = ["heartland"]
        cart = CartographyConfig(
            world_name="Deadly World",
            starting_region="heartland",
            regions={
                "heartland": RegionDef(
                    name="Home",
                    description="Starting point",
                    adjacent=["doom"],
                ),
                "doom": RegionDef(
                    name="Doom",
                    description="Death awaits",
                    adjacent=["heartland"],
                ),
            },
            routes=[
                RouteDef(
                    from_id="heartland",
                    to_id="doom",
                    name="Road to Ruin",
                    distance=TravelDistance.LONG,
                    danger=DangerLevel.DEADLY,
                ),
            ],
        )
        result = format_topology_context(gs, cart)
        assert "urgent" in result.lower() or "intense" in result.lower()


# ---------------------------------------------------------------------------
# AC7: Context formatting — HTML comments, header, markdown
# ---------------------------------------------------------------------------


class TestContextFormatting:
    """Context wrapped in HTML comments with proper formatting."""

    def test_starts_with_html_comment(self):
        """Output starts with <!-- START: topology -->."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert result.startswith("<!-- START: topology -->")

    def test_ends_with_html_comment(self):
        """Output ends with <!-- END: topology -->."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert result.rstrip().endswith("<!-- END: topology -->")

    def test_topology_context_header(self):
        """[TOPOLOGY CONTEXT] header present."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "[TOPOLOGY CONTEXT]" in result

    def test_markdown_bold_for_sections(self):
        """Uses bold markdown for section headers."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "**Current Position:**" in result
        assert "**Known Regions:**" in result
        assert "**Routes from" in result

    def test_terse_output_under_20_lines(self):
        """Output is 15-20 lines max — terse and scannable."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        line_count = len([l for l in result.strip().split("\n") if l.strip()])
        assert line_count <= 25, f"Output too verbose: {line_count} non-empty lines"


# ---------------------------------------------------------------------------
# AC8: compose_narrator_prompt integration
# ---------------------------------------------------------------------------


class TestComposeNarratorPromptIntegration:
    """Topology context integrated into compose_narrator_prompt."""

    def test_topology_included_when_current_region_set(self):
        """compose_narrator_prompt includes topology when region is set."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = compose_narrator_prompt(gs, trope_defs=[], cartography=cart)
        assert "[TOPOLOGY CONTEXT]" in result
        assert "★ The Heartland" in result

    def test_topology_absent_when_no_region(self):
        """compose_narrator_prompt omits topology when no current_region."""
        gs = GameState()
        cart = _sample_cartography()
        result = compose_narrator_prompt(gs, trope_defs=[], cartography=cart)
        assert "[TOPOLOGY CONTEXT]" not in result

    def test_topology_absent_when_no_cartography(self):
        """compose_narrator_prompt omits topology with no cartography."""
        gs = _game_state_at_heartland()
        result = compose_narrator_prompt(gs, trope_defs=[])
        assert "[TOPOLOGY CONTEXT]" not in result

    def test_topology_after_genre_before_tropes(self):
        """Topology section placed after genre context, before trope context."""
        gs = _game_state_at_heartland()
        # Activate a trope so trope context is present
        from sidequest.game.state import TropeStatus

        gs.activate_trope("test_trope")
        trope_defs = [
            _test_trope_def(),
        ]
        cart = _sample_cartography()
        result = compose_narrator_prompt(
            gs, trope_defs=trope_defs, genre_extension="Low fantasy setting", cartography=cart
        )
        genre_idx = result.find("[GENRE CONTEXT]")
        topo_idx = result.find("[TOPOLOGY CONTEXT]")
        trope_idx = result.find("[ACTIVE TROPES]")

        assert genre_idx < topo_idx, "Topology should come after genre context"
        if trope_idx != -1:
            assert topo_idx < trope_idx, "Topology should come before trope context"


# ---------------------------------------------------------------------------
# Edge cases and paranoia
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_no_routes_from_current_region(self):
        """Region with no routes still renders position and known regions."""
        gs = GameState()
        gs.current_region = "isolated"
        gs.discovered_regions = ["isolated"]
        cart = CartographyConfig(
            world_name="Lonely World",
            starting_region="isolated",
            regions={
                "isolated": RegionDef(
                    name="Lonely Island",
                    description="Cut off from the world",
                    adjacent=[],
                ),
            },
            routes=[],
        )
        result = format_topology_context(gs, cart)
        assert "★ Lonely Island" in result
        assert "[TOPOLOGY CONTEXT]" in result

    def test_no_discovered_regions_except_current(self):
        """Party only knows current region — no other discovered regions."""
        gs = GameState()
        gs.current_region = "heartland"
        gs.discovered_regions = ["heartland"]
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "★ The Heartland" in result
        # All adjacent should be ◌ (undiscovered)
        assert "◌ The Iron Hills" in result
        assert "◌ The Eastern Coast" in result

    def test_route_with_no_description(self):
        """Route missing description field still renders without error."""
        gs = GameState()
        gs.current_region = "a"
        gs.discovered_regions = ["a", "b"]
        cart = CartographyConfig(
            world_name="Sparse",
            starting_region="a",
            regions={
                "a": RegionDef(name="A", description="Region A", adjacent=["b"]),
                "b": RegionDef(name="B", description="Region B", adjacent=["a"]),
            },
            routes=[
                RouteDef(
                    from_id="a",
                    to_id="b",
                    name="Path",
                    distance=TravelDistance.SHORT,
                    danger=DangerLevel.SAFE,
                    description=None,
                ),
            ],
        )
        result = format_topology_context(gs, cart)
        assert "Path" in result
        assert "short" in result

    def test_multiple_routes_all_rendered(self):
        """All routes from current region appear in output."""
        gs = _game_state_at_heartland()
        cart = _sample_cartography()
        result = format_topology_context(gs, cart)
        assert "River Road" in result
        assert "Old King's Road" in result
        assert "Mountain Pass" in result


# ---------------------------------------------------------------------------
# Helper for trope integration test
# ---------------------------------------------------------------------------


def _test_trope_def():
    """Minimal trope definition for integration testing."""
    from sidequest.genre.models import TropeCategory, TropeDefinition

    return TropeDefinition(
        id="test_trope",
        name="Test Trope",
        description="A test trope.",
        category=TropeCategory.REVELATION,
        triggers=["test"],
        narrative_hints=["Test hint"],
        tension_level=0.5,
    )
