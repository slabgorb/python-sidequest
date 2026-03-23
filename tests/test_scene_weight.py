"""Tests for scene weight detection — fast travel vs full narration gating (Story 18-6).

Verifies compute_scene_weight(), find_route(), detect_faction_territory(),
GameState.previous_region, and prompt integration (scene_pacing section).

PRD: sprint/context/context-story-18-6.md
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from sidequest.genre.models import CartographyConfig, DangerLevel, RouteDef


# ---------------------------------------------------------------------------
# Imports under test — these will fail until implementation exists
# ---------------------------------------------------------------------------

from sidequest.game.transition import (
    compute_scene_weight,
    detect_faction_territory,
    find_route,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_cartography(world: str) -> CartographyConfig:
    """Load a cartography YAML from the low_fantasy genre pack."""
    path = (
        Path(__file__).parent.parent
        / "genre_packs"
        / "low_fantasy"
        / "worlds"
        / world
        / "cartography.yaml"
    )
    data = yaml.safe_load(path.read_text())
    return CartographyConfig(**data)


# ===================================================================
# AC 2: Route danger from cartography feeds scene weight
# ===================================================================


class TestDangerLevelMapping:
    """compute_scene_weight maps DangerLevel to correct numeric values."""

    def test_safe_maps_to_zero(self) -> None:
        """safe → 0.0"""
        weight = compute_scene_weight(
            route_danger=DangerLevel.SAFE, tension=None, faction_flag=False
        )
        assert weight == pytest.approx(0.0)

    def test_moderate_maps_to_0_3(self) -> None:
        """moderate → 0.3"""
        weight = compute_scene_weight(
            route_danger=DangerLevel.MODERATE, tension=None, faction_flag=False
        )
        assert weight == pytest.approx(0.3)

    def test_dangerous_maps_to_0_7(self) -> None:
        """dangerous → 0.7"""
        weight = compute_scene_weight(
            route_danger=DangerLevel.DANGEROUS, tension=None, faction_flag=False
        )
        assert weight == pytest.approx(0.7)

    def test_deadly_maps_to_0_9(self) -> None:
        """deadly → 0.9"""
        weight = compute_scene_weight(
            route_danger=DangerLevel.DEADLY, tension=None, faction_flag=False
        )
        assert weight == pytest.approx(0.9)

    def test_none_danger_treated_as_zero(self) -> None:
        """No route danger (None) contributes 0.0 to the max()."""
        weight = compute_scene_weight(
            route_danger=None, tension=None, faction_flag=False
        )
        assert weight == pytest.approx(0.0)


# ===================================================================
# AC 1: Travel without complication produces fast travel (weight < 0.2)
# ===================================================================


class TestFastTravelThreshold:
    """Safe route + no tension + no faction flag → weight < 0.2 (fast travel)."""

    def test_safe_route_no_tension_no_faction_is_fast_travel(self) -> None:
        weight = compute_scene_weight(
            route_danger=DangerLevel.SAFE, tension=None, faction_flag=False
        )
        assert weight < 0.2, f"Expected fast travel (< 0.2), got {weight}"

    def test_safe_route_zero_tension_is_fast_travel(self) -> None:
        """Explicit tension=0.0 should also produce fast travel."""
        weight = compute_scene_weight(
            route_danger=DangerLevel.SAFE, tension=0.0, faction_flag=False
        )
        assert weight < 0.2

    def test_moderate_route_is_not_fast_travel(self) -> None:
        """Moderate danger (0.3) exceeds fast travel threshold."""
        weight = compute_scene_weight(
            route_danger=DangerLevel.MODERATE, tension=None, faction_flag=False
        )
        assert weight >= 0.2

    def test_all_none_inputs_is_fast_travel(self) -> None:
        """No signals at all → weight 0.0 → fast travel."""
        weight = compute_scene_weight(
            route_danger=None, tension=None, faction_flag=False
        )
        assert weight < 0.2


# ===================================================================
# AC 3: Active trope tension feeds scene weight
# ===================================================================


class TestTensionOverride:
    """High tension overrides safe route danger."""

    def test_high_tension_overrides_safe_route(self) -> None:
        """Safe route but tension=0.8 → weight should reflect tension (0.8)."""
        weight = compute_scene_weight(
            route_danger=DangerLevel.SAFE, tension=0.8, faction_flag=False
        )
        assert weight == pytest.approx(0.8)

    def test_tension_takes_max_with_danger(self) -> None:
        """Dangerous route (0.7) with higher tension (0.9) → weight = 0.9."""
        weight = compute_scene_weight(
            route_danger=DangerLevel.DANGEROUS, tension=0.9, faction_flag=False
        )
        assert weight == pytest.approx(0.9)

    def test_danger_wins_when_higher_than_tension(self) -> None:
        """Dangerous route (0.7) with low tension (0.1) → weight = 0.7."""
        weight = compute_scene_weight(
            route_danger=DangerLevel.DANGEROUS, tension=0.1, faction_flag=False
        )
        assert weight == pytest.approx(0.7)

    def test_none_tension_fallback_to_zero(self) -> None:
        """None tension contributes 0.0 to max(), doesn't override route danger."""
        weight = compute_scene_weight(
            route_danger=DangerLevel.MODERATE, tension=None, faction_flag=False
        )
        assert weight == pytest.approx(0.3)

    def test_low_tension_does_not_force_full_narration(self) -> None:
        """tension=0.1 on safe route → weight 0.1 → still fast travel."""
        weight = compute_scene_weight(
            route_danger=DangerLevel.SAFE, tension=0.1, faction_flag=False
        )
        assert weight < 0.2


# ===================================================================
# AC 4: Faction territory crossings flag as potential complications
# ===================================================================


class TestFactionTerritoryDetection:
    """detect_faction_territory() keyword matching on region descriptions."""

    def test_matching_keyword_returns_true(self) -> None:
        description = "Vast eastern grasslands where mounted Khorvath clans follow ancient migration circuits."
        assert detect_faction_territory(description, ["khorvath"]) is True

    def test_no_match_returns_false(self) -> None:
        description = "Fertile central plains dotted with farming villages and market towns."
        assert detect_faction_territory(description, ["khorvath"]) is False

    def test_case_insensitive_matching(self) -> None:
        description = "The BURNED COURT patrols extract informal tolls."
        assert detect_faction_territory(description, ["burned court"]) is True

    def test_empty_keywords_returns_false(self) -> None:
        description = "Some region with factions everywhere."
        assert detect_faction_territory(description, []) is False

    def test_empty_description_returns_false(self) -> None:
        assert detect_faction_territory("", ["khorvath"]) is False

    def test_multiple_keywords_any_match(self) -> None:
        """Any single keyword match is sufficient."""
        description = "Nordmark highland clans and their disturbingly organized sheep."
        assert detect_faction_territory(description, ["khorvath", "nordmark"]) is True


class TestFactionWeightBump:
    """Faction flag contributes 0.3 to scene weight via max()."""

    def test_faction_flag_bumps_weight_on_safe_route(self) -> None:
        """Safe route + faction flag → weight = 0.3 (from faction bump)."""
        weight = compute_scene_weight(
            route_danger=DangerLevel.SAFE, tension=None, faction_flag=True
        )
        assert weight == pytest.approx(0.3)

    def test_faction_flag_does_not_exceed_higher_danger(self) -> None:
        """Dangerous route (0.7) with faction flag (0.3) → weight = 0.7 (danger wins)."""
        weight = compute_scene_weight(
            route_danger=DangerLevel.DANGEROUS, tension=None, faction_flag=True
        )
        assert weight == pytest.approx(0.7)

    def test_faction_flag_exceeds_fast_travel_threshold(self) -> None:
        """Faction flag alone should push weight above 0.2 (not fast travel)."""
        weight = compute_scene_weight(
            route_danger=DangerLevel.SAFE, tension=None, faction_flag=True
        )
        assert weight >= 0.2


# ===================================================================
# AC 5: ≥60% of routine travel is fast-traveled (shattered_reach)
# ===================================================================


class TestFastTravelRatio:
    """Parameterized test across shattered_reach cartography routes."""

    @pytest.fixture()
    def cartography(self) -> CartographyConfig:
        return _load_cartography("shattered_reach")

    def test_at_least_60_percent_fast_travel(self, cartography: CartographyConfig) -> None:
        """Given all routes in shattered_reach with no tension and no faction flag,
        at least 60% should produce weight < 0.2 (fast travel)."""
        fast_count = 0
        total = len(cartography.routes)
        assert total > 0, "Cartography must have routes"

        for route in cartography.routes:
            weight = compute_scene_weight(
                route_danger=DangerLevel(route.danger),
                tension=None,
                faction_flag=False,
            )
            if weight < 0.2:
                fast_count += 1

        ratio = fast_count / total
        assert ratio >= 0.60, (
            f"Only {fast_count}/{total} ({ratio:.0%}) routes produce fast travel, "
            f"expected >= 60%"
        )

    @pytest.mark.parametrize(
        "route_idx",
        range(6),  # shattered_reach has 6 routes
        ids=[
            "heartland→iron_hills(moderate)",
            "heartland→eastern_coast(safe)",
            "heartland→drowned_marches(dangerous)",
            "heartland→northern_mountains(dangerous)",
            "iron_hills→northern_mountains(moderate)",
            "eastern_coast→drowned_marches(dangerous)",
        ],
    )
    def test_individual_route_weight_bounded(
        self, cartography: CartographyConfig, route_idx: int
    ) -> None:
        """Each route's scene weight should be in [0.0, 1.0]."""
        route = cartography.routes[route_idx]
        weight = compute_scene_weight(
            route_danger=DangerLevel(route.danger),
            tension=None,
            faction_flag=False,
        )
        assert 0.0 <= weight <= 1.0, f"Weight {weight} out of bounds for route {route.name}"


# ===================================================================
# find_route() — bidirectional route lookup
# ===================================================================


class TestFindRoute:
    """find_route() looks up a route between two regions in cartography."""

    @pytest.fixture()
    def cartography(self) -> CartographyConfig:
        return _load_cartography("shattered_reach")

    def test_forward_lookup(self, cartography: CartographyConfig) -> None:
        """Find route from heartland → iron_hills (matching from_id/to_id)."""
        route = find_route(cartography, "heartland", "iron_hills")
        assert route is not None
        assert route.name == "Old King's Road"

    def test_reverse_lookup_bidirectional(self, cartography: CartographyConfig) -> None:
        """Find route from iron_hills → heartland (reversed direction, same route)."""
        route = find_route(cartography, "iron_hills", "heartland")
        assert route is not None
        assert route.name == "Old King's Road"

    def test_missing_route_returns_none(self, cartography: CartographyConfig) -> None:
        """No route between non-adjacent regions returns None."""
        route = find_route(cartography, "eastern_coast", "northern_mountains")
        assert route is None

    def test_same_region_returns_none(self, cartography: CartographyConfig) -> None:
        """Same from and to region returns None."""
        route = find_route(cartography, "heartland", "heartland")
        assert route is None


# ===================================================================
# GameState.previous_region field
# ===================================================================


class TestGameStatePreviousRegion:
    """GameState must have a previous_region field."""

    def test_previous_region_field_exists(self) -> None:
        from sidequest.game.state import GameState

        gs = GameState()
        assert hasattr(gs, "previous_region")

    def test_previous_region_defaults_to_empty_string(self) -> None:
        from sidequest.game.state import GameState

        gs = GameState()
        assert gs.previous_region == ""

    def test_previous_region_can_be_set(self) -> None:
        from sidequest.game.state import GameState

        gs = GameState(previous_region="heartland")
        assert gs.previous_region == "heartland"


# ===================================================================
# Prompt integration: scene_pacing section
# ===================================================================


class TestScenePacingPromptSection:
    """compose_system_prompt with scene_weight injects scene_pacing section."""

    @pytest.fixture()
    def _composer_deps(self):
        """Lazy import to isolate import errors."""
        from sidequest.game.state import GameState
        from sidequest.prompt_composer import (
            GamePromptComposer,
            SectionCategory,
            SectionZone,
        )

        gs = GameState(
            location="The Heartland",
            current_region="heartland",
            characters=[],
        )
        composer = GamePromptComposer()
        return composer, gs, SectionCategory, SectionZone

    def test_fast_travel_injects_scene_pacing_section(self, _composer_deps) -> None:
        """Weight < 0.2 → scene_pacing section with fast_travel instruction."""
        composer, gs, SectionCategory, SectionZone = _composer_deps
        prompt = composer.compose_system_prompt("narrator", gs, scene_weight=0.1)
        assert "[SCENE PACING: fast_travel]" in prompt

    def test_brief_scene_injects_pacing_section(self, _composer_deps) -> None:
        """Weight 0.2-0.5 → scene_pacing section with brief instruction."""
        composer, gs, SectionCategory, SectionZone = _composer_deps
        prompt = composer.compose_system_prompt("narrator", gs, scene_weight=0.35)
        assert "[SCENE PACING: brief]" in prompt

    def test_full_narration_no_pacing_section(self, _composer_deps) -> None:
        """Weight > 0.5 → no scene_pacing section at all."""
        composer, gs, SectionCategory, SectionZone = _composer_deps
        prompt = composer.compose_system_prompt("narrator", gs, scene_weight=0.7)
        assert "[SCENE PACING:" not in prompt

    def test_scene_pacing_in_late_zone_state_category(self, _composer_deps) -> None:
        """scene_pacing section has category=STATE and zone=LATE."""
        composer, gs, SectionCategory, SectionZone = _composer_deps
        composer.compose_system_prompt("narrator", gs, scene_weight=0.1)
        sections = composer.get_sections("narrator", category=SectionCategory.STATE)
        pacing_sections = [s for s in sections if s.name == "scene_pacing"]
        assert len(pacing_sections) == 1
        assert pacing_sections[0].zone == SectionZone.LATE

    def test_fast_travel_suppresses_transition_hint(self, _composer_deps) -> None:
        """When scene_weight < 0.2, transition_hint section should not appear."""
        from sidequest.game.transition import SceneContext

        composer, gs, SectionCategory, SectionZone = _composer_deps
        scene_ctx = SceneContext(
            previous_tension=0.5,
            current_tension=0.1,
            time_skip_hours=None,
            is_session_start=False,
        )
        prompt = composer.compose_system_prompt(
            "narrator", gs, scene_context=scene_ctx, scene_weight=0.1
        )
        assert "[SCENE PACING: fast_travel]" in prompt
        assert "TRANSITION:" not in prompt

    def test_no_scene_weight_no_pacing_section(self, _composer_deps) -> None:
        """When scene_weight is None (not provided), no pacing section appears."""
        composer, gs, SectionCategory, SectionZone = _composer_deps
        prompt = composer.compose_system_prompt("narrator", gs)
        assert "[SCENE PACING:" not in prompt

    def test_fast_travel_single_sentence_instruction(self, _composer_deps) -> None:
        """Fast travel pacing section includes single-sentence arrival instruction."""
        composer, gs, SectionCategory, SectionZone = _composer_deps
        prompt = composer.compose_system_prompt("narrator", gs, scene_weight=0.05)
        assert "single-sentence" in prompt.lower() or "single sentence" in prompt.lower()

    def test_brief_scene_one_complication_instruction(self, _composer_deps) -> None:
        """Brief scene pacing section includes one-complication instruction."""
        composer, gs, SectionCategory, SectionZone = _composer_deps
        prompt = composer.compose_system_prompt("narrator", gs, scene_weight=0.3)
        assert "one complication" in prompt.lower() or "one-complication" in prompt.lower()
