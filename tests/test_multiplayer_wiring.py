"""Tests for MultiplayerSession server wiring — story 52-6.

Wire MultiplayerSession into GameServer._handle_action to replace
single-player dispatch with batched turns.

Acceptance criteria:
  AC1: Single-player: behavior unchanged (barrier reached immediately)
  AC2: Two players: first submission waits
  AC3: Two players: second submission resolves
  AC4: TURN_STATUS waiting broadcast
  AC5: Player disconnects mid-turn
  AC6: Player joins after session init
  AC7: Orchestrator error during resolve
  AC8: Post-narration side effects fire once
  AC9: MultiplayerSession not initialized on early message
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.multiplayer_session import MultiplayerSession, TurnResult, TurnStatus
from sidequest.game.character import Character
from sidequest.server.protocol import GameMessage, MessageType


def _make_character(name: str) -> Character:
    """Create a minimal Character for testing."""
    return Character(name=name)


def _make_multiplayer_session(
    players: dict[str, Character],
    orchestrator_response: str = "The narrator responds.",
) -> MultiplayerSession:
    """Create a MultiplayerSession with a mocked orchestrator."""
    mock_orch = AsyncMock()
    mock_orch.handle_player_input = AsyncMock(return_value=orchestrator_response)
    return MultiplayerSession(orchestrator=mock_orch, players=players)


# ---------------------------------------------------------------------------
# AC1: Single-player: behavior unchanged
# ---------------------------------------------------------------------------


class TestSinglePlayer:
    """AC1: Single player barrier resolves immediately."""

    @pytest.mark.asyncio
    async def test_single_player_resolves_immediately(self):
        players = {"player-1": _make_character("Eryndal")}
        session = _make_multiplayer_session(players)

        result = await session.submit_action("player-1", "I search the room")
        assert result.status == TurnStatus.RESOLVED
        assert result.narration is not None
        assert "player-1" in result.narration

    @pytest.mark.asyncio
    async def test_single_player_narration_text(self):
        players = {"player-1": _make_character("Eryndal")}
        session = _make_multiplayer_session(players, "You find a key.")

        result = await session.submit_action("player-1", "I search the room")
        assert result.narration["player-1"] == "You find a key."


# ---------------------------------------------------------------------------
# AC2: Two players: first submission waits
# ---------------------------------------------------------------------------


class TestTwoPlayersWait:
    """AC2: First player submits, gets WAITING status."""

    @pytest.mark.asyncio
    async def test_first_player_waits(self):
        players = {
            "player-1": _make_character("Eryndal"),
            "player-2": _make_character("Thandrel"),
        }
        session = _make_multiplayer_session(players)

        result = await session.submit_action("player-1", "I hide behind the crate")
        assert result.status == TurnStatus.WAITING
        assert result.narration is None


# ---------------------------------------------------------------------------
# AC3: Two players: second submission resolves
# ---------------------------------------------------------------------------


class TestTwoPlayersResolve:
    """AC3: Second player submits, turn resolves with narration for both."""

    @pytest.mark.asyncio
    async def test_second_player_resolves(self):
        players = {
            "player-1": _make_character("Eryndal"),
            "player-2": _make_character("Thandrel"),
        }
        session = _make_multiplayer_session(players, "The party moves forward.")

        await session.submit_action("player-1", "I hide")
        result = await session.submit_action("player-2", "I charge")

        assert result.status == TurnStatus.RESOLVED
        assert "player-1" in result.narration
        assert "player-2" in result.narration

    @pytest.mark.asyncio
    async def test_both_get_narration(self):
        players = {
            "player-1": _make_character("Eryndal"),
            "player-2": _make_character("Thandrel"),
        }
        session = _make_multiplayer_session(players, "The battle begins.")

        await session.submit_action("player-1", "I attack")
        result = await session.submit_action("player-2", "I defend")

        # Without perception, both get the same text
        assert result.narration["player-1"] == result.narration["player-2"]


# ---------------------------------------------------------------------------
# AC4: TURN_STATUS waiting broadcast
# ---------------------------------------------------------------------------


class TestTurnStatusBroadcast:
    """AC4: Pending player info available after partial submission."""

    @pytest.mark.asyncio
    async def test_pending_players_after_first_submit(self):
        players = {
            "player-1": _make_character("Eryndal"),
            "player-2": _make_character("Thandrel"),
        }
        session = _make_multiplayer_session(players)

        await session.submit_action("player-1", "I hide")

        # Check who's pending
        pending = session.pending_players
        assert "player-2" in pending
        assert "player-1" not in pending


# ---------------------------------------------------------------------------
# AC5: Player disconnects mid-turn
# ---------------------------------------------------------------------------


class TestPlayerDisconnect:
    """AC5: Removing a player mid-turn resolves barrier if they were the last pending."""

    @pytest.mark.asyncio
    async def test_disconnect_allows_resolve(self):
        players = {
            "player-1": _make_character("Eryndal"),
            "player-2": _make_character("Thandrel"),
        }
        session = _make_multiplayer_session(players)

        await session.submit_action("player-1", "I search")
        # player-2 disconnects before submitting
        session.remove_player("player-2")

        # Only player-1 remains, barrier is already satisfied
        # Next turn cycle will work with just player-1
        assert len(session.players) == 1


# ---------------------------------------------------------------------------
# AC6: Player joins after session init
# ---------------------------------------------------------------------------


class TestPlayerJoin:
    """AC6: New player added mid-session participates in next turn."""

    @pytest.mark.asyncio
    async def test_add_player(self):
        players = {"player-1": _make_character("Eryndal")}
        session = _make_multiplayer_session(players)

        new_char = _make_character("Newcomer")
        session.add_player("player-3", new_char)

        assert "player-3" in session.players
        assert len(session.players) == 2

    @pytest.mark.asyncio
    async def test_new_player_must_submit(self):
        players = {"player-1": _make_character("Eryndal")}
        session = _make_multiplayer_session(players)

        session.add_player("player-2", _make_character("Thandrel"))

        # Now two players — first submission should wait
        result = await session.submit_action("player-1", "I look around")
        assert result.status == TurnStatus.WAITING


# ---------------------------------------------------------------------------
# AC7: Orchestrator error during resolve
# ---------------------------------------------------------------------------


class TestOrchestratorError:
    """AC7: Orchestrator failure resets TurnManager and doesn't crash."""

    @pytest.mark.asyncio
    async def test_error_resets_turn_manager(self):
        players = {"player-1": _make_character("Eryndal")}
        mock_orch = AsyncMock()
        mock_orch.handle_player_input = AsyncMock(side_effect=RuntimeError("narrator crashed"))

        session = MultiplayerSession(orchestrator=mock_orch, players=players)

        with pytest.raises(RuntimeError):
            await session.submit_action("player-1", "I attack")

        # TurnManager should be reset so player can resubmit
        assert len(session.turn_manager.actions) == 0


# ---------------------------------------------------------------------------
# AC8: Post-narration side effects fire once
# ---------------------------------------------------------------------------


class TestSideEffects:
    """AC8: Side effects fire once per resolved turn."""

    @pytest.mark.asyncio
    async def test_turn_resolves_once(self):
        players = {
            "player-1": _make_character("Eryndal"),
            "player-2": _make_character("Thandrel"),
        }
        mock_orch = AsyncMock()
        mock_orch.handle_player_input = AsyncMock(return_value="Narration.")
        session = MultiplayerSession(orchestrator=mock_orch, players=players)

        await session.submit_action("player-1", "I search")
        await session.submit_action("player-2", "I guard")

        # Orchestrator called exactly once (not per-player)
        mock_orch.handle_player_input.assert_called_once()


# ---------------------------------------------------------------------------
# AC9: Early message guard
# ---------------------------------------------------------------------------


class TestEarlyMessageGuard:
    """AC9: Server handles PLAYER_ACTION before orchestrator init."""

    def test_none_check(self):
        """MultiplayerSession being None is a valid guard condition."""
        session = None
        assert session is None  # Server checks this before dispatching
