"""Tests for multiplayer hidden role — player as killer/rat via private perception.

Story 56-11: Multiplayer hidden role assignment
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC-1: Hidden-role player receives different narration via perception rewriter
  AC-2: Aside parameter routes to narrator with role context, not broadcast
  AC-3: Innocent players receive standard narration, no leakage
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.agents.perception_rewriter import PerceptionRewriter
from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.models import (
    AssignmentMatrix,
    AtmosphereMatrix,
    AtmosphereVariant,
    Suspect,
)
from sidequest.scenario.engine import AssignmentEngine, ScenarioAssignment


# ── Helpers ───────────────────────────────────────────────────────────


def _make_character(
    name: str = "Thrain",
    player_name: str | None = None,
    statuses: list[str] | None = None,
) -> Character:
    """Create a test character with optional status effects."""
    return Character(
        name=name,
        char_class="warrior",
        statuses=statuses or [],
        player_name=player_name or name.lower(),
    )


def _make_state() -> GameState:
    """Create a minimal test game state."""
    return GameState()


def _make_assignment(
    suspect_id: str = "marco",
    player_as_role: str | None = None,
) -> ScenarioAssignment:
    """Create a test scenario assignment."""
    return ScenarioAssignment(
        suspect_id=suspect_id,
        motive="revenge",
        method="poison",
        opportunity="late_night",
        atmosphere_id="stormy",
        weather="heavy_rain",
        mood_baseline="tense",
        player_as_role=player_as_role,
    )


def _make_matrix() -> AssignmentMatrix:
    """Build a matrix with guilty-eligible suspects."""
    return AssignmentMatrix(
        suspects=[
            Suspect(
                id="marco",
                archetype_ref="bartender",
                can_be_guilty=True,
                motives=["revenge", "greed"],
                methods=["poison", "knife"],
                opportunities=["late_night", "during_storm"],
            ),
            Suspect(
                id="elena",
                archetype_ref="singer",
                can_be_guilty=True,
                motives=["jealousy"],
                methods=["knife"],
                opportunities=["late_night"],
            ),
        ],
        motives=["revenge", "greed", "jealousy"],
        methods=["poison", "knife"],
        opportunities=["late_night", "during_storm"],
    )


def _make_atmosphere() -> AtmosphereMatrix:
    return AtmosphereMatrix(
        variants=[
            AtmosphereVariant(
                id="stormy",
                weather="heavy_rain",
                setting_status="power_flickering",
                mood_baseline="tense",
            ),
        ]
    )


SAMPLE_NARRATION = (
    "The warehouse is dimly lit, rain hammering the corrugated roof. "
    "Marco leans against the far wall, arms crossed. Elena fidgets near "
    "the door. Tension is thick — someone here knows more than they're saying."
)


# ── AC-1: Hidden-role player receives different narration ─────────────


class TestAC1_HiddenRolePerception:
    """Perception rewriter produces role-specific narration for hidden-role player."""

    def test_scenario_perception_modifiers_exist(self) -> None:
        """PerceptionRewriter should have scenario role modifiers (guilty, investigator, rat)."""
        from sidequest.agents.perception_rewriter import _SCENARIO_PERCEPTION

        assert "guilty_role" in _SCENARIO_PERCEPTION
        assert "investigator_role" in _SCENARIO_PERCEPTION
        assert "rat_role" in _SCENARIO_PERCEPTION

    def test_scenario_perception_modifiers_are_strings(self) -> None:
        """Each scenario perception modifier should be a non-empty rewrite instruction."""
        from sidequest.agents.perception_rewriter import _SCENARIO_PERCEPTION

        for key, value in _SCENARIO_PERCEPTION.items():
            assert isinstance(value, str)
            assert len(value) > 10, f"Modifier {key} is too short to be useful"

    def test_has_scenario_role_detects_hidden_role(self) -> None:
        """has_scenario_role() returns True when character has a scenario role assigned."""
        rewriter = PerceptionRewriter()
        char = _make_character("Marco")
        assignment = _make_assignment(player_as_role="marco")
        assert rewriter.has_scenario_role(char, assignment) is True

    def test_has_scenario_role_false_for_innocent(self) -> None:
        """has_scenario_role() returns False for innocent players."""
        rewriter = PerceptionRewriter()
        char = _make_character("Elena", player_name="elena")
        # marco is the guilty one, elena is not
        assignment = _make_assignment(suspect_id="marco", player_as_role="marco")
        assert rewriter.has_scenario_role(char, assignment) is False

    @pytest.mark.asyncio
    async def test_rewrite_for_hidden_role_calls_claude(self) -> None:
        """Hidden-role player's narration gets rewritten via Claude with role context."""
        rewriter = PerceptionRewriter()
        char = _make_character("Marco", player_name="marco")
        assignment = _make_assignment(player_as_role="marco")
        state = _make_state()

        with patch.object(rewriter, "_call_claude", new_callable=AsyncMock) as mock:
            mock.return_value = (
                "The warehouse is dimly lit. You notice Elena glancing at the spot "
                "where you stashed the evidence. Your cover is holding — for now."
            )
            result = await rewriter.rewrite_for_scenario_role(
                SAMPLE_NARRATION, char, assignment, "guilty_role"
            )
            mock.assert_called_once()
            assert isinstance(result, str)
            assert len(result) > 0

    @pytest.mark.asyncio
    async def test_rewrite_prompt_includes_role_modifier(self) -> None:
        """The prompt sent to Claude includes the scenario perception modifier text."""
        rewriter = PerceptionRewriter()
        char = _make_character("Marco", player_name="marco")
        assignment = _make_assignment(player_as_role="marco")
        state = _make_state()

        with patch.object(rewriter, "_call_claude", new_callable=AsyncMock) as mock:
            mock.return_value = "Rewritten for guilty perception."
            await rewriter.rewrite_for_scenario_role(
                SAMPLE_NARRATION, char, assignment, "guilty_role"
            )
            prompt = mock.call_args[0][0]
            # Prompt must include the guilty_role perception modifier text
            assert "cover" in prompt.lower() or "deflect" in prompt.lower() or "guilty" in prompt.lower()

    @pytest.mark.asyncio
    async def test_rewrite_for_players_with_hidden_role(self) -> None:
        """rewrite_for_players returns different narration for hidden-role player vs others."""
        rewriter = PerceptionRewriter()
        guilty_char = _make_character("Marco", player_name="marco")
        innocent_char = _make_character("Elena", player_name="elena")
        characters = [guilty_char, innocent_char]
        assignment = _make_assignment(player_as_role="marco")
        state = _make_state()

        async def mock_claude(prompt: str) -> str:
            if "guilty" in prompt.lower() or "cover" in prompt.lower():
                return "You notice Elena's eyes darting to the corner. Your cover holds."
            return SAMPLE_NARRATION

        with patch.object(rewriter, "_call_claude", side_effect=mock_claude):
            results = await rewriter.rewrite_for_players_scenario(
                SAMPLE_NARRATION, characters, state, assignment
            )

        # Marco (guilty) gets rewritten narration
        assert results["marco"] != SAMPLE_NARRATION
        assert "cover" in results["marco"].lower()
        # Elena (innocent) gets original narration
        assert results["elena"] == SAMPLE_NARRATION

    @pytest.mark.asyncio
    async def test_rat_role_perception_differs_from_guilty(self) -> None:
        """Different scenario roles produce different perception rewrites."""
        rewriter = PerceptionRewriter()
        char = _make_character("Vinnie", player_name="vinnie")
        assignment = _make_assignment(player_as_role="vinnie")

        prompts_seen: list[str] = []

        async def capture_prompt(prompt: str) -> str:
            prompts_seen.append(prompt)
            return "Rewritten."

        with patch.object(rewriter, "_call_claude", side_effect=capture_prompt):
            await rewriter.rewrite_for_scenario_role(
                SAMPLE_NARRATION, char, assignment, "guilty_role"
            )
            await rewriter.rewrite_for_scenario_role(
                SAMPLE_NARRATION, char, assignment, "rat_role"
            )

        # Two different role types should produce different prompts
        assert len(prompts_seen) == 2
        assert prompts_seen[0] != prompts_seen[1]


# ── AC-2: Aside parameter routes to narrator with role context ────────


class TestAC2_AsideRouting:
    """Hidden-role player's aside reaches narrator with role context, not broadcast."""

    def test_assignment_has_player_as_role_field(self) -> None:
        """ScenarioAssignment should have a player_as_role field for player-hidden-role."""
        assignment = _make_assignment(player_as_role="marco")
        assert assignment.player_as_role == "marco"

    def test_assignment_player_as_role_default_none(self) -> None:
        """player_as_role defaults to None (NPC is the hidden role)."""
        assignment = ScenarioAssignment(
            suspect_id="marco",
            motive="revenge",
            method="poison",
            opportunity="late_night",
            atmosphere_id="stormy",
            weather="heavy_rain",
            mood_baseline="tense",
        )
        assert assignment.player_as_role is None

    def test_build_aside_context_includes_role(self) -> None:
        """build_aside_context() wraps player aside with role context for narrator."""
        from sidequest.scenario.context import build_aside_context

        assignment = _make_assignment(player_as_role="marco")
        aside_text = "I want to slip away to destroy the evidence in the back room"
        context = build_aside_context(aside_text, assignment)

        # Should include role context
        assert "hidden role" in context.lower() or "guilty" in context.lower()
        # Should include the original aside text
        assert "destroy the evidence" in context
        # Should include player identity
        assert "marco" in context.lower()

    def test_aside_context_not_broadcast(self) -> None:
        """build_aside_context() returns a narrator-only block, not a broadcast message."""
        from sidequest.scenario.context import build_aside_context

        assignment = _make_assignment(player_as_role="marco")
        aside_text = "I secretly pocket the knife"
        context = build_aside_context(aside_text, assignment)

        # Should be tagged for narrator only
        assert "NARRATOR" in context.upper() or "PRIVATE" in context.upper() or "SECRET" in context.upper()

    def test_aside_context_empty_aside_returns_empty(self) -> None:
        """Empty aside text returns empty string."""
        from sidequest.scenario.context import build_aside_context

        assignment = _make_assignment(player_as_role="marco")
        context = build_aside_context("", assignment)
        assert context == ""

    def test_aside_context_no_player_role_returns_standard(self) -> None:
        """When player_as_role is None, aside is formatted without role context."""
        from sidequest.scenario.context import build_aside_context

        assignment = _make_assignment(player_as_role=None)
        aside_text = "I search the drawer"
        context = build_aside_context(aside_text, assignment)

        # Still formatted as narrator context, but no hidden-role framing
        assert "search the drawer" in context
        assert "guilty" not in context.lower()
        assert "hidden role" not in context.lower()

    def test_assign_with_player_as_role(self) -> None:
        """AssignmentEngine.assign() accepts player_as_role parameter."""
        matrix = _make_matrix()
        atmosphere = _make_atmosphere()
        engine = AssignmentEngine(matrix, atmosphere)

        assignment = engine.assign(seed=42, player_as_role="player_1")
        assert assignment.player_as_role == "player_1"
        # suspect_id should still be chosen from matrix
        assert assignment.suspect_id in ["marco", "elena"]

    def test_assign_without_player_as_role_defaults_none(self) -> None:
        """AssignmentEngine.assign() without player_as_role sets it to None."""
        matrix = _make_matrix()
        atmosphere = _make_atmosphere()
        engine = AssignmentEngine(matrix, atmosphere)

        assignment = engine.assign(seed=42)
        assert assignment.player_as_role is None


# ── AC-3: Innocent players see standard narration, no leakage ─────────


class TestAC3_NoLeakage:
    """Innocent players receive standard narration with zero hidden-role artifacts."""

    @pytest.mark.asyncio
    async def test_innocent_players_get_original_narration(self) -> None:
        """All innocent players receive the exact original narration."""
        rewriter = PerceptionRewriter()
        guilty_char = _make_character("Marco", player_name="marco")
        innocent_1 = _make_character("Elena", player_name="elena")
        innocent_2 = _make_character("Rosa", player_name="rosa")
        characters = [guilty_char, innocent_1, innocent_2]
        assignment = _make_assignment(player_as_role="marco")
        state = _make_state()

        async def mock_claude(prompt: str) -> str:
            return "Marco sees guilty things."

        with patch.object(rewriter, "_call_claude", side_effect=mock_claude):
            results = await rewriter.rewrite_for_players_scenario(
                SAMPLE_NARRATION, characters, state, assignment
            )

        assert results["elena"] == SAMPLE_NARRATION
        assert results["rosa"] == SAMPLE_NARRATION

    @pytest.mark.asyncio
    async def test_innocent_narration_has_no_guilty_perception(self) -> None:
        """Innocent players' narration must not contain hidden-role perception text."""
        rewriter = PerceptionRewriter()
        guilty_char = _make_character("Marco", player_name="marco")
        innocent_char = _make_character("Elena", player_name="elena")
        characters = [guilty_char, innocent_char]
        assignment = _make_assignment(player_as_role="marco")
        state = _make_state()

        guilty_narration = (
            "You see Elena glancing at the evidence. Your cover is intact. "
            "You notice an escape route through the back."
        )

        async def mock_claude(prompt: str) -> str:
            return guilty_narration

        with patch.object(rewriter, "_call_claude", side_effect=mock_claude):
            results = await rewriter.rewrite_for_players_scenario(
                SAMPLE_NARRATION, characters, state, assignment
            )

        # Elena must NOT see Marco's guilty perception
        assert "cover" not in results["elena"].lower()
        assert "escape route" not in results["elena"].lower()
        # Elena gets the original, unmodified narration
        assert results["elena"] == SAMPLE_NARRATION

    @pytest.mark.asyncio
    async def test_no_claude_call_for_innocent_players(self) -> None:
        """Innocent players don't trigger Claude calls — pass-through only."""
        rewriter = PerceptionRewriter()
        innocent_1 = _make_character("Elena", player_name="elena")
        innocent_2 = _make_character("Rosa", player_name="rosa")
        characters = [innocent_1, innocent_2]
        # No player_as_role — all innocent (NPC is guilty)
        assignment = _make_assignment(player_as_role=None)
        state = _make_state()

        with patch.object(rewriter, "_call_claude", new_callable=AsyncMock) as mock:
            results = await rewriter.rewrite_for_players_scenario(
                SAMPLE_NARRATION, characters, state, assignment
            )
            mock.assert_not_called()

        assert results["elena"] == SAMPLE_NARRATION
        assert results["rosa"] == SAMPLE_NARRATION

    @pytest.mark.asyncio
    async def test_only_one_claude_call_for_hidden_role(self) -> None:
        """With 3 players and 1 hidden role, only 1 Claude call is made."""
        rewriter = PerceptionRewriter()
        guilty_char = _make_character("Marco", player_name="marco")
        innocent_1 = _make_character("Elena", player_name="elena")
        innocent_2 = _make_character("Rosa", player_name="rosa")
        characters = [guilty_char, innocent_1, innocent_2]
        assignment = _make_assignment(player_as_role="marco")
        state = _make_state()

        call_count = 0

        async def counting_claude(prompt: str) -> str:
            nonlocal call_count
            call_count += 1
            return "Guilty perception rewrite."

        with patch.object(rewriter, "_call_claude", side_effect=counting_claude):
            await rewriter.rewrite_for_players_scenario(
                SAMPLE_NARRATION, characters, state, assignment
            )

        assert call_count == 1, f"Expected 1 Claude call, got {call_count}"

    @pytest.mark.asyncio
    async def test_multiplayer_session_wires_scenario_perception(self) -> None:
        """MultiplayerSession integrates scenario assignment into perception rewrites."""
        from sidequest.game.multiplayer_session import MultiplayerSession

        mock_orchestrator = AsyncMock()
        mock_orchestrator.handle_player_input = AsyncMock(return_value=SAMPLE_NARRATION)

        guilty_char = _make_character("Marco", player_name="marco")
        innocent_char = _make_character("Elena", player_name="elena")
        players = {"marco": guilty_char, "elena": innocent_char}

        assignment = _make_assignment(player_as_role="marco")
        rewriter = PerceptionRewriter()

        session = MultiplayerSession(
            orchestrator=mock_orchestrator,
            players=players,
            perception=rewriter,
            scenario_assignment=assignment,
        )

        # Verify session has scenario_assignment attribute
        assert session.scenario_assignment is not None
        assert session.scenario_assignment.player_as_role == "marco"

    @pytest.mark.asyncio
    async def test_perception_combines_status_and_scenario_role(self) -> None:
        """A hidden-role player who is also blinded gets both rewrites applied."""
        rewriter = PerceptionRewriter()
        char = _make_character("Marco", player_name="marco", statuses=["blinded"])
        assignment = _make_assignment(player_as_role="marco")
        state = _make_state()

        prompts_seen: list[str] = []

        async def capture_prompt(prompt: str) -> str:
            prompts_seen.append(prompt)
            return "You hear footsteps. Your cover holds despite being unable to see."

        with patch.object(rewriter, "_call_claude", side_effect=capture_prompt):
            result = await rewriter.rewrite_for_scenario_role(
                SAMPLE_NARRATION, char, assignment, "guilty_role"
            )

        # At least one prompt should mention both blindness and guilty role context
        all_prompts = " ".join(prompts_seen).lower()
        assert "blind" in all_prompts or "cannot see" in all_prompts
        assert "guilty" in all_prompts or "cover" in all_prompts or "deflect" in all_prompts
