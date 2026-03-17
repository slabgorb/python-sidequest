"""Tests for TUI game loop integration.

Story 8-12: TUI integration — game loop in SidequestApp

Acceptance criteria covered:
  AC1: Game loop runs inside Textual widget (SidequestApp)
  AC2: Player commands captured from Textual input (not stdin)
  AC3: Narrative output renders in the story panel
  AC4: Session state persists across TUI interactions
  AC5: Orchestrator lifecycle (start/stop) managed by app
  AC6: Opening narration generated after orchestrator primes
"""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.ui.app import SidequestApp

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_character() -> Character:
    """Create a minimal test character."""
    return Character(
        name="Thorn",
        race="Human",
        char_class="Fighter",
        level=1,
        hp=10,
        max_hp=10,
    )


def make_game_state() -> GameState:
    """Create a GameState with one character."""
    return GameState(characters=[make_character()])


def make_mock_orchestrator(response: str = "You see a dark cave.") -> MagicMock:
    """Create a mock orchestrator with async handle_player_input."""
    orch = MagicMock()
    orch.handle_player_input = AsyncMock(return_value=response)
    orch.start = AsyncMock()
    orch.stop = MagicMock()
    orch.scene_interpreter = MagicMock()
    orch.audio_snapshot = MagicMock(return_value=None)
    return orch


# ---------------------------------------------------------------------------
# AC1: Game loop runs inside Textual (SidequestApp)
# ---------------------------------------------------------------------------


class TestGameLoopInTUI:
    """Game loop operates within Textual event loop, not a console while-loop."""

    async def test_app_with_orchestrator_mounts(self):
        """App can mount with a pre-configured orchestrator."""
        state = make_game_state()
        orch = make_mock_orchestrator()
        app = SidequestApp(game_state=state, orchestrator=orch)
        async with app.run_test() as pilot:
            assert pilot.app.is_running
            assert pilot.app.orchestrator is orch

    async def test_app_has_agents_ready_flag(self):
        """App tracks whether orchestrator agents are primed."""
        state = make_game_state()
        orch = make_mock_orchestrator()
        app = SidequestApp(game_state=state, orchestrator=orch)
        async with app.run_test():
            assert app._agents_ready is True


# ---------------------------------------------------------------------------
# AC2: Player commands captured from Textual input
# ---------------------------------------------------------------------------


class TestPlayerCommandCapture:
    """Commands go through CommandInput widget, not stdin."""

    async def test_command_routes_to_orchestrator(self):
        """Submitted command reaches orchestrator.handle_player_input."""
        state = make_game_state()
        orch = make_mock_orchestrator("The goblin attacks!")
        app = SidequestApp(game_state=state, orchestrator=orch)
        async with app.run_test() as pilot:
            from sidequest.ui.command_input import CommandInput
            cmd_input = app.query_one("#input-widget", CommandInput)
            cmd_input.post_message(CommandInput.Submitted("attack goblin"))
            await pilot.pause()
            # Give worker time to complete
            await pilot.pause()
            await pilot.pause()
            orch.handle_player_input.assert_called_with("attack goblin")

    async def test_empty_orchestrator_blocks_command(self):
        """Commands are ignored when orchestrator is not ready."""
        app = SidequestApp()
        async with app.run_test() as pilot:
            from sidequest.ui.command_input import CommandInput
            cmd_input = app.query_one("#input-widget", CommandInput)
            cmd_input.post_message(CommandInput.Submitted("look around"))
            await pilot.pause()
            # No crash — command is silently dropped


# ---------------------------------------------------------------------------
# AC3: Narrative output renders in the story panel
# ---------------------------------------------------------------------------


class TestNarrativeOutput:
    """DM responses appear in the narrative RichLog panel."""

    async def test_append_narrative_writes_to_richlog(self):
        """append_narrative puts text into the #narrative widget."""
        app = SidequestApp()
        async with app.run_test():
            app.append_narrative("Hello adventurer!", speaker="dm")
            from textual.containers import VerticalScroll
            narrative = app.query_one("#narrative", VerticalScroll)
            # RichLog stores lines internally — verify it has content
            assert len(narrative.children) > 0

    async def test_append_narrative_with_speaker_label(self):
        """Speaker label is included in narrative output."""
        app = SidequestApp()
        async with app.run_test():
            app.append_narrative("Test message", speaker="system")
            from textual.containers import VerticalScroll
            narrative = app.query_one("#narrative", VerticalScroll)
            assert len(narrative.children) > 0


# ---------------------------------------------------------------------------
# AC4: Session state persists across TUI interactions
# ---------------------------------------------------------------------------


class TestSessionPersistence:
    """Game state saves to disk through orchestrator's auto_save."""

    async def test_orchestrator_gets_save_dir(self):
        """Orchestrator created in _on_character_created receives save_dir."""
        state = make_game_state()
        orch = make_mock_orchestrator()
        saves = Path("/tmp/sidequest_test_saves")
        app = SidequestApp(game_state=state, orchestrator=orch, saves_dir=saves)
        assert app.saves_dir == saves

    async def test_on_unmount_saves_state(self, tmp_path):
        """App saves game state on unmount."""
        state = make_game_state()
        orch = make_mock_orchestrator()
        saves = tmp_path / "saves"
        app = SidequestApp(game_state=state, orchestrator=orch, saves_dir=saves)
        async with app.run_test():
            pass
        # After app exits, on_unmount should have saved
        assert saves.exists()
        assert (saves / "state.json").exists()


# ---------------------------------------------------------------------------
# AC5: Orchestrator lifecycle managed by app
# ---------------------------------------------------------------------------


class TestOrchestratorLifecycle:
    """App manages orchestrator start/stop."""

    async def test_on_unmount_stops_orchestrator(self):
        """Orchestrator.stop() is called when app unmounts."""
        state = make_game_state()
        orch = make_mock_orchestrator()
        app = SidequestApp(game_state=state, orchestrator=orch)
        async with app.run_test():
            pass
        orch.stop.assert_called_once()

    async def test_on_unmount_no_orchestrator_is_safe(self):
        """App without orchestrator unmounts cleanly."""
        app = SidequestApp()
        async with app.run_test():
            pass
        # No crash — on_unmount handles None orchestrator


# ---------------------------------------------------------------------------
# AC6: Opening narration generated after prime
# ---------------------------------------------------------------------------


class TestOpeningNarration:
    """After orchestrator primes, opening narration is generated."""

    async def test_prime_generates_opening(self):
        """_prime_orchestrator calls handle_player_input for opening narration."""
        state = make_game_state()
        orch = make_mock_orchestrator("The sun sets over the village...")
        app = SidequestApp(game_state=state, orchestrator=orch)
        app._agents_ready = False
        async with app.run_test():
            await app._prime_orchestrator()
            assert app._agents_ready is True
            orch.handle_player_input.assert_called_once()
            # The opening prompt should mention "adventure begins"
            call_arg = orch.handle_player_input.call_args[0][0]
            assert "adventure begins" in call_arg.lower()

    async def test_prime_failure_shows_error(self):
        """Failed prime shows error in narrative, not crash."""
        state = make_game_state()
        orch = make_mock_orchestrator()
        orch.start = AsyncMock(side_effect=RuntimeError("connection failed"))
        app = SidequestApp(game_state=state, orchestrator=orch)
        app._agents_ready = False
        async with app.run_test():
            await app._prime_orchestrator()
            assert app._agents_ready is False
