"""Tests for MultiplayerSession — coordinate TurnManager + Orchestrator + response delivery.

Story 10-3: MultiplayerSession — coordinate TurnManager + Orchestrator + response delivery
RED phase — these tests define the MultiplayerSession that coordinates the full
multiplayer turn cycle: collect actions → compose prompt → send to orchestrator →
deliver narration → reset for next turn.

Architecture (from epic-10 context + ADR):
  - MultiplayerSession wraps Orchestrator without modifying it
  - Uses TurnManager for barrier-sync action collection
  - Uses MessageComposer to format [PARTY ACTIONS] block
  - Maps player_ids to Character names for composition
  - Calls orchestrator.handle_player_input(composed_prompt) -> str
  - Returns narration to all players
  - Resets TurnManager after each resolution

Acceptance criteria covered:
  AC1: MultiplayerSession coordinates turn cycles with TurnManager
  AC2: Formats party actions into prompt blocks via MessageComposer
  AC3: Sends composed prompt to Orchestrator
  AC4: Receives narration response from Orchestrator
  AC5: Delivers narration to all player DMs
  AC6: Handles turn state persistence across cycles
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

PLAYER_IDS = ["player_1", "player_2", "player_3"]

CHARACTERS = {
    "player_1": Character(name="Aldric", char_class="Fighter", player_name="Alice"),
    "player_2": Character(name="Brynn", char_class="Rogue", player_name="Bob"),
    "player_3": Character(name="Cass", char_class="Cleric", player_name="Charlie"),
}

MOCK_NARRATION = (
    "Aldric charges forward with a mighty swing, his sword cleaving through "
    "the goblin's defenses. Behind the chaos, Brynn darts to the chest and "
    "works the lock with nimble fingers. Cass raises her hands in prayer, "
    "and a golden shield of light envelops Aldric."
)


def make_mock_orchestrator(narration: str = MOCK_NARRATION) -> AsyncMock:
    """Create a mock Orchestrator with canned handle_player_input response."""
    mock = AsyncMock()
    mock.handle_player_input = AsyncMock(return_value=narration)
    return mock


def make_session(
    orchestrator: AsyncMock | None = None,
    players: dict[str, Character] | None = None,
) -> MultiplayerSession:
    """Create a MultiplayerSession with mock orchestrator and default players."""
    return MultiplayerSession(
        orchestrator=orchestrator or make_mock_orchestrator(),
        players=players or CHARACTERS,
    )


# ---------------------------------------------------------------------------
# TurnStatus enum
# ---------------------------------------------------------------------------


class TestTurnStatus:
    """TurnStatus is a str Enum with WAITING and RESOLVED."""

    def test_waiting_value(self):
        assert TurnStatus.WAITING == "waiting"

    def test_resolved_value(self):
        assert TurnStatus.RESOLVED == "resolved"

    def test_is_str_subclass(self):
        assert isinstance(TurnStatus.WAITING, str)


# ---------------------------------------------------------------------------
# TurnResult data model
# ---------------------------------------------------------------------------


class TestTurnResult:
    """TurnResult carries status and optional narration."""

    def test_waiting_result_has_no_narration(self):
        result = TurnResult(status=TurnStatus.WAITING)
        assert result.status == TurnStatus.WAITING
        assert result.narration is None

    def test_resolved_result_has_narration(self):
        narration = {"player_1": "The battle rages on."}
        result = TurnResult(status=TurnStatus.RESOLVED, narration=narration)
        assert result.status == TurnStatus.RESOLVED
        assert result.narration == narration

    def test_resolved_result_narration_is_dict(self):
        narration = {"player_1": "text", "player_2": "text"}
        result = TurnResult(status=TurnStatus.RESOLVED, narration=narration)
        assert isinstance(result.narration, dict)


# ---------------------------------------------------------------------------
# AC1: MultiplayerSession coordinates turn cycles with TurnManager
# ---------------------------------------------------------------------------


class TestConstructor:
    """MultiplayerSession initializes with Orchestrator, players, and internal components."""

    def test_stores_orchestrator(self):
        orch = make_mock_orchestrator()
        session = MultiplayerSession(orchestrator=orch, players=CHARACTERS)
        assert session.orchestrator is orch

    def test_stores_players(self):
        session = make_session()
        assert session.players == CHARACTERS

    def test_creates_turn_manager(self):
        session = make_session()
        assert isinstance(session.turn_manager, TurnManager)

    def test_turn_manager_has_correct_player_ids(self):
        session = make_session()
        assert sorted(session.turn_manager.player_ids) == sorted(PLAYER_IDS)

    def test_creates_message_composer(self):
        from sidequest.game.message_composer import MessageComposer

        session = make_session()
        assert isinstance(session.composer, MessageComposer)

    def test_initial_turn_number_is_one(self):
        session = make_session()
        assert session.turn_number == 1


class TestSubmitActionCoordinatesTurnManager:
    """submit_action delegates to TurnManager and returns WAITING until barrier."""

    @pytest.mark.asyncio
    async def test_first_submission_returns_waiting(self):
        session = make_session()
        result = await session.submit_action("player_1", "attack goblin")
        assert result.status == TurnStatus.WAITING

    @pytest.mark.asyncio
    async def test_partial_submissions_return_waiting(self):
        session = make_session()
        r1 = await session.submit_action("player_1", "attack goblin")
        r2 = await session.submit_action("player_2", "pick lock")
        assert r1.status == TurnStatus.WAITING
        assert r2.status == TurnStatus.WAITING

    @pytest.mark.asyncio
    async def test_waiting_result_has_no_narration(self):
        session = make_session()
        result = await session.submit_action("player_1", "attack goblin")
        assert result.narration is None

    @pytest.mark.asyncio
    async def test_action_recorded_in_turn_manager(self):
        session = make_session()
        await session.submit_action("player_1", "attack goblin")
        assert "player_1" in session.turn_manager.actions

    @pytest.mark.asyncio
    async def test_turn_manager_phase_pending_before_barrier(self):
        session = make_session()
        await session.submit_action("player_1", "attack goblin")
        assert session.turn_manager.phase == TurnPhase.PENDING

    @pytest.mark.asyncio
    async def test_final_submission_returns_resolved(self):
        session = make_session()
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        result = await session.submit_action("player_3", "heal Aldric")
        assert result.status == TurnStatus.RESOLVED


# ---------------------------------------------------------------------------
# AC2: Formats party actions into prompt blocks via MessageComposer
# ---------------------------------------------------------------------------


class TestFormatsActionsViaMessageComposer:
    """When barrier is reached, actions are composed into [PARTY ACTIONS] block."""

    @pytest.mark.asyncio
    async def test_composed_prompt_contains_party_actions_header(self):
        orch = make_mock_orchestrator()
        session = make_session(orchestrator=orch)
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        await session.submit_action("player_3", "heal Aldric")
        # The composed prompt sent to orchestrator should have the header
        call_args = orch.handle_player_input.call_args
        prompt = call_args[0][0]
        assert "[PARTY ACTIONS]" in prompt

    @pytest.mark.asyncio
    async def test_composed_prompt_uses_character_names_not_player_ids(self):
        """MultiplayerSession maps player_ids to Character.name for composition."""
        orch = make_mock_orchestrator()
        session = make_session(orchestrator=orch)
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        await session.submit_action("player_3", "heal Aldric")
        prompt = orch.handle_player_input.call_args[0][0]
        # Should contain character names, not player IDs
        assert "Aldric" in prompt
        assert "Brynn" in prompt
        assert "Cass" in prompt
        assert "player_1" not in prompt
        assert "player_2" not in prompt
        assert "player_3" not in prompt

    @pytest.mark.asyncio
    async def test_composed_prompt_contains_all_actions(self):
        orch = make_mock_orchestrator()
        session = make_session(orchestrator=orch)
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        await session.submit_action("player_3", "heal Aldric")
        prompt = orch.handle_player_input.call_args[0][0]
        assert "attack goblin" in prompt
        assert "pick lock" in prompt
        assert "heal Aldric" in prompt

    @pytest.mark.asyncio
    async def test_composed_prompt_is_valid_message_composer_output(self):
        """The prompt passed to the orchestrator should be a valid MessageComposer output.

        Uses contains-based assertions rather than exact string equality to avoid
        brittle dependency on dict iteration order. The important contract is that
        the prompt is a well-formed [PARTY ACTIONS] block with all character actions,
        not that actions appear in a specific order.
        """
        from sidequest.game.message_composer import MessageComposer

        orch = make_mock_orchestrator()
        session = make_session(orchestrator=orch)
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        await session.submit_action("player_3", "heal Aldric")
        prompt = orch.handle_player_input.call_args[0][0]
        # Verify structure: starts with header, contains all action lines
        assert prompt.startswith("[PARTY ACTIONS]")
        assert "Aldric: attack goblin" in prompt
        assert "Brynn: pick lock" in prompt
        assert "Cass: heal Aldric" in prompt
        # Verify it could be produced by MessageComposer (line count matches)
        prompt_lines = prompt.strip().split("\n")
        assert len(prompt_lines) == 4  # header + 3 actions


# ---------------------------------------------------------------------------
# AC3: Sends composed prompt to Orchestrator
# ---------------------------------------------------------------------------


class TestSendsPromptToOrchestrator:
    """MultiplayerSession calls orchestrator.handle_player_input exactly once per turn."""

    @pytest.mark.asyncio
    async def test_orchestrator_called_on_barrier(self):
        orch = make_mock_orchestrator()
        session = make_session(orchestrator=orch)
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        await session.submit_action("player_3", "heal Aldric")
        orch.handle_player_input.assert_called_once()

    @pytest.mark.asyncio
    async def test_orchestrator_not_called_before_barrier(self):
        orch = make_mock_orchestrator()
        session = make_session(orchestrator=orch)
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        orch.handle_player_input.assert_not_called()

    @pytest.mark.asyncio
    async def test_orchestrator_receives_string_argument(self):
        orch = make_mock_orchestrator()
        session = make_session(orchestrator=orch)
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        await session.submit_action("player_3", "heal Aldric")
        prompt = orch.handle_player_input.call_args[0][0]
        assert isinstance(prompt, str)


# ---------------------------------------------------------------------------
# AC4: Receives narration response from Orchestrator
# ---------------------------------------------------------------------------


class TestReceivesNarrationResponse:
    """MultiplayerSession captures the Orchestrator's narration response."""

    @pytest.mark.asyncio
    async def test_resolved_result_contains_narration(self):
        session = make_session()
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        result = await session.submit_action("player_3", "heal Aldric")
        assert result.narration is not None

    @pytest.mark.asyncio
    async def test_narration_is_string_from_orchestrator(self):
        """The narration dict values should contain the orchestrator's response."""
        session = make_session()
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        result = await session.submit_action("player_3", "heal Aldric")
        # All players receive the same narration (PerceptionRewriter is E11)
        for player_id, text in result.narration.items():
            assert MOCK_NARRATION in text


# ---------------------------------------------------------------------------
# AC5: Delivers narration to all player DMs
# ---------------------------------------------------------------------------


class TestDeliversNarrationToAllPlayers:
    """TurnResult.narration contains an entry for every player."""

    @pytest.mark.asyncio
    async def test_narration_has_entry_for_each_player(self):
        session = make_session()
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        result = await session.submit_action("player_3", "heal Aldric")
        assert set(result.narration.keys()) == set(PLAYER_IDS)

    @pytest.mark.asyncio
    async def test_all_players_receive_same_narration_before_perception_rewriter(self):
        """Without PerceptionRewriter (E11), all players get the same narration."""
        session = make_session()
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        result = await session.submit_action("player_3", "heal Aldric")
        narrations = list(result.narration.values())
        assert all(n == narrations[0] for n in narrations)

    @pytest.mark.asyncio
    async def test_two_player_session_delivers_to_both(self):
        """Even with only 2 players, both get narration."""
        two_players = {
            "player_1": CHARACTERS["player_1"],
            "player_2": CHARACTERS["player_2"],
        }
        session = make_session(players=two_players)
        await session.submit_action("player_1", "attack goblin")
        result = await session.submit_action("player_2", "pick lock")
        assert result.status == TurnStatus.RESOLVED
        assert set(result.narration.keys()) == {"player_1", "player_2"}

    @pytest.mark.asyncio
    async def test_single_player_session_delivers_narration(self):
        """Single-player degenerates gracefully — submit triggers immediate resolve."""
        solo = {"player_1": CHARACTERS["player_1"]}
        session = make_session(players=solo)
        result = await session.submit_action("player_1", "look around")
        assert result.status == TurnStatus.RESOLVED
        assert "player_1" in result.narration


# ---------------------------------------------------------------------------
# AC6: Handles turn state persistence across cycles
# ---------------------------------------------------------------------------


class TestTurnStatePersistence:
    """MultiplayerSession resets TurnManager after resolution and tracks turn number."""

    @pytest.mark.asyncio
    async def test_turn_manager_resets_after_resolution(self):
        session = make_session()
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        await session.submit_action("player_3", "heal Aldric")
        # After resolution, TurnManager should be reset
        assert session.turn_manager.phase == TurnPhase.PENDING
        assert session.turn_manager.actions == {}

    @pytest.mark.asyncio
    async def test_turn_number_increments_after_resolution(self):
        session = make_session()
        assert session.turn_number == 1
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        await session.submit_action("player_3", "heal Aldric")
        assert session.turn_number == 2

    @pytest.mark.asyncio
    async def test_second_turn_cycle_works(self):
        """A complete second turn cycle should work after the first resolves."""
        orch = make_mock_orchestrator()
        session = make_session(orchestrator=orch)
        # First turn
        await session.submit_action("player_1", "attack goblin")
        await session.submit_action("player_2", "pick lock")
        await session.submit_action("player_3", "heal Aldric")
        # Second turn
        r1 = await session.submit_action("player_1", "loot the chest")
        assert r1.status == TurnStatus.WAITING
        r2 = await session.submit_action("player_2", "search for traps")
        assert r2.status == TurnStatus.WAITING
        r3 = await session.submit_action("player_3", "tend wounds")
        assert r3.status == TurnStatus.RESOLVED
        assert r3.narration is not None

    @pytest.mark.asyncio
    async def test_orchestrator_called_once_per_turn_across_cycles(self):
        """Each turn resolution calls the orchestrator exactly once."""
        orch = make_mock_orchestrator()
        session = make_session(orchestrator=orch)
        # Turn 1
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "dodge")
        await session.submit_action("player_3", "heal")
        # Turn 2
        await session.submit_action("player_1", "loot")
        await session.submit_action("player_2", "search")
        await session.submit_action("player_3", "rest")
        assert orch.handle_player_input.call_count == 2

    @pytest.mark.asyncio
    async def test_turn_number_tracks_across_multiple_cycles(self):
        session = make_session()
        for turn in range(3):
            await session.submit_action("player_1", f"action {turn}")
            await session.submit_action("player_2", f"action {turn}")
            await session.submit_action("player_3", f"action {turn}")
        assert session.turn_number == 4  # Started at 1, 3 completed turns


# ---------------------------------------------------------------------------
# Edge cases and error handling
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases: unknown players, empty actions, orchestrator errors."""

    @pytest.mark.asyncio
    async def test_unknown_player_raises_invalid_turn_action(self):
        session = make_session()
        with pytest.raises(InvalidTurnAction, match="Unknown player"):
            await session.submit_action("unknown_player", "do something")

    @pytest.mark.asyncio
    async def test_empty_action_raises_invalid_turn_action(self):
        session = make_session()
        with pytest.raises(InvalidTurnAction, match="cannot be empty"):
            await session.submit_action("player_1", "")

    @pytest.mark.asyncio
    async def test_duplicate_submission_raises_invalid_turn_action(self):
        """TurnManager rejects duplicate submissions within a turn."""
        session = make_session()
        await session.submit_action("player_1", "attack goblin")
        with pytest.raises(InvalidTurnAction, match="already submitted"):
            await session.submit_action("player_1", "actually, dodge instead")

    @pytest.mark.asyncio
    async def test_orchestrator_error_propagates(self):
        """If the orchestrator raises, submit_action should propagate the error."""
        orch = make_mock_orchestrator()
        orch.handle_player_input = AsyncMock(
            side_effect=RuntimeError("Agent timed out")
        )
        session = make_session(orchestrator=orch)
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "dodge")
        with pytest.raises(RuntimeError, match="Agent timed out"):
            await session.submit_action("player_3", "heal")

    @pytest.mark.asyncio
    async def test_session_recovers_after_orchestrator_error(self):
        """After orchestrator error, session must reset and accept new actions.

        This is the critical recovery test: if orchestrator.handle_player_input
        raises (timeout, rate limit, crash), the TurnManager must be reset so
        players can retry. Without try/finally, the TurnManager stays stuck in
        ALL_SUBMITTED and every subsequent submit_action raises
        InvalidTurnAction("Cannot submit after barrier; call reset() first").
        The game session would be permanently dead.
        """
        orch = make_mock_orchestrator()
        orch.handle_player_input = AsyncMock(
            side_effect=RuntimeError("Agent timed out")
        )
        session = make_session(orchestrator=orch)

        # Complete the barrier — all players submit
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "dodge")
        with pytest.raises(RuntimeError, match="Agent timed out"):
            await session.submit_action("player_3", "heal")

        # Critical assertion: session must be recoverable after error
        # TurnManager should be reset to PENDING, not stuck in ALL_SUBMITTED
        assert session.turn_manager.phase == TurnPhase.PENDING
        assert session.turn_manager.actions == {}
        # turn_number should NOT have incremented (the turn failed)
        assert session.turn_number == 1

        # Prove recovery: a new turn cycle should work
        orch.handle_player_input = AsyncMock(return_value="The heroes regroup.")
        r1 = await session.submit_action("player_1", "regroup")
        assert r1.status == TurnStatus.WAITING
        r2 = await session.submit_action("player_2", "take cover")
        assert r2.status == TurnStatus.WAITING
        r3 = await session.submit_action("player_3", "pray")
        assert r3.status == TurnStatus.RESOLVED
        assert r3.narration is not None

    @pytest.mark.asyncio
    async def test_pending_players_exposed(self):
        """MultiplayerSession exposes which players haven't submitted yet."""
        session = make_session()
        await session.submit_action("player_1", "attack")
        pending = session.pending_players
        assert "player_1" not in pending
        assert "player_2" in pending
        assert "player_3" in pending

    @pytest.mark.asyncio
    async def test_pending_players_empty_after_all_submit_and_reset(self):
        session = make_session()
        await session.submit_action("player_1", "attack")
        await session.submit_action("player_2", "dodge")
        await session.submit_action("player_3", "heal")
        # After reset, all players should be pending again
        pending = session.pending_players
        assert set(pending) == set(PLAYER_IDS)
