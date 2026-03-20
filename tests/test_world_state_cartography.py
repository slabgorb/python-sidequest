"""Tests for world state agent cartography awareness.

Story 28-3: World state agent graph awareness
TDD RED — failing tests for cartography context, travel validation, and discovery.

Acceptance criteria:
  AC1: format_cartography_context(state, pack) -> str implemented and tested
  AC2: WorldStatePatch accepts current_region, discover_regions, discover_routes
  AC3: Agent system prompt updated with [CARTOGRAPHY] section
  AC4: Agent recognizes travel intent and validates routes
  AC5: Travel patch includes region update + discovery
  AC6: Distance/danger fields present in context
  AC7: All 5 low_fantasy routes + regions loaded and available
  AC8: Tests pass; no regressions in existing world state tests
"""

import pytest

from sidequest.agents.world_state import (
    WORLD_STATE_SYSTEM_PROMPT,
    WorldStatePatch,
    validate_patch,
)
from sidequest.game.state import GameState
from sidequest.genre.models import (
    CartographyConfig,
    DangerLevel,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RegionDef,
    RouteDef,
    RulesConfig,
    TravelDistance,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_cartography() -> CartographyConfig:
    """Build a minimal cartography config matching low_fantasy topology."""
    return CartographyConfig(
        world_name="The Shattered Realm",
        starting_region="heartland",
        regions={
            "heartland": RegionDef(
                name="The Heartland",
                description="Fertile central plains dotted with farming villages.",
                origin="origins",
                adjacent=["iron_hills", "eastern_coast", "northern_mountains", "drowned_marches"],
            ),
            "iron_hills": RegionDef(
                name="The Iron Hills",
                description="Rugged hill country rich with ore veins.",
                origin="origins",
                adjacent=["heartland", "northern_mountains"],
            ),
            "eastern_coast": RegionDef(
                name="The Eastern Coast",
                description="A strip of port towns and fishing villages.",
                origin="origins",
                adjacent=["heartland", "drowned_marches"],
            ),
            "northern_mountains": RegionDef(
                name="The Northern Mountains",
                description="Snow-capped peaks and deep valleys.",
                origin="origins",
                adjacent=["heartland", "iron_hills"],
            ),
            "drowned_marches": RegionDef(
                name="The Drowned Marches",
                description="A vast expanse of fog-shrouded wetland.",
                adjacent=["heartland", "eastern_coast"],
            ),
        },
        routes=[
            RouteDef(
                from_id="heartland",
                to_id="iron_hills",
                name="Old King's Road",
                distance=TravelDistance.MEDIUM,
                danger=DangerLevel.MODERATE,
                description="A well-worn trade road through rolling hills.",
            ),
            RouteDef(
                from_id="heartland",
                to_id="eastern_coast",
                name="River Road",
                distance=TravelDistance.SHORT,
                danger=DangerLevel.SAFE,
                description="A broad paved road following the River Ash.",
            ),
            RouteDef(
                from_id="heartland",
                to_id="drowned_marches",
                name="South Track",
                distance=TravelDistance.MEDIUM,
                danger=DangerLevel.DANGEROUS,
                description="A muddy track into the marshes.",
            ),
            RouteDef(
                from_id="heartland",
                to_id="northern_mountains",
                name="Mountain Pass",
                distance=TravelDistance.LONG,
                danger=DangerLevel.DANGEROUS,
                description="A grueling climb through switchbacks.",
            ),
            RouteDef(
                from_id="iron_hills",
                to_id="northern_mountains",
                name="Miners' Trail",
                distance=TravelDistance.MEDIUM,
                danger=DangerLevel.MODERATE,
                description="A working trail used by ore caravans.",
            ),
            RouteDef(
                from_id="eastern_coast",
                to_id="drowned_marches",
                name="Marsh Road",
                distance=TravelDistance.MEDIUM,
                danger=DangerLevel.DANGEROUS,
                description="A raised causeway of rotting timber.",
            ),
        ],
    )


def _make_pack(cartography: CartographyConfig | None = None) -> GenrePack:
    """Build a minimal GenrePack with optional cartography."""
    return GenrePack(
        meta=PackMeta(name="low_fantasy", version="1.0.0", description="Test pack"),
        lore=Lore(world_name="The Shattered Realm"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        cartography=cartography,
    )


def _make_state(
    current_region: str = "heartland",
    discovered_regions: list[str] | None = None,
    discovered_routes: list[str] | None = None,
) -> GameState:
    """Build a GameState with cartography fields."""
    return GameState(
        current_region=current_region,
        discovered_regions=discovered_regions or [current_region],
        discovered_routes=discovered_routes or [],
    )


def _format_ctx(state: GameState, pack: GenrePack) -> str:
    """Lazy import + call format_cartography_context (fails clearly if not implemented)."""
    from sidequest.agents.world_state import format_cartography_context

    return format_cartography_context(state, pack)


# ---------------------------------------------------------------------------
# AC1: format_cartography_context()
# ---------------------------------------------------------------------------


class TestFormatCartographyContext:
    """AC1: format_cartography_context produces structured cartography output."""

    def test_function_exists(self):
        """format_cartography_context must be importable from world_state module."""
        from sidequest.agents.world_state import format_cartography_context

        assert callable(format_cartography_context)

    def test_returns_string(self):
        result = _format_ctx(_make_state(), _make_pack(_make_cartography()))
        assert isinstance(result, str)

    def test_contains_current_region_name(self):
        """Output must include the current region's display name."""
        result = _format_ctx(
            _make_state(current_region="heartland"),
            _make_pack(_make_cartography()),
        )
        assert "The Heartland" in result

    def test_contains_current_region_id(self):
        """Output must include the current region ID."""
        result = _format_ctx(
            _make_state(current_region="heartland"),
            _make_pack(_make_cartography()),
        )
        assert "heartland" in result

    def test_contains_region_description(self):
        """Output must include the current region's prose description."""
        result = _format_ctx(
            _make_state(current_region="heartland"),
            _make_pack(_make_cartography()),
        )
        assert "Fertile central plains" in result

    def test_contains_adjacent_regions(self):
        """Output must list all adjacent regions from heartland."""
        result = _format_ctx(
            _make_state(current_region="heartland"),
            _make_pack(_make_cartography()),
        )
        assert "Iron Hills" in result
        assert "Eastern Coast" in result
        assert "Northern Mountains" in result
        assert "Drowned Marches" in result

    def test_contains_routes_from_current_region(self):
        """Output must list routes available from the current region."""
        result = _format_ctx(
            _make_state(current_region="heartland"),
            _make_pack(_make_cartography()),
        )
        assert "Old King's Road" in result
        assert "River Road" in result
        assert "South Track" in result
        assert "Mountain Pass" in result

    def test_routes_include_distance(self):
        """AC6: Routes must show distance labels."""
        result = _format_ctx(
            _make_state(current_region="heartland"),
            _make_pack(_make_cartography()),
        )
        assert "short" in result.lower()
        assert "medium" in result.lower()
        assert "long" in result.lower()

    def test_routes_include_danger(self):
        """AC6: Routes must show danger labels."""
        result = _format_ctx(
            _make_state(current_region="heartland"),
            _make_pack(_make_cartography()),
        )
        assert "safe" in result.lower()
        assert "moderate" in result.lower()
        assert "dangerous" in result.lower()

    def test_routes_include_description(self):
        """Routes should include their prose description."""
        result = _format_ctx(
            _make_state(current_region="heartland"),
            _make_pack(_make_cartography()),
        )
        assert "well-worn trade road" in result.lower() or "trade road" in result.lower()

    def test_shows_discovered_regions(self):
        """Output must indicate which regions are known."""
        result = _format_ctx(
            _make_state(
                current_region="heartland",
                discovered_regions=["heartland", "iron_hills"],
            ),
            _make_pack(_make_cartography()),
        )
        assert "heartland" in result.lower()
        assert "iron_hills" in result.lower()

    def test_shows_discovered_routes(self):
        """Output must indicate which routes have been traveled."""
        result = _format_ctx(
            _make_state(
                current_region="heartland",
                discovered_routes=["heartland→iron_hills"],
            ),
            _make_pack(_make_cartography()),
        )
        assert "discovered" in result.lower() or "known" in result.lower()

    def test_different_current_region(self):
        """Output adapts when party is at a different region."""
        result = _format_ctx(
            _make_state(current_region="iron_hills"),
            _make_pack(_make_cartography()),
        )
        assert "Iron Hills" in result
        assert "Miners' Trail" in result or "Miners" in result

    def test_only_routes_from_current_region(self):
        """Should only list routes FROM the current region, not all routes."""
        result = _format_ctx(
            _make_state(current_region="iron_hills"),
            _make_pack(_make_cartography()),
        )
        # Marsh Road is eastern_coast→drowned_marches, should NOT appear for iron_hills
        assert "Marsh Road" not in result

    def test_has_start_end_markers(self):
        """Output should have HTML comment markers for prompt composition."""
        result = _format_ctx(
            _make_state(),
            _make_pack(_make_cartography()),
        )
        assert "<!-- START: cartography -->" in result
        assert "<!-- END: cartography -->" in result

    def test_unknown_current_region(self):
        """Handles case where current_region is empty or unknown."""
        result = _format_ctx(
            _make_state(current_region=""),
            _make_pack(_make_cartography()),
        )
        assert "unknown" in result.lower() or result == ""


# ---------------------------------------------------------------------------
# AC1/AC4: Backward compatibility — no cartography
# ---------------------------------------------------------------------------


class TestCartographyContextBackwardCompat:
    """AC4 (backward compat): pack without cartography returns empty string."""

    def test_no_cartography_returns_empty(self):
        """Genre pack without cartography should produce empty context."""
        result = _format_ctx(_make_state(), _make_pack(cartography=None))
        assert result == ""

    def test_none_cartography_no_error(self):
        """Should not raise when cartography is None."""
        result = _format_ctx(GameState(), _make_pack(cartography=None))
        assert isinstance(result, str)


# ---------------------------------------------------------------------------
# AC2: WorldStatePatch accepts cartography fields
# ---------------------------------------------------------------------------


class TestWorldStatePatchCartographyFields:
    """AC2: WorldStatePatch accepts travel-related fields via extra='allow'."""

    def test_patch_accepts_current_region(self):
        """WorldStatePatch should accept current_region field."""
        patch = WorldStatePatch(current_region="iron_hills")
        data = patch.model_dump()
        assert data.get("current_region") == "iron_hills"

    def test_patch_accepts_discover_regions(self):
        """WorldStatePatch should accept discover_regions list."""
        patch = WorldStatePatch(discover_regions=["iron_hills", "heartland"])
        data = patch.model_dump()
        assert data.get("discover_regions") == ["iron_hills", "heartland"]

    def test_patch_accepts_discover_routes(self):
        """WorldStatePatch should accept discover_routes list."""
        patch = WorldStatePatch(discover_routes=["heartland→iron_hills"])
        data = patch.model_dump()
        assert data.get("discover_routes") == ["heartland→iron_hills"]

    def test_validate_patch_with_travel_fields(self):
        """validate_patch should parse JSON with travel fields."""
        raw = '{"current_region": "iron_hills", "discover_regions": ["iron_hills"]}'
        patch = validate_patch(raw)
        data = patch.model_dump()
        assert data.get("current_region") == "iron_hills"

    def test_patch_travel_fields_roundtrip(self):
        """Travel fields survive serialization roundtrip."""
        patch = WorldStatePatch(
            current_region="iron_hills",
            discover_regions=["iron_hills"],
            discover_routes=["heartland→iron_hills"],
            notes="Traveled via the Old King's Road",
        )
        data = patch.model_dump()
        assert data["notes"] == "Traveled via the Old King's Road"
        assert data.get("current_region") == "iron_hills"


# ---------------------------------------------------------------------------
# AC3: System prompt [CARTOGRAPHY] section
# ---------------------------------------------------------------------------


class TestSystemPromptCartography:
    """AC3: Agent system prompt includes [CARTOGRAPHY] instructions."""

    def test_prompt_mentions_cartography(self):
        """System prompt must contain CARTOGRAPHY section."""
        assert "[CARTOGRAPHY]" in WORLD_STATE_SYSTEM_PROMPT

    def test_prompt_mentions_current_region(self):
        """System prompt instructs agent to track current_region."""
        prompt_lower = WORLD_STATE_SYSTEM_PROMPT.lower()
        assert "current_region" in prompt_lower or "current region" in prompt_lower

    def test_prompt_mentions_travel(self):
        """System prompt instructs agent on travel handling."""
        prompt_lower = WORLD_STATE_SYSTEM_PROMPT.lower()
        assert "travel" in prompt_lower

    def test_prompt_mentions_route_validation(self):
        """System prompt instructs agent to validate routes before travel."""
        prompt_lower = WORLD_STATE_SYSTEM_PROMPT.lower()
        assert "route" in prompt_lower

    def test_prompt_mentions_discover(self):
        """System prompt mentions discovery patching."""
        prompt_lower = WORLD_STATE_SYSTEM_PROMPT.lower()
        assert "discover" in prompt_lower

    def test_prompt_mentions_distance_danger(self):
        """System prompt references distance and danger labels."""
        prompt_lower = WORLD_STATE_SYSTEM_PROMPT.lower()
        assert "distance" in prompt_lower
        assert "danger" in prompt_lower


# ---------------------------------------------------------------------------
# AC5: Travel patch includes region update + discovery
# ---------------------------------------------------------------------------


class TestTravelPatchIntegration:
    """AC5: Travel patches flow through GameState.apply_patch correctly."""

    def test_apply_patch_updates_current_region(self):
        """apply_patch with current_region should update state."""
        state = _make_state(current_region="heartland")
        state.apply_patch({"current_region": "iron_hills"})
        assert state.current_region == "iron_hills"

    def test_apply_patch_auto_discovers_region(self):
        """Moving to a region auto-discovers it."""
        state = _make_state(
            current_region="heartland",
            discovered_regions=["heartland"],
        )
        state.apply_patch({"current_region": "iron_hills"})
        assert "iron_hills" in state.discovered_regions

    def test_apply_patch_discover_regions(self):
        """apply_patch with discover_regions appends new regions."""
        state = _make_state(
            current_region="heartland",
            discovered_regions=["heartland"],
        )
        state.apply_patch({"discover_regions": ["iron_hills", "eastern_coast"]})
        assert "iron_hills" in state.discovered_regions
        assert "eastern_coast" in state.discovered_regions

    def test_apply_patch_discover_routes(self):
        """apply_patch with discover_routes appends new routes."""
        state = _make_state(current_region="heartland")
        state.apply_patch({"discover_routes": ["heartland→iron_hills"]})
        assert "heartland→iron_hills" in state.discovered_routes

    def test_apply_patch_deduplicates_discovered_regions(self):
        """Discovering an already-known region should not create duplicates."""
        state = _make_state(
            current_region="heartland",
            discovered_regions=["heartland", "iron_hills"],
        )
        state.apply_patch({"discover_regions": ["iron_hills"]})
        assert state.discovered_regions.count("iron_hills") == 1

    def test_apply_patch_deduplicates_discovered_routes(self):
        """Discovering an already-known route should not create duplicates."""
        state = _make_state(
            current_region="heartland",
            discovered_routes=["heartland→iron_hills"],
        )
        state.apply_patch({"discover_routes": ["heartland→iron_hills"]})
        assert state.discovered_routes.count("heartland→iron_hills") == 1

    def test_full_travel_patch(self):
        """A complete travel patch updates region, discovers region, and discovers route."""
        state = _make_state(
            current_region="heartland",
            discovered_regions=["heartland"],
            discovered_routes=[],
        )
        state.apply_patch({
            "current_region": "iron_hills",
            "discover_regions": ["iron_hills"],
            "discover_routes": ["heartland→iron_hills"],
            "notes": "Traveled via the Old King's Road (medium distance, moderate danger)",
        })
        assert state.current_region == "iron_hills"
        assert "iron_hills" in state.discovered_regions
        assert "heartland→iron_hills" in state.discovered_routes


# ---------------------------------------------------------------------------
# AC7: All 5 low_fantasy regions + 6 routes loadable
# ---------------------------------------------------------------------------


class TestLowFantasyCartographyCompleteness:
    """AC7: All 5 low_fantasy regions and 6 routes are present and correct."""

    def test_five_regions(self):
        cart = _make_cartography()
        assert len(cart.regions) == 5

    def test_region_ids(self):
        cart = _make_cartography()
        expected = {"heartland", "iron_hills", "eastern_coast", "northern_mountains", "drowned_marches"}
        assert set(cart.regions.keys()) == expected

    def test_six_routes(self):
        cart = _make_cartography()
        assert len(cart.routes) == 6

    def test_route_names(self):
        cart = _make_cartography()
        names = {r.name for r in cart.routes}
        expected = {"Old King's Road", "River Road", "South Track", "Mountain Pass", "Miners' Trail", "Marsh Road"}
        assert names == expected

    def test_all_routes_have_distance(self):
        cart = _make_cartography()
        for route in cart.routes:
            assert route.distance in (
                TravelDistance.SHORT.value,
                TravelDistance.MEDIUM.value,
                TravelDistance.LONG.value,
            ), f"Route '{route.name}' has invalid distance: {route.distance}"

    def test_all_routes_have_danger(self):
        cart = _make_cartography()
        for route in cart.routes:
            assert route.danger in (
                DangerLevel.SAFE.value,
                DangerLevel.MODERATE.value,
                DangerLevel.DANGEROUS.value,
                DangerLevel.DEADLY.value,
            ), f"Route '{route.name}' has invalid danger: {route.danger}"

    def test_heartland_is_starting_region(self):
        cart = _make_cartography()
        assert cart.starting_region == "heartland"

    def test_all_routes_reference_valid_regions(self):
        cart = _make_cartography()
        region_ids = set(cart.regions.keys())
        for route in cart.routes:
            assert route.from_id in region_ids, f"Route '{route.name}' from_id '{route.from_id}' unknown"
            assert route.to_id in region_ids, f"Route '{route.name}' to_id '{route.to_id}' unknown"


# ---------------------------------------------------------------------------
# Edge cases: format_cartography_context
# ---------------------------------------------------------------------------


class TestCartographyContextEdgeCases:
    """Edge cases for format_cartography_context."""

    def test_bidirectional_routes_appear(self):
        """Routes are bidirectional — from iron_hills, should see route to heartland."""
        result = _format_ctx(
            _make_state(current_region="iron_hills"),
            _make_pack(_make_cartography()),
        )
        # Old King's Road goes heartland→iron_hills but should also appear for iron_hills→heartland
        assert "Old King's Road" in result or "heartland" in result.lower()

    def test_region_with_no_routes(self):
        """A region with adjacents but no defined routes should still show adjacents."""
        cart = CartographyConfig(
            world_name="Test",
            starting_region="a",
            regions={
                "a": RegionDef(name="Region A", description="A", adjacent=["b"]),
                "b": RegionDef(name="Region B", description="B", adjacent=["a"]),
            },
            routes=[],
        )
        result = _format_ctx(
            _make_state(current_region="a"),
            _make_pack(cart),
        )
        assert "Region B" in result or "b" in result.lower()

    def test_all_regions_discovered(self):
        """When all regions discovered, discovery count should reflect that."""
        all_regions = ["heartland", "iron_hills", "eastern_coast", "northern_mountains", "drowned_marches"]
        result = _format_ctx(
            _make_state(current_region="heartland", discovered_regions=all_regions),
            _make_pack(_make_cartography()),
        )
        assert "5" in result  # 5/5 or all 5 regions discovered

    def test_no_discovered_regions(self):
        """Empty discovered_regions should still work without error."""
        result = _format_ctx(
            _make_state(current_region="heartland", discovered_regions=[]),
            _make_pack(_make_cartography()),
        )
        assert isinstance(result, str)
        assert len(result) > 0
