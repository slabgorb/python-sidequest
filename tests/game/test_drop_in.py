"""Tests for drop-in mid-session — new player joins without restarting.

Story 14-3: Drop-in mid-session — new player joins without restarting
RED phase — these tests define the add_player flow on MultiplayerSession
and TurnManager that allows a new player to join an active game.

FR40: Players can join or leave mid-session without disrupting the game.

Architecture:
  - MultiplayerSession.add_player(player_id, character) adds a player mid-game
  - TurnManager.add_player(player_id) extends the barrier without disrupting in-flight turns
  - GameState.characters list is updated with the new character
  - If a turn is in progress, new player participates starting NEXT turn
  - If no turn is in progress (PENDING, no submissions), new player joins immediately
  - Perception snapshot: session generates a catch-up summary for the new player

Acceptance criteria covered:
  AC1: New player can join an active session (game state exists)
  AC2: New player character model is created with proper defaults
  AC3: Session state is updated without serialization issues
  AC4: Perception rewriter generates historical narration snapshot for new player
  AC5: Next turn cycles normally with all players synchronized
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.multiplayer_session import (
    MultiplayerSession,
    TurnResult,
    TurnStatus,
)
from sidequest.game.turn_manager import InvalidTurnAction, TurnManager, TurnPhase


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PLAYER_IDS = ["player_1", "player_2"]

CHARACTERS = {
    "player_1": Character(name="Aldric", char_class="Fighter", player_name="Alice"),
    "player_2": Character(name="Brynn", char_class="Rogue", player_name="Bob"),
}

NEW_CHARACTER = Character(name="Cass", char_class="Cleric", player_name="Charlie")

MOCK_NARRATION = "The party ventures deeper into the cavern."


def _mock_orchestrator(narration=MOCK_NARRATION):
    mock = AsyncMock()
    mock.handle_player_input = AsyncMock(return_value=narration)
    return mock


def _mock_perception():
    """Create a mock PerceptionRewriter that returns narration verbatim."""
    from sidequest.discord.perception import PartyResponse

    mock = AsyncMock()

    async def _rewrite(narration, players):
        return PartyResponse(
            narration={pid: narration for pid in players},
            true_narration=narration,
        )

    mock.rewrite_for_players = AsyncMock(side_effect=_rewrite)
    return mock


def make_session(
    players=None,
    orchestrator=None,
    perception=None,
) -> MultiplayerSession:
    """Create a MultiplayerSession with defaults."""
    return MultiplayerSession(
        orchestrator=orchestrator or _mock_orchestrator(),
        players=players or dict(CHARACTERS),
        perception=perception or _mock_perception(),
    )


# ---------------------------------------------------------------------------
# AC1: TurnManager.add_player — extend the barrier
# ---------------------------------------------------------------------------


class TestTurnManagerAddPlayer:
    """TurnManager.add_player extends the player list and barrier."""

    def test_add_player_extends_player_ids(self):
        """New player ID appears in player_ids."""
        tm = TurnManager(player_ids=["p1", "p2"])
        tm.add_player("p3")
        assert "p3" in tm.player_ids

    def test_add_player_increases_barrier_size(self):
        """Barrier now requires N+1 submissions."""
        tm = TurnManager(player_ids=["p1"])
        tm.add_player("p2")
        result = tm.submit("p1", "attack")
        assert result is False  # Barrier not reached — need p2 too
        result = tm.submit("p2", "defend")
        assert result is True

    def test_add_duplicate_player_raises(self):
        """Adding a player ID that already exists raises."""
        tm = TurnManager(player_ids=["p1", "p2"])
        with pytest.raises((ValueError, InvalidTurnAction)):
            tm.add_player("p1")

    def test_add_player_during_pending_no_submissions(self):
        """Adding a player when no submissions exist works immediately."""
        tm = TurnManager(player_ids=["p1"])
        tm.add_player("p2")
        assert tm.phase == TurnPhase.PENDING
        assert len(tm.player_ids) == 2

    def test_add_player_during_partial_submissions(self):
        """Adding a player mid-turn (some submitted) extends the barrier."""
        tm = TurnManager(player_ids=["p1", "p2"])
        tm.submit("p1", "attack")
        tm.add_player("p3")
        # p1 submitted, but now need p2 AND p3
        assert tm.phase == TurnPhase.PENDING
        result = tm.submit("p2", "defend")
        assert result is False  # Still need p3
        result = tm.submit("p3", "heal")
        assert result is True

    def test_add_player_after_barrier_raises(self):
        """Cannot add a player when phase is ALL_SUBMITTED."""
        tm = TurnManager(player_ids=["p1"])
        tm.submit("p1", "attack")
        assert tm.phase == TurnPhase.ALL_SUBMITTED
        with pytest.raises((ValueError, InvalidTurnAction)):
            tm.add_player("p2")

    def test_add_player_preserves_existing_actions(self):
        """Existing submitted actions are not lost when a player is added."""
        tm = TurnManager(player_ids=["p1", "p2"])
        tm.submit("p1", "attack")
        tm.add_player("p3")
        assert tm.actions["p1"] == "attack"

    def test_add_player_after_reset(self):
        """Adding a player after a reset works normally."""
        tm = TurnManager(player_ids=["p1"])
        tm.submit("p1", "attack")
        tm.reset()
        tm.add_player("p2")
        assert len(tm.player_ids) == 2
        assert tm.phase == TurnPhase.PENDING


# ---------------------------------------------------------------------------
# AC1+AC3: MultiplayerSession.add_player — session-level join
# ---------------------------------------------------------------------------


class TestSessionAddPlayer:
    """MultiplayerSession.add_player adds a player to the active session."""

    def test_add_player_updates_players_dict(self):
        """New player appears in session.players."""
        session = make_session()
        session.add_player("player_3", NEW_CHARACTER)
        assert "player_3" in session.players
        assert session.players["player_3"] is NEW_CHARACTER

    def test_add_player_updates_turn_manager(self):
        """New player ID is added to the TurnManager."""
        session = make_session()
        session.add_player("player_3", NEW_CHARACTER)
        assert "player_3" in session.turn_manager.player_ids

    def test_add_player_character_stored(self):
        """The character object is accessible by player_id."""
        session = make_session()
        session.add_player("player_3", NEW_CHARACTER)
        assert session.players["player_3"].name == "Cass"
        assert session.players["player_3"].char_class == "Cleric"

    def test_add_duplicate_player_raises(self):
        """Adding a player_id that already exists raises."""
        session = make_session()
        with pytest.raises((ValueError, InvalidTurnAction)):
            session.add_player("player_1", NEW_CHARACTER)

    def test_add_player_included_in_pending(self):
        """New player appears in pending_players if they haven't submitted."""
        session = make_session()
        session.add_player("player_3", NEW_CHARACTER)
        assert "player_3" in session.pending_players

    @pytest.mark.asyncio
    async def test_add_player_returns_player_count(self):
        """add_player returns the new total player count."""
        session = make_session()
        count = session.add_player("player_3", NEW_CHARACTER)
        assert count == 3


# ---------------------------------------------------------------------------
# AC3: Serialization safety — Pydantic round-trip after add
# ---------------------------------------------------------------------------


class TestSerializationAfterAdd:
    """Session state serializes correctly after adding a player."""

    def test_turn_manager_serializes_after_add(self):
        """TurnManager model_dump works after add_player."""
        tm = TurnManager(player_ids=["p1", "p2"])
        tm.add_player("p3")
        data = tm.model_dump()
        assert "p3" in data["player_ids"]
        assert len(data["player_ids"]) == 3

    def test_turn_manager_roundtrip_after_add(self):
        """TurnManager can be serialized and deserialized after add_player."""
        tm = TurnManager(player_ids=["p1", "p2"])
        tm.add_player("p3")
        tm.submit("p1", "attack")
        data = tm.model_dump()
        restored = TurnManager(**data)
        assert restored.player_ids == ["p1", "p2", "p3"]
        assert restored.actions == {"p1": "attack"}

    def test_character_in_session_serializes(self):
        """New character added to session can be serialized."""
        session = make_session()
        session.add_player("player_3", NEW_CHARACTER)
        char = session.players["player_3"]
        data = char.model_dump()
        restored = Character(**data)
        assert restored.name == "Cass"


# ---------------------------------------------------------------------------
# AC5: Next turn includes the new player
# ---------------------------------------------------------------------------


class TestNextTurnWithNewPlayer:
    """After adding a player, the next turn cycle includes them."""

    @pytest.mark.asyncio
    async def test_full_turn_requires_new_player(self):
        """Turn doesn't resolve until the new player also submits."""
        session = make_session()
        session.add_player("player_3", NEW_CHARACTER)

        r1 = await session.submit_action("player_1", "attack")
        assert r1.status == TurnStatus.WAITING
        r2 = await session.submit_action("player_2", "sneak")
        assert r2.status == TurnStatus.WAITING
        r3 = await session.submit_action("player_3", "heal")
        assert r3.status == TurnStatus.RESOLVED

    @pytest.mark.asyncio
    async def test_new_player_action_in_composed_prompt(self):
        """The new player's action (by character name) appears in the prompt."""
        orch = _mock_orchestrator()
        session = make_session(orchestrator=orch)
        session.add_player("player_3", NEW_CHARACTER)

        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "sneak")
        await session.submit_action("player_3", "pray")

        prompt = orch.handle_player_input.call_args[0][0]
        assert "Cass" in prompt
        assert "pray" in prompt

    @pytest.mark.asyncio
    async def test_new_player_receives_narration(self):
        """After resolution, narration dict includes the new player."""
        session = make_session()
        session.add_player("player_3", NEW_CHARACTER)

        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "sneak")
        result = await session.submit_action("player_3", "heal")

        assert "player_3" in result.narration

    @pytest.mark.asyncio
    async def test_second_turn_after_add_works(self):
        """Two full turn cycles work after adding a player."""
        orch = _mock_orchestrator()
        session = make_session(orchestrator=orch)
        session.add_player("player_3", NEW_CHARACTER)

        # Turn 1
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "sneak")
        await session.submit_action("player_3", "heal")

        # Turn 2
        await session.submit_action("player_1", "loot")
        await session.submit_action("player_2", "search")
        result = await session.submit_action("player_3", "pray")

        assert result.status == TurnStatus.RESOLVED
        assert orch.handle_player_input.call_count == 2

    @pytest.mark.asyncio
    async def test_add_player_mid_turn_extends_barrier(self):
        """Player added mid-turn (after some submissions) extends the barrier."""
        session = make_session()
        # player_1 submits, then player_3 joins
        r1 = await session.submit_action("player_1", "attack")
        assert r1.status == TurnStatus.WAITING

        session.add_player("player_3", NEW_CHARACTER)

        # player_2 submits — still not enough
        r2 = await session.submit_action("player_2", "sneak")
        assert r2.status == TurnStatus.WAITING

        # player_3 submits — now barrier is hit
        r3 = await session.submit_action("player_3", "heal")
        assert r3.status == TurnStatus.RESOLVED


# ---------------------------------------------------------------------------
# AC4: Perception snapshot for new player
# ---------------------------------------------------------------------------


class TestPerceptionSnapshot:
    """New player gets a catch-up narration snapshot."""

    @pytest.mark.asyncio
    async def test_generate_snapshot_returns_string(self):
        """generate_snapshot returns a non-empty summary string."""
        session = make_session()
        # Simulate some game history by completing a turn first
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "sneak")

        session.add_player("player_3", NEW_CHARACTER)
        snapshot = await session.generate_snapshot("player_3")
        assert isinstance(snapshot, str)
        assert len(snapshot) > 0

    @pytest.mark.asyncio
    async def test_snapshot_mentions_character_name(self):
        """Snapshot is personalized — mentions the new character's name."""
        session = make_session()
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "sneak")

        session.add_player("player_3", NEW_CHARACTER)
        snapshot = await session.generate_snapshot("player_3")
        assert "Cass" in snapshot

    @pytest.mark.asyncio
    async def test_snapshot_mentions_existing_party(self):
        """Snapshot mentions existing party members for context."""
        session = make_session()
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "sneak")

        session.add_player("player_3", NEW_CHARACTER)
        snapshot = await session.generate_snapshot("player_3")
        # Should reference at least one existing party member
        assert any(name in snapshot for name in ["Aldric", "Brynn"])

    @pytest.mark.asyncio
    async def test_snapshot_includes_turn_context(self):
        """Snapshot includes how many turns have passed."""
        session = make_session()
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "sneak")

        session.add_player("player_3", NEW_CHARACTER)
        snapshot = await session.generate_snapshot("player_3")
        # Turn number should appear somewhere in the snapshot
        # After 1 resolved turn, turn_number is 2
        assert any(char.isdigit() for char in snapshot)

    @pytest.mark.asyncio
    async def test_snapshot_for_unknown_player_raises(self):
        """Generating a snapshot for a non-existent player raises."""
        session = make_session()
        with pytest.raises((ValueError, KeyError)):
            await session.generate_snapshot("nonexistent")

    @pytest.mark.asyncio
    async def test_snapshot_for_first_turn_is_minimal(self):
        """If no turns have resolved yet, snapshot is still valid but brief."""
        session = make_session()
        session.add_player("player_3", NEW_CHARACTER)
        snapshot = await session.generate_snapshot("player_3")
        assert isinstance(snapshot, str)
        assert len(snapshot) > 0


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestDropInEdgeCases:
    """Edge cases for mid-session join."""

    def test_add_multiple_players_sequentially(self):
        """Multiple players can join one after another."""
        session = make_session()
        char_d = Character(name="Dara", char_class="Wizard", player_name="Dave")
        session.add_player("player_3", NEW_CHARACTER)
        session.add_player("player_4", char_d)
        assert len(session.players) == 4
        assert len(session.turn_manager.player_ids) == 4

    @pytest.mark.asyncio
    async def test_turn_with_multiple_new_players(self):
        """Turn requires all new players to submit too."""
        session = make_session()
        char_d = Character(name="Dara", char_class="Wizard", player_name="Dave")
        session.add_player("player_3", NEW_CHARACTER)
        session.add_player("player_4", char_d)

        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "sneak")
        r = await session.submit_action("player_3", "heal")
        assert r.status == TurnStatus.WAITING
        r = await session.submit_action("player_4", "cast spell")
        assert r.status == TurnStatus.RESOLVED

    def test_add_player_with_empty_id_raises(self):
        """Empty string player_id is rejected."""
        session = make_session()
        with pytest.raises((ValueError, InvalidTurnAction)):
            session.add_player("", NEW_CHARACTER)

    @pytest.mark.asyncio
    async def test_add_player_does_not_disrupt_current_submissions(self):
        """Existing submitted actions are preserved when a new player joins."""
        session = make_session()
        await session.submit_action("player_1", "attack")
        session.add_player("player_3", NEW_CHARACTER)
        # player_1's action should still be recorded
        assert "player_1" in session.turn_manager.actions
        assert session.turn_manager.actions["player_1"] == "attack"
