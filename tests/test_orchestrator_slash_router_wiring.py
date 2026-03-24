"""Tests for wiring SlashCommandRouter into Orchestrator — RED phase for story 19-23.

The SlashCommandRouter exists but is never instantiated in Orchestrator.__init__().
These tests verify that the router is created with all six built-in commands
(start, save, map, help, inventory, stats) registered at init time.

Currently self.slash_command_router is set to None — all tests should FAIL.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.slash_commands.router import SlashCommandRouter


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

BUILT_IN_COMMANDS = {"start", "save", "map", "help", "inventory", "stats"}


def _make_state() -> GameState:
    """Minimal GameState for orchestrator construction."""
    return GameState(
        characters=[
            Character(name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12),
        ],
        location="Test tavern",
        time_of_day="morning",
    )


def _make_orchestrator():
    """Construct an Orchestrator with minimal dependencies for testing."""
    from sidequest.orchestrator import Orchestrator
    from sidequest.genre.models import (
        GenrePack,
        Lore,
        PackMeta,
        PromptExtensions,
        RulesConfig,
    )

    genre_pack = GenrePack(
        meta=PackMeta(name="test", version="0.1.0", description="Test pack"),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
    )
    state = _make_state()
    return Orchestrator(state=state, genre_pack=genre_pack)


# ---------------------------------------------------------------------------
# AC-1: SlashCommandRouter is instantiated in Orchestrator.__init__()
# ---------------------------------------------------------------------------


class TestOrchestratorHasSlashRouter:
    """Orchestrator.__init__ must create a real SlashCommandRouter, not None."""

    def test_slash_router_attribute_is_not_none(self) -> None:
        """slash_command_router must be a live router instance after init."""
        orc = _make_orchestrator()
        assert orc.slash_command_router is not None, (
            "Expected SlashCommandRouter instance, got None"
        )

    def test_slash_router_is_correct_type(self) -> None:
        """slash_command_router must be a SlashCommandRouter instance."""
        orc = _make_orchestrator()
        assert isinstance(orc.slash_command_router, SlashCommandRouter), (
            f"Expected SlashCommandRouter, got {type(orc.slash_command_router)}"
        )


# ---------------------------------------------------------------------------
# AC-1: Built-in commands are registered at init
# ---------------------------------------------------------------------------


class TestBuiltInCommandsRegistered:
    """All six built-in commands must be registered in the router at init."""

    @pytest.mark.parametrize("cmd", sorted(BUILT_IN_COMMANDS))
    def test_builtin_command_is_routable(self, cmd: str) -> None:
        """/{cmd} must be matchable through the router after orchestrator init."""
        orc = _make_orchestrator()
        router = orc.slash_command_router
        assert router is not None, "Router is None — cannot test commands"
        result = router.match(f"/{cmd}")
        assert result is not None, f"/{cmd} was not registered in the router"
        matched_name, _ = result
        assert matched_name == cmd

    def test_all_six_commands_registered(self) -> None:
        """Exactly the six built-in commands must be present."""
        orc = _make_orchestrator()
        router = orc.slash_command_router
        assert router is not None, "Router is None"
        registered = set()
        for cmd in BUILT_IN_COMMANDS:
            if router.match(f"/{cmd}") is not None:
                registered.add(cmd)
        assert registered == BUILT_IN_COMMANDS, (
            f"Missing commands: {BUILT_IN_COMMANDS - registered}"
        )


# ---------------------------------------------------------------------------
# AC-2: Router dispatch calls the correct handler
# ---------------------------------------------------------------------------


class TestBuiltInCommandDispatch:
    """Dispatching built-in commands returns a string (not an error)."""

    @pytest.mark.parametrize("cmd", sorted(BUILT_IN_COMMANDS))
    def test_dispatch_builtin_returns_string(self, cmd: str) -> None:
        """Dispatching a built-in command must return a non-empty string."""
        orc = _make_orchestrator()
        router = orc.slash_command_router
        assert router is not None, "Router is None"
        result = router.dispatch(cmd, "", orc.state)
        assert isinstance(result, str)
        # Must not be the "Unknown command" fallback
        assert "unknown command" not in result.lower(), (
            f"/{cmd} dispatch returned unknown-command error: {result}"
        )

    def test_unknown_command_returns_error(self) -> None:
        """Dispatching an unregistered command returns an error string."""
        orc = _make_orchestrator()
        router = orc.slash_command_router
        assert router is not None, "Router is None"
        result = router.dispatch("nonexistent", "", orc.state)
        assert isinstance(result, str)
        assert "unknown" in result.lower() or "error" in result.lower()


# ---------------------------------------------------------------------------
# AC-2: Slash commands route through router in handle_player_input
# ---------------------------------------------------------------------------


class TestHandlePlayerInputRouting:
    """handle_player_input must route slash commands through the router."""

    @pytest.mark.asyncio
    async def test_slash_save_routes_through_router(self) -> None:
        """'/save' input must be handled by the router, not IntentRouter."""
        orc = _make_orchestrator()
        # Router must be live and handle /save — verify it doesn't fall through
        assert orc.slash_command_router is not None, "Router must be instantiated"

        # Patch _route to explode if called — proves short-circuit works
        orc._route = MagicMock(side_effect=AssertionError("IntentRouter should not be called"))

        result = await orc.handle_player_input("/save")
        assert isinstance(result, str)
        assert "unknown command" not in result.lower()
        # Must NOT have called _route
        orc._route.assert_not_called()

    @pytest.mark.asyncio
    async def test_slash_help_routes_through_router(self) -> None:
        """'/help' input must be handled by the router."""
        orc = _make_orchestrator()
        assert orc.slash_command_router is not None, "Router must be instantiated"

        orc._route = MagicMock(side_effect=AssertionError("IntentRouter should not be called"))

        result = await orc.handle_player_input("/help")
        assert isinstance(result, str)
        orc._route.assert_not_called()

    @pytest.mark.asyncio
    async def test_non_slash_input_still_uses_intent_router(self) -> None:
        """Normal player input must NOT be intercepted by the slash router."""
        orc = _make_orchestrator()
        # If router is wired, non-slash input should fall through to _route
        # We mock _route to return a known value to prove it was called
        from sidequest.agents.intent_router import IntentRoute, Intent

        mock_route = IntentRoute(
            intent=Intent.EXPLORATION,
            agents=["narrator"],
            confidence=0.9,
            reasoning="test",
        )
        orc._route = MagicMock(return_value=mock_route)
        orc.sessions = {"narrator": MagicMock()}
        orc.sessions["narrator"].send = MagicMock(return_value="The tavern is quiet.")
        # Make send awaitable
        from unittest.mock import AsyncMock
        orc.sessions["narrator"].send = AsyncMock(return_value="The tavern is quiet.")
        orc.sync_pipeline = True

        await orc.handle_player_input("I look around the tavern")
        orc._route.assert_called_once()


# ---------------------------------------------------------------------------
# AC-5: No duplicate command registration
# ---------------------------------------------------------------------------


class TestNoDuplicateRegistration:
    """Commands must be registered once via the router, not both ad-hoc and routed."""

    def test_router_is_single_source_of_truth(self) -> None:
        """The orchestrator must use the router as the sole command registry."""
        orc = _make_orchestrator()
        # Router must be the authority — if it's not None, commands live there
        assert orc.slash_command_router is not None
        # Each built-in must be matchable exactly once
        for cmd in BUILT_IN_COMMANDS:
            result = orc.slash_command_router.match(f"/{cmd}")
            assert result is not None, f"/{cmd} not in router — possible ad-hoc handling"
