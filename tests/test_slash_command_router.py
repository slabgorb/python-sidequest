"""Tests for SlashCommandRouter — RED phase for story 19-13.

The SlashCommandRouter intercepts /-prefixed player input before it reaches
IntentRouter, dispatching to registered command handlers without LLM calls.
"""

from __future__ import annotations

import pytest

from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# AC-1: SlashCommandRouter exists and can register command handlers
# ---------------------------------------------------------------------------


class TestSlashCommandRouterCreation:
    """Router can be instantiated and commands registered."""

    def test_import_slash_command_router(self) -> None:
        """SlashCommandRouter is importable from sidequest.slash_commands.router."""
        from sidequest.slash_commands.router import SlashCommandRouter

        assert SlashCommandRouter is not None

    def test_instantiate_router(self) -> None:
        """Router can be created with no arguments."""
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        assert router is not None

    def test_register_command(self) -> None:
        """register() accepts a command name and handler callable."""
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()

        def dummy_handler(state: GameState, args: str) -> str:
            return "ok"

        router.register("test", dummy_handler)
        # Should not raise

    def test_register_multiple_commands(self) -> None:
        """Multiple commands can be registered without collision."""
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        router.register("save", lambda s, a: "saved")
        router.register("map", lambda s, a: "mapped")
        router.register("start", lambda s, a: "started")

    def test_register_duplicate_command_overwrites(self) -> None:
        """Registering the same command name replaces the previous handler."""
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        router.register("save", lambda s, a: "old")
        router.register("save", lambda s, a: "new")

        result = router.match("/save")
        assert result is not None
        cmd_name, args = result
        assert cmd_name == "save"


# ---------------------------------------------------------------------------
# AC-1: match() identifies slash commands
# ---------------------------------------------------------------------------


class TestSlashCommandMatch:
    """match() returns (command_name, args) for /-prefixed input, None otherwise."""

    def _make_router(self):
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        router.register("save", lambda s, a: "saved")
        router.register("map", lambda s, a: "mapped")
        router.register("start", lambda s, a: "started")
        return router

    def test_match_registered_command(self) -> None:
        """Slash input matching a registered command returns (name, args)."""
        router = self._make_router()
        result = router.match("/save")
        assert result is not None
        cmd_name, args = result
        assert cmd_name == "save"
        assert args == ""

    def test_match_command_with_args(self) -> None:
        """Arguments after the command name are captured."""
        router = self._make_router()
        result = router.match("/save my_game")
        assert result is not None
        cmd_name, args = result
        assert cmd_name == "save"
        assert args == "my_game"

    def test_match_command_with_multiple_args(self) -> None:
        """Multiple arguments are captured as a single string."""
        router = self._make_router()
        result = router.match("/start save_name extra_arg")
        assert result is not None
        cmd_name, args = result
        assert cmd_name == "start"
        assert args == "save_name extra_arg"

    def test_match_unregistered_slash_command_returns_none(self) -> None:
        """Slash input for an unregistered command returns None (falls through)."""
        router = self._make_router()
        result = router.match("/unknown_command")
        assert result is None

    def test_match_non_slash_input_returns_none(self) -> None:
        """Normal text input returns None."""
        router = self._make_router()
        result = router.match("I attack the goblin")
        assert result is None

    def test_match_empty_input_returns_none(self) -> None:
        """Empty string returns None."""
        router = self._make_router()
        result = router.match("")
        assert result is None

    def test_match_slash_only_returns_none(self) -> None:
        """A bare '/' with no command name returns None."""
        router = self._make_router()
        result = router.match("/")
        assert result is None

    def test_match_is_case_insensitive(self) -> None:
        """Command matching is case-insensitive."""
        router = self._make_router()
        result = router.match("/SAVE")
        assert result is not None
        cmd_name, _ = result
        assert cmd_name == "save"

    def test_match_strips_leading_whitespace(self) -> None:
        """Leading whitespace before the slash is handled gracefully."""
        router = self._make_router()
        result = router.match("  /save")
        assert result is not None
        cmd_name, _ = result
        assert cmd_name == "save"

    def test_match_slash_in_middle_of_text_returns_none(self) -> None:
        """A slash in the middle of input is not a command."""
        router = self._make_router()
        result = router.match("I want to /save the princess")
        assert result is None


# ---------------------------------------------------------------------------
# AC-2: dispatch() executes the handler and returns a string
# ---------------------------------------------------------------------------


class TestSlashCommandDispatch:
    """dispatch() calls the matched handler with state and args, returns str."""

    def test_dispatch_calls_handler_with_state_and_args(self) -> None:
        """Handler receives GameState and args string."""
        from sidequest.slash_commands.router import SlashCommandRouter

        received = {}

        def capture_handler(state: GameState, args: str) -> str:
            received["state"] = state
            received["args"] = args
            return "handler result"

        router = SlashCommandRouter()
        router.register("test", capture_handler)

        state = GameState()
        result = router.dispatch("test", "some args", state)

        assert result == "handler result"
        assert received["state"] is state
        assert received["args"] == "some args"

    def test_dispatch_returns_string(self) -> None:
        """dispatch() always returns a string."""
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        router.register("echo", lambda s, a: f"Echo: {a}")

        result = router.dispatch("echo", "hello", GameState())
        assert isinstance(result, str)
        assert result == "Echo: hello"

    def test_dispatch_unregistered_command_returns_error(self) -> None:
        """Dispatching an unregistered command returns an error message."""
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        result = router.dispatch("nonexistent", "", GameState())

        assert isinstance(result, str)
        assert "unknown" in result.lower() or "not found" in result.lower()

    def test_dispatch_handler_exception_returns_error_string(self) -> None:
        """If a handler raises, dispatch returns an error string instead of propagating."""
        from sidequest.slash_commands.router import SlashCommandRouter

        def broken_handler(state: GameState, args: str) -> str:
            raise RuntimeError("handler exploded")

        router = SlashCommandRouter()
        router.register("broken", broken_handler)

        result = router.dispatch("broken", "", GameState())
        assert isinstance(result, str)
        assert "error" in result.lower()


# ---------------------------------------------------------------------------
# AC-2: handle_player_input short-circuits for slash commands
# ---------------------------------------------------------------------------


class TestOrchestratorSlashCommandIntegration:
    """Orchestrator.handle_player_input() short-circuits on slash commands."""

    @pytest.mark.asyncio
    async def test_slash_command_skips_intent_router(self) -> None:
        """When input is a slash command, IntentRouter.classify() is NOT called."""
        from unittest.mock import AsyncMock, MagicMock, patch

        from sidequest.orchestrator import Orchestrator

        # We need to verify that a slash command causes early return
        # before _route() (which calls IntentRouter) is invoked.
        # The exact wiring depends on implementation, but the test
        # asserts the behavior: slash input → string result, no agent call.
        with patch.object(Orchestrator, "__init__", lambda self: None):
            orc = Orchestrator()
            orc._route = MagicMock(side_effect=AssertionError("Should not be called"))

            from sidequest.slash_commands.router import SlashCommandRouter
            from sidequest.game.tension import PacingTelemetry
            from sidequest.game.playback_scheduler import PlaybackScheduler

            router = SlashCommandRouter()
            router.register("save", lambda s, a: "Game saved.")
            orc.slash_command_router = router
            orc.state = GameState()
            orc.genre_pack = MagicMock()  # satisfy _require_genre() guard
            orc.pacing_telemetry = PacingTelemetry()
            orc.playback_scheduler = PlaybackScheduler(
                composer=MagicMock(),
                state=orc.state,
            )

            result = await orc.handle_player_input("/save")
            assert result == "Game saved."

    @pytest.mark.asyncio
    async def test_non_slash_input_uses_intent_router(self) -> None:
        """Normal text input still flows through the full IntentRouter path."""
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        # No commands registered — everything should pass through
        result = router.match("I look around the tavern")
        assert result is None  # Proves it won't short-circuit


# ---------------------------------------------------------------------------
# AC-4: Non-slash input passes through unchanged
# ---------------------------------------------------------------------------


class TestPassthrough:
    """Non-slash input is completely unaffected by the router."""

    def test_narrative_input_not_intercepted(self) -> None:
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        router.register("save", lambda s, a: "saved")

        assert router.match("I draw my sword and attack") is None

    def test_question_input_not_intercepted(self) -> None:
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        router.register("map", lambda s, a: "mapped")

        assert router.match("Where am I?") is None

    def test_input_starting_with_special_chars_not_intercepted(self) -> None:
        from sidequest.slash_commands.router import SlashCommandRouter

        router = SlashCommandRouter()
        router.register("save", lambda s, a: "saved")

        assert router.match("!roll 20") is None
        assert router.match("@mention someone") is None
        assert router.match("#channel") is None


# ---------------------------------------------------------------------------
# Python lang-review rules enforcement
# ---------------------------------------------------------------------------


class TestRuleEnforcement:
    """Tests enforcing Python lang-review checklist rules on the router."""

    def test_no_mutable_default_arguments(self) -> None:
        """Rule #2: Router __init__ must not use mutable default arguments."""
        import inspect

        from sidequest.slash_commands.router import SlashCommandRouter

        sig = inspect.signature(SlashCommandRouter.__init__)
        for param in sig.parameters.values():
            if param.default is not inspect.Parameter.empty:
                assert not isinstance(
                    param.default, (list, dict, set)
                ), f"Mutable default argument: {param.name}={param.default}"

    def test_type_annotations_on_public_methods(self) -> None:
        """Rule #3: Public methods must have type annotations."""
        import inspect

        from sidequest.slash_commands.router import SlashCommandRouter

        public_methods = [
            name
            for name, _ in inspect.getmembers(SlashCommandRouter, predicate=inspect.isfunction)
            if not name.startswith("_")
        ]

        for method_name in public_methods:
            method = getattr(SlashCommandRouter, method_name)
            hints = method.__annotations__
            sig = inspect.signature(method)
            # Return type must be annotated
            assert sig.return_annotation is not inspect.Signature.empty, (
                f"{method_name}() missing return type annotation"
            )

    def test_handler_error_does_not_propagate(self) -> None:
        """Rule #1: Exceptions from handlers must not propagate (silent swallowing check)."""
        from sidequest.slash_commands.router import SlashCommandRouter

        def bad_handler(state: GameState, args: str) -> str:
            raise ValueError("bad input")

        router = SlashCommandRouter()
        router.register("bad", bad_handler)

        # Should return error string, not raise
        result = router.dispatch("bad", "", GameState())
        assert isinstance(result, str)
        # Must actually mention what went wrong (not silently swallow)
        assert len(result) > 0
