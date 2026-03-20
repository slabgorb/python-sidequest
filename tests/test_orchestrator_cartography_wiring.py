"""Tests for 23-4: Wire cartography context to world state agent in orchestrator.

TDD RED — all tests should fail until implementation exists.

The `format_cartography_context()` function exists in `sidequest/agents/world_state.py`
and is tested, but is never called from `orchestrator._build_agent_context()`. When the
world_state agent is invoked, cartography context should be appended to the state block
so the agent has awareness of region, routes, and discovery state.

Acceptance criteria:
  AC1: Import format_cartography_context in orchestrator module
  AC2: Call format_cartography_context(self.state, self.genre_pack) in world_state branch
  AC3: Append cartography context to state_block when non-empty
  AC4: Tests verify cartography context is included in agent context
  AC5: Tests verify cartography context is empty when genre pack has no cartography
  AC6: Tests verify correct region, adjacent regions, routes, and discovery state
"""

from __future__ import annotations

import pytest

from sidequest.game.character import Character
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
    """Build a minimal cartography config with two regions and one route."""
    return CartographyConfig(
        world_name="Testworld",
        starting_region="village",
        regions={
            "village": RegionDef(
                name="The Village",
                description="A small farming village.",
                origin="origins",
                adjacent=["forest"],
            ),
            "forest": RegionDef(
                name="The Dark Forest",
                description="A dense forest full of shadows.",
                origin="origins",
                adjacent=["village"],
            ),
        },
        routes=[
            RouteDef(
                from_id="village",
                to_id="forest",
                name="Forest Path",
                distance=TravelDistance.SHORT,
                danger=DangerLevel.MODERATE,
                description="A winding trail through the trees.",
            ),
        ],
    )


def _make_pack(cartography: CartographyConfig | None = None) -> GenrePack:
    """Build a minimal GenrePack with optional cartography."""
    return GenrePack(
        meta=PackMeta(name="test_pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        cartography=cartography,
    )


def _make_character() -> Character:
    return Character(
        name="Kael",
        race="Human",
        char_class="Fighter",
        hp=20,
        max_hp=20,
    )


def _make_state(
    current_region: str = "village",
    discovered_regions: list[str] | None = None,
    discovered_routes: list[str] | None = None,
) -> GameState:
    return GameState(
        characters=[_make_character()],
        location="The Village square",
        time_of_day="morning",
        current_region=current_region,
        discovered_regions=discovered_regions or [current_region],
        discovered_routes=discovered_routes or [],
    )


def _make_orchestrator(state=None, pack=None):
    from sidequest.orchestrator import Orchestrator

    return Orchestrator(
        state=state or _make_state(),
        genre_pack=pack,
    )


# ===========================================================================
# AC1: Import format_cartography_context in orchestrator module
# ===========================================================================


class TestCartographyImport:
    """format_cartography_context must be importable from orchestrator's imports."""

    def test_orchestrator_imports_format_cartography_context(self):
        """orchestrator.py must import format_cartography_context from world_state."""
        import sidequest.orchestrator as orch_module

        assert hasattr(orch_module, "format_cartography_context"), (
            "format_cartography_context is not imported in orchestrator module"
        )

    def test_imported_function_is_callable(self):
        """The imported symbol must be the actual function, not None or a string."""
        from sidequest.orchestrator import format_cartography_context

        assert callable(format_cartography_context)

    def test_imported_function_matches_world_state_original(self):
        """The orchestrator's import must be the same function object as world_state's."""
        from sidequest.orchestrator import format_cartography_context as orch_fn
        from sidequest.agents.world_state import format_cartography_context as ws_fn

        assert orch_fn is ws_fn


# ===========================================================================
# AC2-AC4: Cartography context included in world_state agent context
# ===========================================================================


class TestWorldStateContextIncludesCartography:
    """_build_agent_context("world_state") must include cartography context."""

    def test_cartography_markers_present(self):
        """World state context must contain cartography boundary markers."""
        pack = _make_pack(cartography=_make_cartography())
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "<!-- START: cartography -->" in ctx
        assert "<!-- END: cartography -->" in ctx

    def test_cartography_section_has_heading(self):
        """Cartography context must include the ## Cartography heading."""
        pack = _make_pack(cartography=_make_cartography())
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "## Cartography" in ctx

    def test_world_name_in_context(self):
        """Cartography context must include the world name."""
        pack = _make_pack(cartography=_make_cartography())
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "Testworld" in ctx

    def test_current_region_in_context(self):
        """Cartography context must show the current region."""
        pack = _make_pack(cartography=_make_cartography())
        state = _make_state(current_region="village")
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "The Village" in ctx
        assert "village" in ctx

    def test_world_state_context_still_present(self):
        """Adding cartography must not remove the existing world state context."""
        pack = _make_pack(cartography=_make_cartography())
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        # format_world_state_context output should still be there
        assert "<context>" in ctx
        assert "<user-input>" in ctx


# ===========================================================================
# AC5: No cartography — backward compatibility
# ===========================================================================


class TestWorldStateContextWithoutCartography:
    """When genre pack has no cartography, world state context is unchanged."""

    def test_no_cartography_markers_when_none(self):
        """No cartography markers should appear when pack has no cartography."""
        pack = _make_pack(cartography=None)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "<!-- START: cartography -->" not in ctx
        assert "<!-- END: cartography -->" not in ctx

    def test_world_state_context_works_without_pack(self):
        """World state context must work when orchestrator has no genre_pack at all."""
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=None)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "<context>" in ctx
        assert "<user-input>" in ctx

    def test_no_cartography_heading_when_none(self):
        """## Cartography heading should not appear without cartography config."""
        pack = _make_pack(cartography=None)
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "## Cartography" not in ctx


# ===========================================================================
# AC6: Region, routes, and discovery state formatted correctly
# ===========================================================================


class TestCartographyContextDetails:
    """Verify correct region, adjacent regions, routes, and discovery state."""

    def test_adjacent_regions_listed(self):
        """Adjacent regions must be listed in cartography context."""
        pack = _make_pack(cartography=_make_cartography())
        state = _make_state(current_region="village")
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "The Dark Forest" in ctx

    def test_route_name_in_context(self):
        """Route names must appear in cartography context."""
        pack = _make_pack(cartography=_make_cartography())
        state = _make_state(current_region="village")
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "Forest Path" in ctx

    def test_route_distance_and_danger_in_context(self):
        """Route distance and danger labels must appear."""
        pack = _make_pack(cartography=_make_cartography())
        state = _make_state(current_region="village")
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "short" in ctx.lower() or "SHORT" in ctx
        assert "moderate" in ctx.lower() or "MODERATE" in ctx

    def test_discovery_count_in_context(self):
        """Discovery summary must show regions discovered count."""
        pack = _make_pack(cartography=_make_cartography())
        state = _make_state(
            current_region="village",
            discovered_regions=["village"],
        )
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "1/2" in ctx  # 1 discovered out of 2 total regions

    def test_discovered_routes_in_context(self):
        """Discovered routes must be shown in the discovery summary."""
        pack = _make_pack(cartography=_make_cartography())
        state = _make_state(
            current_region="village",
            discovered_routes=["village→forest"],
        )
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "village→forest" in ctx

    def test_undiscovered_adjacent_marked_unknown(self):
        """Adjacent regions not yet discovered should be marked [unknown]."""
        pack = _make_pack(cartography=_make_cartography())
        state = _make_state(
            current_region="village",
            discovered_regions=["village"],  # forest NOT discovered
        )
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context("world_state", "I look around")

        assert "[unknown]" in ctx


# ===========================================================================
# Edge cases: Non-world_state agents unaffected
# ===========================================================================


class TestCartographyDoesNotLeakToOtherAgents:
    """Cartography context must only appear in world_state agent context."""

    @pytest.mark.parametrize("agent", ["narrator", "combat"])
    def test_no_cartography_for_other_agents(self, agent):
        """Cartography markers must not appear in non-world_state agent context."""
        pack = _make_pack(cartography=_make_cartography())
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=pack)
        ctx = orch._build_agent_context(agent, "I look around")

        assert "<!-- START: cartography -->" not in ctx
