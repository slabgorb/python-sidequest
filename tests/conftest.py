"""Shared pytest fixtures for Sidequest UI tests.

Story 4-14: Headless Test Harness — provides reusable fixtures and helpers
for all Textual Pilot integration tests.

These fixtures depend on sidequest.testing which does not yet exist (RED state).
"""

from __future__ import annotations

import os
# Force Qt offscreen rendering — no visible windows or Dock icons during tests.
# Must be set before any PySide6/Qt import in any xdist worker.
os.environ["QT_QPA_PLATFORM"] = "offscreen"
# Prevent macOS from registering test processes as foreground apps (no Dock icon)
os.environ["QT_MAC_DISABLE_FOREGROUND_APPLICATION_TRANSFORM"] = "1"
# Suppress QtWebEngine GPU process spawning (NarrativeView uses QWebEngineView)
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-gpu --no-sandbox --single-process"

import pytest as _pytest


@_pytest.fixture(scope="session")
def qapp():
    """Session-scoped QApplication singleton — created once with offscreen platform.

    Must be requested (directly or via usefixtures) by any test that needs Qt widgets.
    The env vars above ensure offscreen rendering and no Dock icon.
    """
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app


import sqlite3 as _sqlite3

import sqlite_vec as _sqlite_vec

_real_connect = _sqlite3.connect


def _connect_with_vec(*args, **kwargs):
    """Wrapper that auto-loads sqlite-vec into every connection."""
    conn = _real_connect(*args, **kwargs)
    conn.enable_load_extension(True)
    _sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    return conn


_sqlite3.connect = _connect_with_vec  # type: ignore[assignment]

import asyncio
import logging
import os
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import asyncio
import pytest


@pytest.fixture(autouse=True)
def _ensure_event_loop():
    """Ensure an asyncio event loop exists for tests using get_event_loop()."""
    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())

from sidequest.game.character import Character
from sidequest.game.state import CombatState, GameState
from sidequest.game.world_builder import WorldBuilder
from sidequest.genre.models import Maturity


# ---------------------------------------------------------------------------
# Game state fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def game_state() -> GameState:
    """Standard test game state with a two-character party."""
    return GameState(
        characters=[
            Character(
                name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12
            ),
            Character(name="Elara", char_class="Wizard", race="Elf", hp=6, max_hp=6),
        ],
        location="The crossroads outside a small village",
        time_of_day="dusk",
        quest_log={"Find the missing merchant": "active"},
    )


@pytest.fixture
def combat_game_state(game_state: GameState) -> GameState:
    """Game state with active combat."""
    game_state.combat = CombatState(
        in_combat=True,
        turn_order=["Thrain", "Goblin", "Elara"],
        current_turn="Thrain",
        available_actions=["attack", "defend", "flee"],
        enemies=[{"name": "Goblin", "hp": 8, "max_hp": 8}],
        round_number=1,
    )
    return game_state


@pytest.fixture
def mock_orchestrator(game_state: GameState) -> MagicMock:
    """Mock orchestrator that returns canned responses."""
    orchestrator = MagicMock()
    orchestrator.handle_player_input = AsyncMock(return_value="You see a dark cave.")
    orchestrator.start = AsyncMock()
    orchestrator.stop = AsyncMock()
    orchestrator.state = game_state
    return orchestrator


@pytest.fixture
def saves_dir(tmp_path: Path) -> Path:
    """Temporary directory for save/load tests."""
    d = tmp_path / "saves"
    d.mkdir()
    return d


@pytest.fixture(autouse=True, scope="session")
def _test_image_file():
    """Ensure test image files exist for Discord image delivery tests."""
    paths = [
        Path("/tmp/test_image.png"),
        Path("/tmp/test_portrait.png"),
        Path("/tmp/test_scene.png"),
    ]
    created = []
    for p in paths:
        if not p.exists():
            p.write_bytes(b"\x89PNG\r\n\x1a\n")
            created.append(p)
    yield
    for p in created:
        p.unlink(missing_ok=True)


@pytest.fixture(autouse=True)
def _isolate_log_file_handlers(monkeypatch):
    """Prevent tests from writing to ~/.sidequest/logs/discord.log.

    Story 19-12: Tests that call run_discord() or other code paths attach
    FileHandlers to the 'sidequest' logger, polluting the production log
    with mock tracebacks and voice adapter spam.  This fixture:
    1. Strips any pre-existing FileHandlers from the logger tree before
       each test (in case a prior test leaked one).
    2. Monkey-patches logging.FileHandler so any new handler created
       during the test writes to /dev/null instead of the real log file.
    3. Cleans up after the test.
    """
    _real_file_handler = logging.FileHandler

    class _NullFileHandler(_real_file_handler):
        """FileHandler that always writes to /dev/null."""

        def __init__(self, *args, **kwargs):
            super().__init__(os.devnull, **kwargs)

    monkeypatch.setattr(logging, "FileHandler", _NullFileHandler)

    # Remove any FileHandlers already attached (leaked from earlier tests)
    for name in list(logging.Logger.manager.loggerDict) + ["sidequest"]:
        logger = logging.getLogger(name)
        for h in logger.handlers[:]:
            if isinstance(h, _real_file_handler):
                logger.removeHandler(h)
                h.close()

    yield

    # Final cleanup: remove anything added during this test
    for name in list(logging.Logger.manager.loggerDict) + ["sidequest"]:
        logger = logging.getLogger(name)
        for h in logger.handlers[:]:
            if isinstance(h, (_real_file_handler, _NullFileHandler)):
                logger.removeHandler(h)
                h.close()


@pytest.fixture(autouse=True)
def _ensure_event_loop():
    """Ensure there is a current event loop for sync test code that calls
    asyncio.get_event_loop().run_until_complete().  Python 3.14 removed the
    implicit loop, so we create one if absent and clean it up after the test.
    """
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            raise RuntimeError("closed")
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    yield
    # Leave cleanup to the loop; closing here can break async test suites


# ---------------------------------------------------------------------------
# WorldBuilder fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(params=[Maturity.FRESH, Maturity.EARLY, Maturity.MID, Maturity.VETERAN])
def world_at_every_maturity(request):
    """GameState at every maturity level."""
    return WorldBuilder("low_fantasy").at_maturity(request.param).build()


@pytest.fixture
def veteran_world():
    """Dense veteran-level GameState for testing late-game features."""
    return WorldBuilder("low_fantasy").at_maturity(Maturity.VETERAN).build()


# ---------------------------------------------------------------------------
# Orchestrator mocks for context builder testing
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_orchestrator_with_prompt_builder(game_state: GameState) -> MagicMock:
    """Properly mocked Orchestrator with PromptBuilder for context tests.
    
    Uses __new__ to bypass __init__ but adds all required attributes
    that _build_agent_context() and other methods depend on.
    """
    from sidequest.orchestrator import Orchestrator
    from sidequest.prompt_builder import PromptBuilder
    
    orch = Orchestrator.__new__(Orchestrator)
    orch.state = game_state
    orch.genre_pack = None
    orch.quiet_turn_count = 0
    orch.pacing_threshold = 3
    orch._theme = None
    orch._routing_config = None
    orch._pending_escalation_beats = []
    orch._wish_engine = MagicMock()
    orch._wish_engine.evaluate = MagicMock(return_value=None)
    orch._lore_retriever = None
    orch._continuity_corrections = ""
    from sidequest.agents.intent_router import IntentRouter
    orch.intent_router = IntentRouter(llm_enabled=False)
    orch._npc_prompt_builder = None
    
    # Scenario pack state (needed by _sync_prompt_builder_state)
    orch._scenario_pack = None
    orch._scenario_assignment = None
    orch._pacing_runtime = None
    orch._placed_evidence = []
    
    # PromptBuilder is now required
    orch.prompt_builder = PromptBuilder(
        genre_pack=None,
        state=game_state,
        wish_engine=orch._wish_engine,
        lore_retriever=orch._lore_retriever,
        npc_prompt_builder=None,
        intent_router=orch.intent_router,
    )
    
    return orch
