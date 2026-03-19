"""Tests for drop-out mid-session — player leaves, game continues.

Story 14-4: Drop-out mid-session — player leaves, game continues
RED phase — these tests define the remove_player flow on MultiplayerSession
and TurnManager that allows a player to leave an active game.

Architecture:
  - TurnManager.remove_player(player_id) shrinks the barrier
  - If leaving player had submitted, their action is removed
  - If removal causes barrier to be met (all remaining players submitted), phase transitions
  - MultiplayerSession.remove_player(player_id) removes from players dict + turn manager
  - Cannot remove the last player (game needs at least one)
  - Game continues normally for remaining players after removal

Acceptance criteria covered:
  AC1: Player's character is removed from active participants
  AC2: Game loop continues without session restart
  AC3: Other players continue playing, Narrator continues without departed player
  AC4: Session state correctly reflects reduced player count
"""

from __future__ import annotations

from unittest.mock import AsyncMock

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

CHARACTERS = {
    "player_1": Character(name="Aldric", char_class="Fighter", player_name="Alice"),
    "player_2": Character(name="Brynn", char_class="Rogue", player_name="Bob"),
    "player_3": Character(name="Cass", char_class="Cleric", player_name="Charlie"),
}

MOCK_NARRATION = "The remaining party presses on."


def _mock_orchestrator(narration=MOCK_NARRATION):
    mock = AsyncMock()
    mock.handle_player_input = AsyncMock(return_value=narration)
    return mock


def _mock_perception():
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
    return MultiplayerSession(
        orchestrator=orchestrator or _mock_orchestrator(),
        players=players or dict(CHARACTERS),
        perception=perception or _mock_perception(),
    )


# ---------------------------------------------------------------------------
# AC1: TurnManager.remove_player — shrink the barrier
# ---------------------------------------------------------------------------


class TestTurnManagerRemovePlayer:
    """TurnManager.remove_player shrinks the player list and barrier."""

    def test_remove_player_shrinks_player_ids(self):
        """Removed player ID is no longer in player_ids."""
        tm = TurnManager(player_ids=["p1", "p2", "p3"])
        tm.remove_player("p2")
        assert "p2" not in tm.player_ids
        assert len(tm.player_ids) == 2

    def test_remove_unknown_player_raises(self):
        """Removing a player not in the list raises."""
        tm = TurnManager(player_ids=["p1", "p2"])
        with pytest.raises((ValueError, InvalidTurnAction)):
            tm.remove_player("p99")

    def test_remove_last_player_raises(self):
        """Cannot remove the last remaining player."""
        tm = TurnManager(player_ids=["p1"])
        with pytest.raises((ValueError, InvalidTurnAction)):
            tm.remove_player("p1")

    def test_remove_player_who_submitted_clears_action(self):
        """If the leaving player had submitted, their action is removed."""
        tm = TurnManager(player_ids=["p1", "p2", "p3"])
        tm.submit("p1", "attack")
        tm.remove_player("p1")
        assert "p1" not in tm.actions

    def test_remove_pending_player_preserves_others_actions(self):
        """Removing a player who hasn't submitted preserves existing actions."""
        tm = TurnManager(player_ids=["p1", "p2", "p3"])
        tm.submit("p1", "attack")
        tm.remove_player("p3")  # p3 hadn't submitted
        assert tm.actions["p1"] == "attack"

    def test_removal_triggers_barrier_when_all_remaining_submitted(self):
        """If all remaining players have submitted, removal triggers barrier."""
        tm = TurnManager(player_ids=["p1", "p2", "p3"])
        tm.submit("p1", "attack")
        tm.submit("p2", "defend")
        # p3 hasn't submitted — remove them
        result = tm.remove_player("p3")
        assert tm.phase == TurnPhase.ALL_SUBMITTED
        assert tm.all_submitted is True

    def test_removal_returns_barrier_reached(self):
        """remove_player returns True if removal caused barrier to be met."""
        tm = TurnManager(player_ids=["p1", "p2", "p3"])
        tm.submit("p1", "attack")
        tm.submit("p2", "defend")
        result = tm.remove_player("p3")
        assert result is True

    def test_removal_returns_false_when_barrier_not_met(self):
        """remove_player returns False if barrier is still not met."""
        tm = TurnManager(player_ids=["p1", "p2", "p3"])
        tm.submit("p1", "attack")
        result = tm.remove_player("p3")
        assert result is False
        assert tm.phase == TurnPhase.PENDING

    def test_remove_player_no_submissions(self):
        """Removing a player when no one has submitted works cleanly."""
        tm = TurnManager(player_ids=["p1", "p2", "p3"])
        result = tm.remove_player("p2")
        assert result is False
        assert len(tm.player_ids) == 2
        assert tm.phase == TurnPhase.PENDING

    def test_remove_from_all_submitted_phase_raises(self):
        """Cannot remove when phase is ALL_SUBMITTED (turn must resolve first)."""
        tm = TurnManager(player_ids=["p1", "p2"])
        tm.submit("p1", "attack")
        tm.submit("p2", "defend")
        assert tm.phase == TurnPhase.ALL_SUBMITTED
        with pytest.raises((ValueError, InvalidTurnAction)):
            tm.remove_player("p1")

    def test_remove_preserves_pending_phase(self):
        """After removal (barrier not met), phase stays PENDING."""
        tm = TurnManager(player_ids=["p1", "p2", "p3"])
        tm.submit("p1", "attack")
        tm.remove_player("p2")
        assert tm.phase == TurnPhase.PENDING


# ---------------------------------------------------------------------------
# AC1+AC4: MultiplayerSession.remove_player — session-level leave
# ---------------------------------------------------------------------------


class TestSessionRemovePlayer:
    """MultiplayerSession.remove_player removes a player from the session."""

    def test_remove_player_updates_players_dict(self):
        """Removed player is no longer in session.players."""
        session = make_session()
        session.remove_player("player_3")
        assert "player_3" not in session.players
        assert len(session.players) == 2

    def test_remove_player_updates_turn_manager(self):
        """Removed player is no longer in TurnManager."""
        session = make_session()
        session.remove_player("player_3")
        assert "player_3" not in session.turn_manager.player_ids

    def test_remove_unknown_player_raises(self):
        """Removing a player not in the session raises."""
        session = make_session()
        with pytest.raises((ValueError, KeyError, InvalidTurnAction)):
            session.remove_player("nonexistent")

    def test_remove_last_player_raises(self):
        """Cannot remove the last player — game needs at least one."""
        players = {"player_1": CHARACTERS["player_1"]}
        session = make_session(players=players)
        with pytest.raises((ValueError, InvalidTurnAction)):
            session.remove_player("player_1")

    def test_removed_player_not_in_pending(self):
        """Removed player no longer appears in pending_players."""
        session = make_session()
        session.remove_player("player_3")
        assert "player_3" not in session.pending_players

    def test_remove_returns_remaining_count(self):
        """remove_player returns the remaining player count."""
        session = make_session()
        count = session.remove_player("player_3")
        assert count == 2


# ---------------------------------------------------------------------------
# AC2+AC3: Game continues after removal
# ---------------------------------------------------------------------------


class TestGameContinuesAfterRemoval:
    """Game loop continues normally after a player leaves."""

    @pytest.mark.asyncio
    async def test_turn_resolves_with_fewer_players(self):
        """After removal, turn resolves with only remaining players."""
        session = make_session()
        session.remove_player("player_3")

        r1 = await session.submit_action("player_1", "attack")
        assert r1.status == TurnStatus.WAITING
        r2 = await session.submit_action("player_2", "sneak")
        assert r2.status == TurnStatus.RESOLVED

    @pytest.mark.asyncio
    async def test_removed_player_cannot_submit(self):
        """A removed player's action submission is rejected."""
        session = make_session()
        session.remove_player("player_3")

        with pytest.raises(InvalidTurnAction):
            await session.submit_action("player_3", "heal")

    @pytest.mark.asyncio
    async def test_narration_excludes_removed_player(self):
        """Resolved narration dict does not include the removed player."""
        session = make_session()
        session.remove_player("player_3")

        await session.submit_action("player_1", "attack")
        result = await session.submit_action("player_2", "sneak")

        assert "player_3" not in result.narration
        assert "player_1" in result.narration
        assert "player_2" in result.narration

    @pytest.mark.asyncio
    async def test_composed_prompt_excludes_removed_character(self):
        """The [PARTY ACTIONS] prompt uses only remaining characters."""
        orch = _mock_orchestrator()
        session = make_session(orchestrator=orch)
        session.remove_player("player_3")

        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "sneak")

        prompt = orch.handle_player_input.call_args[0][0]
        assert "Aldric" in prompt
        assert "Brynn" in prompt
        assert "Cass" not in prompt

    @pytest.mark.asyncio
    async def test_multiple_turn_cycles_after_removal(self):
        """Multiple turns work correctly after a player leaves."""
        orch = _mock_orchestrator()
        session = make_session(orchestrator=orch)
        session.remove_player("player_3")

        # Turn 1
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "sneak")

        # Turn 2
        await session.submit_action("player_1", "loot")
        result = await session.submit_action("player_2", "search")

        assert result.status == TurnStatus.RESOLVED
        assert orch.handle_player_input.call_count == 2

    @pytest.mark.asyncio
    async def test_removal_mid_turn_triggers_resolution(self):
        """If removing a pending player completes the barrier, turn resolves."""
        orch = _mock_orchestrator()
        session = make_session(orchestrator=orch)

        # player_1 and player_2 submit, player_3 hasn't
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "sneak")

        # player_3 leaves — barrier is now met
        result = session.remove_player("player_3")
        # remove_player should return the count, but the session
        # needs to handle the auto-resolution
        assert session.turn_manager.all_submitted is True

    @pytest.mark.asyncio
    async def test_removal_of_submitted_player_mid_turn(self):
        """Removing a player who already submitted removes their action."""
        session = make_session()
        await session.submit_action("player_1", "attack")
        session.remove_player("player_1")

        # Only player_2 and player_3 remain
        assert "player_1" not in session.turn_manager.actions
        r2 = await session.submit_action("player_2", "sneak")
        assert r2.status == TurnStatus.WAITING
        r3 = await session.submit_action("player_3", "heal")
        assert r3.status == TurnStatus.RESOLVED


# ---------------------------------------------------------------------------
# Serialization after removal
# ---------------------------------------------------------------------------


class TestSerializationAfterRemoval:
    """Session state serializes correctly after removing a player."""

    def test_turn_manager_serializes_after_removal(self):
        """TurnManager model_dump works after remove_player."""
        tm = TurnManager(player_ids=["p1", "p2", "p3"])
        tm.remove_player("p2")
        data = tm.model_dump()
        assert "p2" not in data["player_ids"]
        assert len(data["player_ids"]) == 2

    def test_turn_manager_roundtrip_after_removal(self):
        """TurnManager can be serialized and deserialized after removal."""
        tm = TurnManager(player_ids=["p1", "p2", "p3"])
        tm.submit("p1", "attack")
        tm.remove_player("p3")
        data = tm.model_dump()
        restored = TurnManager(**data)
        assert restored.player_ids == ["p1", "p2"]
        assert restored.actions == {"p1": "attack"}


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestDropOutEdgeCases:
    """Edge cases for mid-session leave."""

    def test_remove_multiple_players(self):
        """Multiple players can leave sequentially."""
        session = make_session()
        session.remove_player("player_3")
        session.remove_player("player_2")
        assert len(session.players) == 1
        assert "player_1" in session.players

    def test_remove_then_add_same_id(self):
        """A player can leave and a new player can take the same ID slot."""
        session = make_session()
        session.remove_player("player_3")
        new_char = Character(name="Dara", char_class="Wizard", player_name="Dave")
        session.add_player("player_3", new_char)
        assert session.players["player_3"].name == "Dara"

    @pytest.mark.asyncio
    async def test_down_to_two_then_one_leaves(self):
        """Going from 3 to 2 players still works — can't go below 1."""
        session = make_session()
        session.remove_player("player_3")
        assert len(session.players) == 2
        session.remove_player("player_2")
        assert len(session.players) == 1
        with pytest.raises((ValueError, InvalidTurnAction)):
            session.remove_player("player_1")

    @pytest.mark.asyncio
    async def test_single_remaining_player_turn_resolves_immediately(self):
        """With only one player left, their action resolves immediately."""
        session = make_session()
        session.remove_player("player_2")
        session.remove_player("player_3")

        result = await session.submit_action("player_1", "explore alone")
        assert result.status == TurnStatus.RESOLVED
