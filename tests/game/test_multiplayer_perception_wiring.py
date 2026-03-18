"""Tests for wiring PerceptionRewriter into MultiplayerSession — story 11-3.

RED phase — these tests define the integration between PerceptionRewriter and
MultiplayerSession._resolve_turn(). The rewriter is called after the Orchestrator
returns the true narration, producing per-player narration via PartyResponse.

Architecture (from epic-11 context, section 6c):
  - MultiplayerSession accepts a PerceptionRewriter
  - _resolve_turn() calls perception.rewrite_for_players(true_narration, players)
  - PartyResponse.narration dict is used for TurnResult.narration
  - Zero LLM calls when no statuses active (cost scales with drama)
  - When statuses are active, rewrites are included in the response

Acceptance criteria covered:
  AC1: _resolve_turn() calls perception.rewrite_for_players() after orchestrator returns
  AC2: Return type is PartyResponse with per-player narration (not shared)
  AC3: When no characters have statuses, negligible latency (zero LLM calls)
  AC4: When characters have statuses, rewrites complete and are included
  AC5: End-to-end: submit actions, resolve turn, different players get different narration
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from sidequest.discord.perception import PartyResponse, PerceptionRewriter
from sidequest.game.character import Character
from sidequest.game.multiplayer_session import (
    MultiplayerSession,
    TurnResult,
    TurnStatus,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

TRUE_NARRATION = (
    "The cavern opens into a vast underground lake. Bioluminescent fungi "
    "cling to the ceiling sixty feet above, casting a pale blue glow across "
    "the still water."
)

BLINDED_REWRITE = (
    "The air changes as the passage opens up — cooler, damper, with the "
    "faint echo of dripping water that tells you this space is vast."
)

CHARMED_REWRITE = (
    "The cavern opens into a beautiful grotto. The gentle glow above "
    "fills you with warmth and peace."
)

PLAYERS_NO_STATUSES = {
    "player_1": Character(name="Aldric", char_class="Fighter", player_name="Alice"),
    "player_2": Character(name="Brynn", char_class="Rogue", player_name="Bob"),
    "player_3": Character(name="Cass", char_class="Cleric", player_name="Charlie"),
}

PLAYERS_WITH_STATUSES = {
    "player_1": Character(
        name="Aldric", char_class="Fighter", player_name="Alice", statuses=["blinded"]
    ),
    "player_2": Character(name="Brynn", char_class="Rogue", player_name="Bob"),
    "player_3": Character(
        name="Cass",
        char_class="Cleric",
        player_name="Charlie",
        statuses=["charmed by Lady Ashworth"],
    ),
}


def make_mock_orchestrator(narration: str = TRUE_NARRATION) -> AsyncMock:
    """Create a mock Orchestrator with canned handle_player_input response."""
    mock = AsyncMock()
    mock.handle_player_input = AsyncMock(return_value=narration)
    return mock


def make_session(
    orchestrator: AsyncMock | None = None,
    players: dict[str, Character] | None = None,
    perception: PerceptionRewriter | None = None,
) -> MultiplayerSession:
    """Create a MultiplayerSession with mock orchestrator and optional perception rewriter."""
    return MultiplayerSession(
        orchestrator=orchestrator or make_mock_orchestrator(),
        players=players or PLAYERS_NO_STATUSES,
        perception=perception,
    )


async def submit_all_actions(
    session: MultiplayerSession,
    actions: dict[str, str] | None = None,
) -> TurnResult:
    """Submit actions for all players and return the resolved TurnResult."""
    if actions is None:
        actions = {pid: f"action for {pid}" for pid in session.players}
    result = None
    for pid, action in actions.items():
        result = await session.submit_action(pid, action)
    return result


# ---------------------------------------------------------------------------
# AC1: _resolve_turn() calls perception.rewrite_for_players() after orchestrator
# ---------------------------------------------------------------------------


class TestRewriterCalledAfterOrchestrator:
    """AC1: _resolve_turn() calls perception.rewrite_for_players() after orchestrator returns."""

    @pytest.mark.asyncio
    async def test_session_accepts_perception_rewriter(self):
        """MultiplayerSession constructor accepts a perception parameter."""
        rewriter = PerceptionRewriter()
        session = make_session(perception=rewriter)
        assert session.perception is rewriter

    @pytest.mark.asyncio
    async def test_session_has_default_perception_rewriter(self):
        """If no perception rewriter is provided, session creates one."""
        session = MultiplayerSession(
            orchestrator=make_mock_orchestrator(),
            players=PLAYERS_NO_STATUSES,
        )
        assert isinstance(session.perception, PerceptionRewriter)

    @pytest.mark.asyncio
    async def test_rewrite_for_players_called_on_turn_resolution(self):
        """_resolve_turn() calls perception.rewrite_for_players()."""
        mock_rewriter = AsyncMock(spec=PerceptionRewriter)
        mock_rewriter.rewrite_for_players = AsyncMock(
            return_value=PartyResponse(
                narration={pid: TRUE_NARRATION for pid in PLAYERS_NO_STATUSES},
                true_narration=TRUE_NARRATION,
            )
        )
        session = make_session(perception=mock_rewriter)
        await submit_all_actions(session)
        mock_rewriter.rewrite_for_players.assert_called_once()

    @pytest.mark.asyncio
    async def test_rewrite_receives_orchestrator_narration(self):
        """The rewriter receives the true narration from the orchestrator."""
        custom_narration = "The dragon breathes fire across the battlefield."
        orch = make_mock_orchestrator(narration=custom_narration)
        mock_rewriter = AsyncMock(spec=PerceptionRewriter)
        mock_rewriter.rewrite_for_players = AsyncMock(
            return_value=PartyResponse(
                narration={pid: custom_narration for pid in PLAYERS_NO_STATUSES},
                true_narration=custom_narration,
            )
        )
        session = make_session(orchestrator=orch, perception=mock_rewriter)
        await submit_all_actions(session)
        call_args = mock_rewriter.rewrite_for_players.call_args
        assert call_args[0][0] == custom_narration

    @pytest.mark.asyncio
    async def test_rewrite_receives_players_dict(self):
        """The rewriter receives the session's players dict."""
        mock_rewriter = AsyncMock(spec=PerceptionRewriter)
        mock_rewriter.rewrite_for_players = AsyncMock(
            return_value=PartyResponse(
                narration={pid: TRUE_NARRATION for pid in PLAYERS_NO_STATUSES},
                true_narration=TRUE_NARRATION,
            )
        )
        session = make_session(perception=mock_rewriter)
        await submit_all_actions(session)
        call_args = mock_rewriter.rewrite_for_players.call_args
        assert call_args[0][1] is session.players

    @pytest.mark.asyncio
    async def test_orchestrator_called_before_rewriter(self):
        """The orchestrator must be called before the rewriter (sequential dependency)."""
        call_order = []
        orch = make_mock_orchestrator()
        original_orch_call = orch.handle_player_input

        async def tracked_orch_call(*args, **kwargs):
            call_order.append("orchestrator")
            return await original_orch_call(*args, **kwargs)

        orch.handle_player_input = tracked_orch_call

        mock_rewriter = AsyncMock(spec=PerceptionRewriter)

        async def tracked_rewrite(*args, **kwargs):
            call_order.append("rewriter")
            return PartyResponse(
                narration={pid: TRUE_NARRATION for pid in PLAYERS_NO_STATUSES},
                true_narration=TRUE_NARRATION,
            )

        mock_rewriter.rewrite_for_players = tracked_rewrite
        session = make_session(orchestrator=orch, perception=mock_rewriter)
        await submit_all_actions(session)
        assert call_order == ["orchestrator", "rewriter"]


# ---------------------------------------------------------------------------
# AC2: Return type uses PartyResponse per-player narration
# ---------------------------------------------------------------------------


class TestPartyResponseNarration:
    """AC2: TurnResult.narration comes from PartyResponse with per-player narration."""

    @pytest.mark.asyncio
    async def test_turn_result_narration_matches_party_response(self):
        """TurnResult.narration should be the PartyResponse.narration dict."""
        expected_narration = {
            "player_1": "Aldric's version",
            "player_2": "Brynn's version",
            "player_3": "Cass's version",
        }
        mock_rewriter = AsyncMock(spec=PerceptionRewriter)
        mock_rewriter.rewrite_for_players = AsyncMock(
            return_value=PartyResponse(
                narration=expected_narration,
                true_narration=TRUE_NARRATION,
            )
        )
        session = make_session(perception=mock_rewriter)
        result = await submit_all_actions(session)
        assert result.narration == expected_narration

    @pytest.mark.asyncio
    async def test_each_player_gets_their_own_narration(self):
        """Different players can receive different narration strings."""
        per_player = {
            "player_1": BLINDED_REWRITE,
            "player_2": TRUE_NARRATION,
            "player_3": CHARMED_REWRITE,
        }
        mock_rewriter = AsyncMock(spec=PerceptionRewriter)
        mock_rewriter.rewrite_for_players = AsyncMock(
            return_value=PartyResponse(
                narration=per_player,
                true_narration=TRUE_NARRATION,
            )
        )
        session = make_session(perception=mock_rewriter)
        result = await submit_all_actions(session)
        assert result.narration["player_1"] == BLINDED_REWRITE
        assert result.narration["player_2"] == TRUE_NARRATION
        assert result.narration["player_3"] == CHARMED_REWRITE

    @pytest.mark.asyncio
    async def test_all_player_ids_present_in_narration(self):
        """Every player_id must have an entry in the narration dict."""
        mock_rewriter = AsyncMock(spec=PerceptionRewriter)
        mock_rewriter.rewrite_for_players = AsyncMock(
            return_value=PartyResponse(
                narration={pid: TRUE_NARRATION for pid in PLAYERS_NO_STATUSES},
                true_narration=TRUE_NARRATION,
            )
        )
        session = make_session(perception=mock_rewriter)
        result = await submit_all_actions(session)
        assert set(result.narration.keys()) == set(PLAYERS_NO_STATUSES.keys())


# ---------------------------------------------------------------------------
# AC3: Zero LLM calls when no statuses active
# ---------------------------------------------------------------------------


class TestZeroCostNoStatuses:
    """AC3: When no characters have statuses, negligible latency (zero LLM calls)."""

    @pytest.mark.asyncio
    async def test_no_statuses_no_rewrite_calls(self):
        """With no statuses active, PerceptionRewriter._rewrite should never be called."""
        rewriter = PerceptionRewriter()
        session = make_session(
            players=PLAYERS_NO_STATUSES,
            perception=rewriter,
        )
        with patch.object(rewriter, "_rewrite", new_callable=AsyncMock) as mock_rewrite:
            # Also mock rewrite_for_players to use the real logic but with our patched _rewrite
            await submit_all_actions(session)
            mock_rewrite.assert_not_called()

    @pytest.mark.asyncio
    async def test_no_statuses_all_get_true_narration(self):
        """Without statuses, all players receive the orchestrator's exact narration."""
        rewriter = PerceptionRewriter()
        session = make_session(
            players=PLAYERS_NO_STATUSES,
            perception=rewriter,
        )
        result = await submit_all_actions(session)
        for pid in PLAYERS_NO_STATUSES:
            assert result.narration[pid] == TRUE_NARRATION

    @pytest.mark.asyncio
    async def test_no_statuses_narration_is_same_object(self):
        """Zero-cost path: narration should be the same string object (identity, not just equality)."""
        rewriter = PerceptionRewriter()
        session = make_session(
            players=PLAYERS_NO_STATUSES,
            perception=rewriter,
        )
        result = await submit_all_actions(session)
        for pid in PLAYERS_NO_STATUSES:
            assert result.narration[pid] is TRUE_NARRATION


# ---------------------------------------------------------------------------
# AC4: When characters have statuses, rewrites are included
# ---------------------------------------------------------------------------


class TestStatusesProduceRewrites:
    """AC4: When characters have statuses, rewrites complete and are included."""

    @pytest.mark.asyncio
    async def test_affected_player_gets_rewritten_narration(self):
        """A player with statuses gets a different narration than the true one."""
        rewriter = PerceptionRewriter()

        async def fake_rewrite(narration, character):
            if "blinded" in character.statuses:
                return BLINDED_REWRITE
            if "charmed" in character.statuses[0]:
                return CHARMED_REWRITE
            return narration

        session = make_session(
            players=PLAYERS_WITH_STATUSES,
            perception=rewriter,
        )
        with patch.object(rewriter, "_rewrite", side_effect=fake_rewrite):
            result = await submit_all_actions(session)
            # player_1 (blinded) gets rewrite
            assert result.narration["player_1"] == BLINDED_REWRITE
            # player_2 (no statuses) gets true narration
            assert result.narration["player_2"] == TRUE_NARRATION
            # player_3 (charmed) gets rewrite
            assert result.narration["player_3"] == CHARMED_REWRITE

    @pytest.mark.asyncio
    async def test_rewrite_count_matches_affected_players(self):
        """Only players with statuses trigger _rewrite calls."""
        rewriter = PerceptionRewriter()
        session = make_session(
            players=PLAYERS_WITH_STATUSES,
            perception=rewriter,
        )
        with patch.object(
            rewriter, "_rewrite", new_callable=AsyncMock, return_value="rewritten"
        ) as mock_rewrite:
            await submit_all_actions(session)
            # player_1 and player_3 have statuses; player_2 does not
            assert mock_rewrite.call_count == 2

    @pytest.mark.asyncio
    async def test_rewrite_failure_falls_back_to_true_narration(self):
        """If a rewrite fails, the affected player still gets the true narration."""
        rewriter = PerceptionRewriter()
        session = make_session(
            players=PLAYERS_WITH_STATUSES,
            perception=rewriter,
        )
        with patch.object(
            rewriter,
            "_rewrite",
            new_callable=AsyncMock,
            side_effect=RuntimeError("LLM failed"),
        ):
            result = await submit_all_actions(session)
            # All players should get true narration on failure (graceful degradation)
            for pid in PLAYERS_WITH_STATUSES:
                assert result.narration[pid] == TRUE_NARRATION


# ---------------------------------------------------------------------------
# AC5: End-to-end — different players get different narration
# ---------------------------------------------------------------------------


class TestEndToEndPerceptionIntegration:
    """AC5: Submit actions, resolve turn, verify different players get different narration."""

    @pytest.mark.asyncio
    async def test_full_turn_cycle_with_perception_rewrites(self):
        """Complete turn cycle: submit actions → orchestrate → rewrite → per-player delivery."""
        orch = make_mock_orchestrator(narration=TRUE_NARRATION)
        rewriter = PerceptionRewriter()

        async def fake_rewrite(narration, character):
            if "blinded" in character.statuses:
                return BLINDED_REWRITE
            return narration

        players = {
            "sighted": Character(name="Aldric", char_class="Fighter"),
            "blinded": Character(name="Brynn", char_class="Rogue", statuses=["blinded"]),
        }

        session = MultiplayerSession(
            orchestrator=orch,
            players=players,
            perception=rewriter,
        )

        with patch.object(rewriter, "_rewrite", side_effect=fake_rewrite):
            r1 = await session.submit_action("sighted", "look around the cavern")
            assert r1.status == TurnStatus.WAITING
            r2 = await session.submit_action("blinded", "listen carefully")
            assert r2.status == TurnStatus.RESOLVED
            # Sighted player sees the true narration
            assert r2.narration["sighted"] == TRUE_NARRATION
            # Blinded player gets the rewritten version
            assert r2.narration["blinded"] == BLINDED_REWRITE
            assert r2.narration["sighted"] != r2.narration["blinded"]

    @pytest.mark.asyncio
    async def test_multiple_turns_with_changing_statuses(self):
        """Statuses can change between turns — rewrites reflect current state."""
        orch = make_mock_orchestrator()
        rewriter = PerceptionRewriter()

        # Start with one player blinded
        players = {
            "p1": Character(name="Aldric", char_class="Fighter", statuses=["blinded"]),
            "p2": Character(name="Brynn", char_class="Rogue"),
        }

        session = MultiplayerSession(
            orchestrator=orch,
            players=players,
            perception=rewriter,
        )

        rewrite_call_counts = []

        with patch.object(
            rewriter, "_rewrite", new_callable=AsyncMock, return_value="rewritten"
        ) as mock_rewrite:
            # Turn 1: p1 is blinded — rewrite happens
            await session.submit_action("p1", "listen")
            await session.submit_action("p2", "look")
            rewrite_call_counts.append(mock_rewrite.call_count)

            # Clear p1's statuses between turns
            players["p1"].statuses.clear()

            # Turn 2: no one has statuses — no rewrites
            mock_rewrite.reset_mock()
            await session.submit_action("p1", "look around")
            await session.submit_action("p2", "search")
            rewrite_call_counts.append(mock_rewrite.call_count)

        assert rewrite_call_counts[0] == 1  # Turn 1: one rewrite
        assert rewrite_call_counts[1] == 0  # Turn 2: zero rewrites

    @pytest.mark.asyncio
    async def test_turn_manager_resets_after_perception_rewrite(self):
        """Turn state resets correctly even with perception rewriting in the pipeline."""
        rewriter = PerceptionRewriter()
        session = make_session(
            players=PLAYERS_WITH_STATUSES,
            perception=rewriter,
        )
        with patch.object(
            rewriter, "_rewrite", new_callable=AsyncMock, return_value="rewritten"
        ):
            await submit_all_actions(session)
            # TurnManager should be reset for next turn
            assert session.turn_manager.actions == {}
            assert session.turn_number == 2

    @pytest.mark.asyncio
    async def test_orchestrator_error_still_propagates_with_rewriter(self):
        """Orchestrator errors should propagate even with rewriter wired in."""
        orch = make_mock_orchestrator()
        orch.handle_player_input = AsyncMock(side_effect=RuntimeError("timeout"))
        rewriter = PerceptionRewriter()
        session = make_session(
            orchestrator=orch,
            players=PLAYERS_NO_STATUSES,
            perception=rewriter,
        )
        with pytest.raises(RuntimeError, match="timeout"):
            await submit_all_actions(session)
        # Should still recover
        from sidequest.game.turn_manager import TurnPhase

        assert session.turn_manager.phase == TurnPhase.PENDING


# ---------------------------------------------------------------------------
# Rule coverage: Python review checklist
# ---------------------------------------------------------------------------


class TestRuleCoverage:
    """Tests enforcing Python review checklist rules for the integration code."""

    def test_perception_attribute_is_typed(self):
        """Rule #3: Public attributes at boundaries must be type-annotated.

        Verifies that the perception attribute exists and is a PerceptionRewriter.
        """
        rewriter = PerceptionRewriter()
        session = make_session(perception=rewriter)
        assert isinstance(session.perception, PerceptionRewriter)

    @pytest.mark.asyncio
    async def test_rewrite_for_players_is_awaited(self):
        """Rule #9: Missing await on coroutines — verify the rewriter call is awaited.

        If _resolve_turn() forgets to await rewrite_for_players(), the narration
        will be a coroutine object instead of a PartyResponse.
        """
        rewriter = PerceptionRewriter()
        session = make_session(
            players=PLAYERS_NO_STATUSES,
            perception=rewriter,
        )
        result = await submit_all_actions(session)
        # If await was missed, narration values would be coroutine objects
        for pid, narration in result.narration.items():
            assert isinstance(narration, str), (
                f"narration[{pid}] is {type(narration).__name__}, not str — "
                f"did you forget to await rewrite_for_players()?"
            )

    @pytest.mark.asyncio
    async def test_gather_uses_return_exceptions(self):
        """Rule #9: asyncio.gather() without return_exceptions=True — one failure cancels all.

        This is tested through the graceful degradation behavior: if one rewrite
        fails, others should still succeed (requires return_exceptions=True).
        """
        rewriter = PerceptionRewriter()
        players = {
            "p1": Character(name="A", statuses=["blinded"]),
            "p2": Character(name="B", statuses=["charmed"]),
        }
        session = make_session(players=players, perception=rewriter)
        call_count = 0

        async def selective_fail(narration, character):
            nonlocal call_count
            call_count += 1
            if character.name == "A":
                raise RuntimeError("LLM failure")
            return "rewritten for B"

        with patch.object(rewriter, "_rewrite", side_effect=selective_fail):
            result = await submit_all_actions(session)
            # p1 fails → true narration; p2 succeeds → rewritten
            assert result.narration["p1"] == TRUE_NARRATION
            assert result.narration["p2"] == "rewritten for B"
            assert call_count == 2  # Both were attempted, not cancelled
