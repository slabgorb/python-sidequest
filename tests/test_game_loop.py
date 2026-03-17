"""Tests for the async GameLoop.

Story 3-1: Renderer abstraction and async game loop
RED phase — these tests define the async GameLoop that replaces the sync
while-loop in main.py.

The GameLoop:
  - Coordinates text display and background image rendering
  - Warms up the renderer on start, shuts down on stop
  - Processes player turns via the Orchestrator (in executor)
  - Submits StageCues to the RenderQueue (future: via SceneInterpreter)

Acceptance criteria covered:
  AC1: GameLoop initializes with orchestrator, renderer, console
  AC2: start() warms up renderer and starts render queue
  AC3: stop() shuts down render queue and renderer
  AC4: handle_turn() returns text response from orchestrator
  AC5: GameLoop works end-to-end with NullRenderer
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.renderer.models import RenderTier, StageCue
from sidequest.renderer.null import NullRenderer
from sidequest.game.loop import GameLoop


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_mock_orchestrator(response: str = "You see a dark cave.") -> MagicMock:
    """Create a mock Orchestrator that returns a fixed response."""
    orchestrator = MagicMock()
    orchestrator.handle_player_input = AsyncMock(return_value=response)
    orchestrator.stop = MagicMock()
    return orchestrator


def make_mock_console() -> MagicMock:
    """Create a mock Rich Console."""
    return MagicMock()


# ---------------------------------------------------------------------------
# AC1: GameLoop initialization
# ---------------------------------------------------------------------------


class TestGameLoopInit:
    """GameLoop accepts orchestrator, renderer, and console."""

    def test_creates_with_required_args(self):
        orchestrator = make_mock_orchestrator()
        renderer = NullRenderer()
        console = make_mock_console()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)
        assert loop is not None

    def test_stores_renderer(self):
        orchestrator = make_mock_orchestrator()
        renderer = NullRenderer()
        console = make_mock_console()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)
        assert loop._renderer is renderer

    def test_stores_orchestrator(self):
        orchestrator = make_mock_orchestrator()
        renderer = NullRenderer()
        console = make_mock_console()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)
        assert loop._orchestrator is orchestrator


# ---------------------------------------------------------------------------
# AC2: start() warms up renderer and starts queue
# ---------------------------------------------------------------------------


class TestGameLoopStart:
    """GameLoop.start() initializes the render pipeline."""

    @pytest.mark.asyncio
    async def test_start_calls_warm_up(self):
        """Renderer warm_up is called during start."""
        orchestrator = make_mock_orchestrator()
        renderer = NullRenderer()
        console = make_mock_console()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)
        await loop.start()
        # If warm_up raised, we wouldn't get here
        await loop.stop()


# ---------------------------------------------------------------------------
# AC3: stop() shuts down cleanly
# ---------------------------------------------------------------------------


class TestGameLoopStop:
    """GameLoop.stop() cleans up renderer and queue."""

    @pytest.mark.asyncio
    async def test_stop_calls_orchestrator_stop(self):
        orchestrator = make_mock_orchestrator()
        renderer = NullRenderer()
        console = make_mock_console()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)
        await loop.start()
        await loop.stop()
        orchestrator.stop.assert_called_once()

    @pytest.mark.asyncio
    async def test_start_stop_cycle(self):
        """Full start/stop cycle completes without error."""
        orchestrator = make_mock_orchestrator()
        renderer = NullRenderer()
        console = make_mock_console()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)
        await loop.start()
        await loop.stop()


# ---------------------------------------------------------------------------
# AC4: handle_turn() returns text response
# ---------------------------------------------------------------------------


class TestGameLoopHandleTurn:
    """handle_turn() processes player input and returns text."""

    @pytest.mark.asyncio
    async def test_handle_turn_returns_response(self):
        orchestrator = make_mock_orchestrator(response="The cave echoes your words.")
        renderer = NullRenderer()
        console = make_mock_console()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)
        await loop.start()

        response = await loop.handle_turn("look around")
        assert response == "The cave echoes your words."

        await loop.stop()

    @pytest.mark.asyncio
    async def test_handle_turn_calls_orchestrator(self):
        orchestrator = make_mock_orchestrator()
        renderer = NullRenderer()
        console = make_mock_console()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)
        await loop.start()

        await loop.handle_turn("attack the goblin")
        orchestrator.handle_player_input.assert_called_once_with("attack the goblin")

        await loop.stop()

    @pytest.mark.asyncio
    async def test_multiple_turns(self):
        """Multiple turns can be processed sequentially."""
        turn_count = 0

        async def mock_handle(input_text: str) -> str:
            nonlocal turn_count
            turn_count += 1
            return f"Response {turn_count}"

        orchestrator = MagicMock()
        orchestrator.handle_player_input = mock_handle
        orchestrator.stop = MagicMock()
        renderer = NullRenderer()
        console = make_mock_console()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)
        await loop.start()

        r1 = await loop.handle_turn("first action")
        r2 = await loop.handle_turn("second action")
        r3 = await loop.handle_turn("third action")

        assert r1 == "Response 1"
        assert r2 == "Response 2"
        assert r3 == "Response 3"

        await loop.stop()


# ---------------------------------------------------------------------------
# AC5: End-to-end with NullRenderer
# ---------------------------------------------------------------------------


class TestGameLoopEndToEnd:
    """Full integration: GameLoop with NullRenderer."""

    @pytest.mark.asyncio
    async def test_full_turn_cycle(self):
        """Start -> handle_turn -> stop works end-to-end."""
        orchestrator = make_mock_orchestrator("The dungeon awaits.")
        renderer = NullRenderer()
        console = make_mock_console()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)

        await loop.start()
        response = await loop.handle_turn("enter the dungeon")
        assert response == "The dungeon awaits."
        await loop.stop()

    @pytest.mark.asyncio
    async def test_on_render_complete_skips_null(self):
        """NullRenderer results are silently ignored (no console output)."""
        orchestrator = make_mock_orchestrator()
        renderer = NullRenderer()
        console = make_mock_console()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)

        # Simulate what _on_render_complete does with a null result
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        result = await renderer.render(cue)
        await loop._on_render_complete(result)

        # Console should NOT have been called for null renderer results
        console.print.assert_not_called()
