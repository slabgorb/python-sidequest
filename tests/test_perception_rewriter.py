"""Tests for PerceptionRewriter — story 11-2.

RED phase — these tests define the PerceptionRewriter that rewrites narration
for players with perception-altering statuses.

Architecture (from epic-11 context):
  - PerceptionRewriter takes true narration + dict of player_id→Character
  - Returns PartyResponse with per-player narration + true_narration
  - Players without statuses get the true narration verbatim (by identity)
  - Players with statuses get LLM-rewritten narration via ClaudeAgent
  - Multiple affected players get parallel rewrites via asyncio.gather
  - LLM failure falls back to true narration (graceful degradation)
  - Cost scales with drama: zero LLM calls when no statuses active

Acceptance criteria covered:
  AC1: Players without statuses receive identical true narration
  AC2: Players with statuses receive rewritten narration
  AC3: Multiple affected players trigger parallel rewrites via asyncio.gather
  AC4: LLM failure falls back to true narration without raising
  AC5: PartyResponse contains both per-player narration and true narration
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.discord.perception import PartyResponse, PerceptionRewriter
from sidequest.game.character import Character
from sidequest.orchestrator import AgentError, AgentTimeoutError


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

TRUE_NARRATION = (
    "The cavern opens into a vast underground lake. Bioluminescent fungi "
    "cling to the ceiling sixty feet above, casting a pale blue glow across "
    "the still water. At the far shore, a stone dock juts into the lake, "
    "and a flat-bottomed boat is tied there. Something moves beneath the "
    "surface — a dark shape, large and slow."
)

BLINDED_REWRITE = (
    "The air changes as the passage opens up — cooler, damper, with the "
    "faint echo of dripping water that tells you this space is vast. The "
    "ground beneath your boots transitions from rough stone to something "
    "smoother, slick with moisture. You hear the gentle lap of water ahead."
)

CHARMED_REWRITE = (
    "Lady Ashworth descends the staircase, her smile warm and genuine. Her "
    "attendants move to greet you properly. 'How wonderful that you've come,' "
    "she says, her voice carrying real affection."
)


def _make_players(**statuses: list[str]) -> dict[str, Character]:
    """Build a players dict. Each kwarg name becomes a player_id with those statuses."""
    result = {}
    for pid, status_list in statuses.items():
        result[pid] = Character(name=pid.title(), statuses=status_list)
    return result


# ---------------------------------------------------------------------------
# AC5: PartyResponse data structure
# ---------------------------------------------------------------------------


class TestPartyResponse:
    """AC5: PartyResponse contains both per-player narration and true narration."""

    def test_party_response_has_narration_dict(self):
        resp = PartyResponse(
            narration={"p1": "text for p1"},
            true_narration="the truth",
        )
        assert resp.narration == {"p1": "text for p1"}

    def test_party_response_has_true_narration(self):
        resp = PartyResponse(
            narration={"p1": "text"},
            true_narration="the truth",
        )
        assert resp.true_narration == "the truth"

    def test_party_response_multiple_players(self):
        resp = PartyResponse(
            narration={"p1": "a", "p2": "b", "p3": "c"},
            true_narration="original",
        )
        assert len(resp.narration) == 3
        assert resp.true_narration == "original"

    def test_party_response_narration_keys_match_player_ids(self):
        narration = {"player_1": "text1", "player_2": "text2"}
        resp = PartyResponse(narration=narration, true_narration="truth")
        assert set(resp.narration.keys()) == {"player_1", "player_2"}


# ---------------------------------------------------------------------------
# AC1: Players without statuses receive identical true narration
# ---------------------------------------------------------------------------


class TestNoStatuses:
    """AC1: Players without statuses get true narration verbatim."""

    @pytest.fixture()
    def rewriter(self):
        return PerceptionRewriter()

    @pytest.mark.asyncio()
    async def test_no_statuses_returns_true_narration(self, rewriter):
        players = _make_players(player_1=[], player_2=[], player_3=[])
        result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
        for pid in players:
            assert result.narration[pid] == TRUE_NARRATION

    @pytest.mark.asyncio()
    async def test_no_statuses_returns_by_identity(self, rewriter):
        """When no statuses, narration should be the same object (not a copy)."""
        players = _make_players(player_1=[], player_2=[])
        result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
        for pid in players:
            assert result.narration[pid] is TRUE_NARRATION

    @pytest.mark.asyncio()
    async def test_no_statuses_preserves_true_narration_field(self, rewriter):
        players = _make_players(player_1=[])
        result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
        assert result.true_narration is TRUE_NARRATION

    @pytest.mark.asyncio()
    async def test_no_statuses_makes_zero_llm_calls(self, rewriter):
        """Cost scales with drama — zero statuses means zero LLM calls."""
        players = _make_players(player_1=[], player_2=[], player_3=[])
        with patch.object(rewriter, "_rewrite", new_callable=AsyncMock) as mock_rewrite:
            await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            mock_rewrite.assert_not_called()

    @pytest.mark.asyncio()
    async def test_empty_players_dict(self, rewriter):
        result = await rewriter.rewrite_for_players(TRUE_NARRATION, {})
        assert result.narration == {}
        assert result.true_narration is TRUE_NARRATION

    @pytest.mark.asyncio()
    async def test_all_players_in_result(self, rewriter):
        """Every player_id in input appears in output narration dict."""
        players = _make_players(p1=[], p2=[], p3=[], p4=[])
        result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
        assert set(result.narration.keys()) == set(players.keys())


# ---------------------------------------------------------------------------
# AC2: Players with statuses receive rewritten narration
# ---------------------------------------------------------------------------


class TestWithStatuses:
    """AC2: Players with statuses get rewritten narration from LLM."""

    @pytest.fixture()
    def rewriter(self):
        rw = PerceptionRewriter()
        return rw

    @pytest.mark.asyncio()
    async def test_single_status_triggers_rewrite(self, rewriter):
        players = _make_players(player_1=["blinded"])
        with patch.object(
            rewriter, "_rewrite", new_callable=AsyncMock, return_value=BLINDED_REWRITE
        ):
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            assert result.narration["player_1"] == BLINDED_REWRITE
            assert result.narration["player_1"] != TRUE_NARRATION

    @pytest.mark.asyncio()
    async def test_only_affected_player_gets_rewrite(self, rewriter):
        """Unaffected players still get true narration."""
        players = {
            "affected": Character(name="Kael", statuses=["blinded"]),
            "unaffected": Character(name="Mira", statuses=[]),
        }
        with patch.object(
            rewriter, "_rewrite", new_callable=AsyncMock, return_value=BLINDED_REWRITE
        ):
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            assert result.narration["affected"] == BLINDED_REWRITE
            assert result.narration["unaffected"] is TRUE_NARRATION

    @pytest.mark.asyncio()
    async def test_rewrite_called_with_narration_and_character(self, rewriter):
        """_rewrite receives the true narration and the affected character."""
        char = Character(name="Kael", statuses=["charmed by Lady Ashworth"])
        players = {"p1": char}
        with patch.object(
            rewriter, "_rewrite", new_callable=AsyncMock, return_value=CHARMED_REWRITE
        ) as mock_rewrite:
            await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            mock_rewrite.assert_called_once_with(TRUE_NARRATION, char)

    @pytest.mark.asyncio()
    async def test_compound_statuses_single_rewrite_call(self, rewriter):
        """Multiple statuses on one character = one rewrite call, not one per status."""
        char = Character(
            name="Kael",
            statuses=["blinded", "charmed by Lady Ashworth"],
        )
        players = {"p1": char}
        with patch.object(
            rewriter, "_rewrite", new_callable=AsyncMock, return_value="rewritten"
        ) as mock_rewrite:
            await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            mock_rewrite.assert_called_once()

    @pytest.mark.asyncio()
    async def test_true_narration_preserved_in_response(self, rewriter):
        players = _make_players(player_1=["blinded"])
        with patch.object(
            rewriter, "_rewrite", new_callable=AsyncMock, return_value=BLINDED_REWRITE
        ):
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            assert result.true_narration is TRUE_NARRATION


# ---------------------------------------------------------------------------
# AC3: Multiple affected players trigger parallel rewrites
# ---------------------------------------------------------------------------


class TestParallelRewrites:
    """AC3: Multiple affected players trigger parallel rewrites via asyncio.gather."""

    @pytest.fixture()
    def rewriter(self):
        return PerceptionRewriter()

    @pytest.mark.asyncio()
    async def test_multiple_affected_players_all_get_rewrites(self, rewriter):
        players = {
            "p1": Character(name="Kael", statuses=["blinded"]),
            "p2": Character(name="Mira", statuses=["charmed by Lady Ashworth"]),
        }

        async def fake_rewrite(narration, character):
            if "blinded" in character.statuses:
                return BLINDED_REWRITE
            return CHARMED_REWRITE

        with patch.object(rewriter, "_rewrite", side_effect=fake_rewrite):
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            assert result.narration["p1"] == BLINDED_REWRITE
            assert result.narration["p2"] == CHARMED_REWRITE

    @pytest.mark.asyncio()
    async def test_rewrites_run_concurrently(self, rewriter):
        """Verify rewrites use asyncio.gather (concurrent, not sequential)."""
        call_order = []

        async def slow_rewrite(narration, character):
            call_order.append(f"start-{character.name}")
            await asyncio.sleep(0.05)
            call_order.append(f"end-{character.name}")
            return f"rewritten for {character.name}"

        players = {
            "p1": Character(name="Kael", statuses=["blinded"]),
            "p2": Character(name="Mira", statuses=["charmed"]),
        }
        with patch.object(rewriter, "_rewrite", side_effect=slow_rewrite):
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)

        # If truly parallel, both starts should happen before both ends
        assert result.narration["p1"] == "rewritten for Kael"
        assert result.narration["p2"] == "rewritten for Mira"
        # Both starts occur before any end (concurrent execution)
        start_indices = [i for i, x in enumerate(call_order) if x.startswith("start")]
        end_indices = [i for i, x in enumerate(call_order) if x.startswith("end")]
        assert max(start_indices) < min(end_indices)

    @pytest.mark.asyncio()
    async def test_mix_of_affected_and_unaffected(self, rewriter):
        """Only affected players get _rewrite calls; unaffected get true narration."""
        players = {
            "affected_1": Character(name="Kael", statuses=["blinded"]),
            "unaffected": Character(name="Mira", statuses=[]),
            "affected_2": Character(name="Elara", statuses=["paranoid delusion"]),
        }
        rewrite_calls = []

        async def track_rewrite(narration, character):
            rewrite_calls.append(character.name)
            return f"rewritten-{character.name}"

        with patch.object(rewriter, "_rewrite", side_effect=track_rewrite):
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)

        assert len(rewrite_calls) == 2
        assert "Kael" in rewrite_calls
        assert "Elara" in rewrite_calls
        assert "Mira" not in rewrite_calls
        assert result.narration["unaffected"] is TRUE_NARRATION

    @pytest.mark.asyncio()
    async def test_rewrite_count_matches_affected_count(self, rewriter):
        """N affected players = N rewrite calls, regardless of total player count."""
        players = {
            "p1": Character(name="A", statuses=["blinded"]),
            "p2": Character(name="B", statuses=[]),
            "p3": Character(name="C", statuses=["charmed"]),
            "p4": Character(name="D", statuses=[]),
        }
        with patch.object(
            rewriter, "_rewrite", new_callable=AsyncMock, return_value="rw"
        ) as mock_rewrite:
            await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            assert mock_rewrite.call_count == 2


# ---------------------------------------------------------------------------
# AC4: LLM failure falls back to true narration
# ---------------------------------------------------------------------------


class TestGracefulDegradation:
    """AC4: LLM failure falls back to true narration without raising."""

    @pytest.fixture()
    def rewriter(self):
        return PerceptionRewriter()

    @pytest.mark.asyncio()
    async def test_agent_error_falls_back(self, rewriter):
        players = _make_players(player_1=["blinded"])
        with patch.object(
            rewriter, "_rewrite", new_callable=AsyncMock, side_effect=AgentError("boom")
        ):
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            assert result.narration["player_1"] is TRUE_NARRATION

    @pytest.mark.asyncio()
    async def test_timeout_error_falls_back(self, rewriter):
        players = _make_players(player_1=["charmed"])
        with patch.object(
            rewriter,
            "_rewrite",
            new_callable=AsyncMock,
            side_effect=AgentTimeoutError("timed out"),
        ):
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            assert result.narration["player_1"] is TRUE_NARRATION

    @pytest.mark.asyncio()
    async def test_generic_exception_falls_back(self, rewriter):
        """Even unexpected exceptions degrade gracefully."""
        players = _make_players(player_1=["blinded"])
        with patch.object(
            rewriter,
            "_rewrite",
            new_callable=AsyncMock,
            side_effect=RuntimeError("unexpected"),
        ):
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            assert result.narration["player_1"] is TRUE_NARRATION

    @pytest.mark.asyncio()
    async def test_partial_failure_some_succeed(self, rewriter):
        """One player's rewrite fails, another succeeds — each gets appropriate result."""
        players = {
            "success": Character(name="Kael", statuses=["blinded"]),
            "failure": Character(name="Mira", statuses=["charmed"]),
        }
        call_count = 0

        async def selective_failure(narration, character):
            nonlocal call_count
            call_count += 1
            if character.name == "Mira":
                raise AgentError("LLM failed for Mira")
            return BLINDED_REWRITE

        with patch.object(rewriter, "_rewrite", side_effect=selective_failure):
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)

        assert result.narration["success"] == BLINDED_REWRITE
        assert result.narration["failure"] is TRUE_NARRATION

    @pytest.mark.asyncio()
    async def test_fallback_does_not_raise(self, rewriter):
        """The caller should never see an exception from a failed rewrite."""
        players = _make_players(player_1=["blinded"])
        with patch.object(
            rewriter,
            "_rewrite",
            new_callable=AsyncMock,
            side_effect=AgentError("boom"),
        ):
            # This should not raise
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            assert isinstance(result, PartyResponse)

    @pytest.mark.asyncio()
    async def test_all_rewrites_fail_all_get_true_narration(self, rewriter):
        """If every rewrite fails, every player gets true narration."""
        players = {
            "p1": Character(name="A", statuses=["blinded"]),
            "p2": Character(name="B", statuses=["charmed"]),
        }
        with patch.object(
            rewriter,
            "_rewrite",
            new_callable=AsyncMock,
            side_effect=AgentError("all fail"),
        ):
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            for pid in players:
                assert result.narration[pid] is TRUE_NARRATION


# ---------------------------------------------------------------------------
# Prompt composition
# ---------------------------------------------------------------------------


class TestPromptComposition:
    """The rewrite prompt includes narration text and character statuses."""

    @pytest.fixture()
    def rewriter(self):
        return PerceptionRewriter()

    def test_rewriter_has_rewrite_agent(self, rewriter):
        """PerceptionRewriter owns a dedicated ClaudeAgent for rewrites."""
        assert hasattr(rewriter, "_rewrite_agent")

    def test_rewrite_agent_uses_sonnet(self, rewriter):
        """Rewrite agent uses Sonnet model (lightweight for stylistic transforms)."""
        assert rewriter._rewrite_agent.model == "sonnet"

    def test_rewrite_agent_is_headless(self, rewriter):
        """Rewrite agent runs in headless mode."""
        from sidequest.orchestrator import ExecutionMode

        assert rewriter._rewrite_agent.mode == ExecutionMode.HEADLESS

    def test_rewrite_agent_has_system_prompt(self, rewriter):
        """Rewrite agent has a focused system prompt about perception rewriting."""
        assert rewriter._rewrite_agent.system_prompt
        assert len(rewriter._rewrite_agent.system_prompt) > 0


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases a good Igor would never leave untethted."""

    @pytest.fixture()
    def rewriter(self):
        return PerceptionRewriter()

    @pytest.mark.asyncio()
    async def test_empty_narration_string(self, rewriter):
        """Empty narration should pass through without error."""
        players = _make_players(p1=[])
        result = await rewriter.rewrite_for_players("", players)
        assert result.narration["p1"] == ""
        assert result.true_narration == ""

    @pytest.mark.asyncio()
    async def test_single_player_no_statuses(self, rewriter):
        players = _make_players(solo=[])
        result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
        assert result.narration["solo"] is TRUE_NARRATION

    @pytest.mark.asyncio()
    async def test_rewrite_returns_empty_string_is_kept(self, rewriter):
        """If LLM returns empty string, that's still a valid rewrite (not a fallback case)."""
        players = _make_players(p1=["blinded"])
        with patch.object(
            rewriter, "_rewrite", new_callable=AsyncMock, return_value=""
        ):
            result = await rewriter.rewrite_for_players(TRUE_NARRATION, players)
            assert result.narration["p1"] == ""
