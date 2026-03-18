"""Tests for 8-22: Refactor nested asyncio.run pattern in TUI game loop.

RED phase — these tests verify the correct async patterns after refactoring:
  AC1: No nested asyncio.run() calls in the codebase
  AC2: Single event loop shared across TUI and game agent calls
  AC3: Proper await chains — no asyncio.run() inside already-running loops
  AC4: GameLoop.handle_turn properly awaits async orchestrator methods

Tests should FAIL now (proving the anti-pattern exists) and PASS after refactor.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import textwrap
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_game_state() -> GameState:
    return GameState(
        characters=[
            Character(name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12),
        ],
        location="The tavern",
        time_of_day="evening",
    )


SRC_ROOT = Path(__file__).resolve().parent.parent / "sidequest"


def _collect_asyncio_run_calls(filepath: Path) -> list[tuple[int, str]]:
    """Parse a Python file and return (line_number, enclosing_function) for each asyncio.run() call.

    Only counts calls *inside* async functions (nested asyncio.run).
    Top-level or sync function calls to asyncio.run() are excluded.
    """
    source = filepath.read_text()
    tree = ast.parse(source, filename=str(filepath))
    hits: list[tuple[int, str]] = []

    class Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self._in_async: list[str] = []

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            self._in_async.append(node.name)
            self.generic_visit(node)
            self._in_async.pop()

        def visit_Call(self, node: ast.Call) -> None:
            if self._in_async and _is_asyncio_run(node):
                hits.append((node.lineno, self._in_async[-1]))
            self.generic_visit(node)

    def _is_asyncio_run(node: ast.Call) -> bool:
        """Check if a Call node is asyncio.run(...)."""
        func = node.func
        if isinstance(func, ast.Attribute) and func.attr == "run":
            if isinstance(func.value, ast.Name) and func.value.id == "asyncio":
                return True
        return False

    Visitor().visit(tree)
    return hits


# ---------------------------------------------------------------------------
# AC1: No nested asyncio.run() in async functions
# ---------------------------------------------------------------------------


class TestNoNestedAsyncioRun:
    """AC1 + AC4: asyncio.run() must never appear inside an async function."""

    def test_no_nested_asyncio_run_in_app(self):
        """ui/app.py must not call asyncio.run() inside async methods."""
        filepath = SRC_ROOT / "ui" / "app.py"
        hits = _collect_asyncio_run_calls(filepath)
        assert hits == [], (
            f"Found nested asyncio.run() in async functions in ui/app.py: "
            f"{[f'line {line} in {func}()' for line, func in hits]}"
        )

    def test_no_nested_asyncio_run_in_game_loop(self):
        """game/loop.py must not call asyncio.run() inside async methods."""
        filepath = SRC_ROOT / "game" / "loop.py"
        hits = _collect_asyncio_run_calls(filepath)
        assert hits == [], (
            f"Found nested asyncio.run() in async functions in game/loop.py: "
            f"{[f'line {line} in {func}()' for line, func in hits]}"
        )

    def test_no_nested_asyncio_run_in_orchestrator(self):
        """orchestrator.py must not call asyncio.run() inside async methods."""
        filepath = SRC_ROOT / "orchestrator.py"
        hits = _collect_asyncio_run_calls(filepath)
        assert hits == [], (
            f"Found nested asyncio.run() in async functions in orchestrator.py: "
            f"{[f'line {line} in {func}()' for line, func in hits]}"
        )

    def test_no_nested_asyncio_run_anywhere_in_sidequest(self):
        """No file under sidequest/ should have asyncio.run() inside an async function."""
        all_hits: list[tuple[str, int, str]] = []
        for py_file in SRC_ROOT.rglob("*.py"):
            if "__pycache__" in str(py_file):
                continue
            hits = _collect_asyncio_run_calls(py_file)
            for line, func in hits:
                all_hits.append((str(py_file.relative_to(SRC_ROOT)), line, func))
        assert all_hits == [], (
            f"Found nested asyncio.run() calls:\n"
            + "\n".join(f"  {f}:{line} in {func}()" for f, line, func in all_hits)
        )


# ---------------------------------------------------------------------------
# AC2: TUI _handle_command properly awaits orchestrator (no thread+run hack)
# ---------------------------------------------------------------------------


class TestTUIAwaitChain:
    """AC2 + AC3: The TUI app must await orchestrator methods directly."""

    def test_handle_command_does_not_use_asyncio_run(self):
        """_handle_command should await orchestrator directly, not via asyncio.run()."""
        filepath = SRC_ROOT / "ui" / "app.py"
        source = filepath.read_text()

        # The anti-pattern: asyncio.to_thread(lambda: asyncio.run(...))
        assert "asyncio.run(self.orchestrator" not in source, (
            "_handle_command still uses asyncio.run(self.orchestrator...) — "
            "should await directly or use a proper thread-safe pattern"
        )

    def test_prime_orchestrator_does_not_use_asyncio_run(self):
        """_prime_orchestrator should await orchestrator directly."""
        filepath = SRC_ROOT / "ui" / "app.py"
        source = filepath.read_text()

        # Count occurrences — should be zero after refactor
        count = source.count("asyncio.run(self.orchestrator")
        assert count == 0, (
            f"Found {count} occurrences of asyncio.run(self.orchestrator...) in app.py — "
            "all should be replaced with proper await"
        )

    def test_handle_command_awaits_orchestrator(self):
        """_handle_command should contain 'await self.orchestrator.handle_player_input'."""
        filepath = SRC_ROOT / "ui" / "app.py"
        source = filepath.read_text()
        assert "await self.orchestrator.handle_player_input" in source, (
            "_handle_command should directly await self.orchestrator.handle_player_input()"
        )


# ---------------------------------------------------------------------------
# AC2: handle_player_input works from running event loop
# ---------------------------------------------------------------------------


class TestHandlePlayerInputFromRunningLoop:
    """AC2: handle_player_input must be callable from an already-running event loop."""

    @pytest.mark.asyncio
    async def test_handle_player_input_works_in_running_loop(self):
        """Calling handle_player_input from a running loop must not raise RuntimeError."""
        from sidequest.orchestrator import Orchestrator

        state = make_game_state()
        orch = Orchestrator(state=state)

        # Mock the session.send to avoid actual subprocess calls
        for session in orch.sessions.values():
            session.send = MagicMock(return_value="You look around the tavern.")

        # This must work without raising "cannot be called from a running event loop"
        result = await orch.handle_player_input("look around")
        assert isinstance(result, str)
        assert len(result) > 0


# ---------------------------------------------------------------------------
# AC2: GameLoop.handle_turn returns a string, not a coroutine
# ---------------------------------------------------------------------------


class TestGameLoopHandleTurn:
    """AC2: GameLoop.handle_turn must properly handle async orchestrator."""

    @pytest.mark.asyncio
    async def test_handle_turn_returns_string(self):
        """handle_turn must return a string response, never a coroutine object."""
        from sidequest.game.loop import GameLoop
        from sidequest.renderer.null import NullRenderer

        mock_orch = MagicMock()
        mock_orch.handle_player_input = AsyncMock(return_value="A dark corridor stretches ahead.")

        renderer = NullRenderer()
        from rich.console import Console
        console = Console(file=open("/dev/null", "w"))

        loop = GameLoop(mock_orch, renderer, console)

        result = await loop.handle_turn("go north")
        assert isinstance(result, str), (
            f"handle_turn returned {type(result).__name__} instead of str — "
            "likely passing an async function to run_in_executor"
        )
        assert result == "A dark corridor stretches ahead."

    @pytest.mark.asyncio
    async def test_handle_turn_does_not_nest_event_loops(self):
        """handle_turn must not call asyncio.run() which would nest event loops."""
        from sidequest.game.loop import GameLoop
        from sidequest.renderer.null import NullRenderer

        mock_orch = MagicMock()
        mock_orch.handle_player_input = AsyncMock(return_value="You see a cave.")

        renderer = NullRenderer()
        from rich.console import Console
        console = Console(file=open("/dev/null", "w"))

        loop = GameLoop(mock_orch, renderer, console)

        # If handle_turn internally uses asyncio.run(), this will raise
        # RuntimeError: asyncio.run() cannot be called from a running event loop
        result = await loop.handle_turn("enter cave")
        assert result == "You see a cave."


# ---------------------------------------------------------------------------
# AC3: to_thread pattern (if used) must not wrap asyncio.run
# ---------------------------------------------------------------------------


class TestToThreadPattern:
    """AC3: If asyncio.to_thread is used, it must not wrap asyncio.run()."""

    def test_no_to_thread_wrapping_asyncio_run(self):
        """asyncio.to_thread(lambda: asyncio.run(...)) is the anti-pattern."""
        filepath = SRC_ROOT / "ui" / "app.py"
        source = filepath.read_text()

        # The exact anti-pattern: to_thread spawning a new event loop
        assert "to_thread" not in source or "asyncio.run" not in source, (
            "app.py uses both asyncio.to_thread and asyncio.run — "
            "this is the nested event loop anti-pattern"
        )

    def test_lambda_asyncio_run_absent(self):
        """lambda: asyncio.run(...) should not appear anywhere in the source."""
        filepath = SRC_ROOT / "ui" / "app.py"
        source = filepath.read_text()
        assert "lambda: asyncio.run(" not in source, (
            "Found lambda: asyncio.run() pattern — creates nested event loops"
        )


# ---------------------------------------------------------------------------
# AC4: Orchestrator.handle_player_input is properly async
# ---------------------------------------------------------------------------


class TestOrchestratorAsync:
    """AC4: Orchestrator.handle_player_input remains async and awaitable."""

    def test_handle_player_input_is_coroutine_function(self):
        """handle_player_input must be an async def."""
        from sidequest.orchestrator import Orchestrator
        assert inspect.iscoroutinefunction(Orchestrator.handle_player_input), (
            "handle_player_input must be async def"
        )

    def test_orchestrator_start_is_async(self):
        """start() must be async."""
        from sidequest.orchestrator import Orchestrator
        assert inspect.iscoroutinefunction(Orchestrator.start)

    def test_orchestrator_stop_is_async(self):
        """stop() must be async."""
        from sidequest.orchestrator import Orchestrator
        assert inspect.iscoroutinefunction(Orchestrator.stop)
