"""Tests for perception rewrite prompt tuning and fallback — story 11-5.

RED phase — these tests define the quality gates and fallback behaviors
that 11-5 adds on top of 11-2's core PerceptionRewriter.

Acceptance criteria:
  AC1: Rewritten narration within 20% of original length
  AC2: Compound statuses → single coherent rewrite (not mashed together)
  AC3: Timeout → true narration fallback without error
  AC4: Empty LLM response → true narration fallback without error
  AC5: At least 3 of 5 example scenarios produce qualitatively correct rewrites

The key difference from 11-2 tests: these test the _rewrite method's own
validation and fallback logic, not just rewrite_for_players' gather-level
error handling. The production code must grow length validation, empty
response detection, and malformed output rejection.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.discord.perception import (
    PERCEPTION_REWRITER_SYSTEM_PROMPT,
    PartyResponse,
    PerceptionRewriter,
)
from sidequest.game.character import Character
from sidequest.orchestrator import AgentError, AgentTimeoutError


# ---------------------------------------------------------------------------
# Shared fixtures and scenario data
# ---------------------------------------------------------------------------

# Scenario 1: Blinded
SCENARIO_1_TRUE = (
    "The cavern opens into a vast underground lake. Bioluminescent fungi "
    "cling to the ceiling sixty feet above, casting a pale blue glow across "
    "the still water. At the far shore, a stone dock juts into the lake, "
    "and a flat-bottomed boat is tied there. Something moves beneath the "
    "surface — a dark shape, large and slow."
)

# Scenario 2: Charmed by Lady Ashworth
SCENARIO_2_TRUE = (
    'Lady Ashworth descends the staircase, her smile fixed and practiced. '
    'Her guards fan out to block the exits. "How wonderful that you\'ve come," '
    'she says, her voice carrying the warmth of someone greeting a useful tool. '
    '"I have a task that requires... disposable talent."'
)

# Scenario 3: Can Read Ancient Runic
SCENARIO_3_TRUE = (
    "The altar is carved from a single block of obsidian. Strange symbols "
    "cover every surface — angular, deliberate marks that might be decoration "
    "or might be writing. At the altar's center, a shallow bowl holds a dark "
    "residue. The air smells of old copper."
)

# Scenario 4: Paranoid Delusion
SCENARIO_4_TRUE = (
    "The party makes camp in a clearing. Brennan the Smith tends the fire, "
    "humming quietly. Sera sharpens her daggers with methodical, even strokes. "
    "The forest is still tonight — no wind, no animal calls. Just the crackle "
    "of the fire and the rasp of steel on stone."
)

# Scenario 5: Traitor (Compound Statuses)
SCENARIO_5_TRUE = (
    "The Heartstone sits in its reliquary, pulsing with a faint amber light. "
    "The temple guardian, an ancient construct of bronze and jade, stands "
    'motionless beside it. Father Aldric gestures to the party. "The '
    'Heartstone must be destroyed. It is the source of the blight."'
)


@pytest.fixture()
def rewriter():
    return PerceptionRewriter()


# ---------------------------------------------------------------------------
# AC1: Rewritten narration within 20% of original length
# ---------------------------------------------------------------------------


class TestLengthPreservation:
    """AC1: Rewrites that deviate >20% from original length should fallback."""

    @pytest.mark.asyncio()
    async def test_rewrite_too_long_falls_back(self, rewriter):
        """A rewrite >120% of original length should be rejected, fallback to true narration."""
        players = {"p1": Character(name="Kael", statuses=["blinded"])}
        # Return a rewrite that's 2x the original length (way over 20%)
        bloated = SCENARIO_1_TRUE * 3

        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(return_value=bloated)
            result = await rewriter.rewrite_for_players(SCENARIO_1_TRUE, players)
            assert result.narration["p1"] == SCENARIO_1_TRUE

    @pytest.mark.asyncio()
    async def test_rewrite_too_short_falls_back(self, rewriter):
        """A rewrite <80% of original length should be rejected, fallback to true narration."""
        players = {"p1": Character(name="Kael", statuses=["blinded"])}
        # Return a rewrite that's way too short
        stubby = "It's dark."

        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(return_value=stubby)
            result = await rewriter.rewrite_for_players(SCENARIO_1_TRUE, players)
            assert result.narration["p1"] == SCENARIO_1_TRUE

    @pytest.mark.asyncio()
    async def test_rewrite_within_bounds_accepted(self, rewriter):
        """A rewrite within 80-120% of original length should be kept."""
        players = {"p1": Character(name="Kael", statuses=["blinded"])}
        # Create a rewrite that's ~same length as original
        good_rewrite = (
            "The air shifts as the passage widens — cooler, damper, with the "
            "faint echo of dripping water that tells you this space is vast. "
            "The ground beneath your boots smooths out, slick with moisture. "
            "You hear the gentle lap of water ahead, close. Something stirs "
            "below the surface — a low displacement, a current that shouldn't be there."
        )

        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(return_value=good_rewrite)
            result = await rewriter.rewrite_for_players(SCENARIO_1_TRUE, players)
            assert result.narration["p1"] == good_rewrite

    @pytest.mark.asyncio()
    async def test_length_check_uses_character_count(self, rewriter):
        """Length comparison should use len() on the string (character count)."""
        original = "A" * 100
        players = {"p1": Character(name="Kael", statuses=["blinded"])}

        # 121 chars = 121% of 100 → too long
        too_long = "B" * 121
        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(return_value=too_long)
            result = await rewriter.rewrite_for_players(original, players)
            assert result.narration["p1"] == original

    @pytest.mark.asyncio()
    async def test_length_boundary_at_120_percent(self, rewriter):
        """Exactly 120% of original length should be accepted (boundary)."""
        original = "A" * 100
        players = {"p1": Character(name="Kael", statuses=["blinded"])}

        at_boundary = "B" * 120
        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(return_value=at_boundary)
            result = await rewriter.rewrite_for_players(original, players)
            assert result.narration["p1"] == at_boundary

    @pytest.mark.asyncio()
    async def test_length_boundary_at_80_percent(self, rewriter):
        """Exactly 80% of original length should be accepted (boundary)."""
        original = "A" * 100
        players = {"p1": Character(name="Kael", statuses=["blinded"])}

        at_boundary = "B" * 80
        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(return_value=at_boundary)
            result = await rewriter.rewrite_for_players(original, players)
            assert result.narration["p1"] == at_boundary


# ---------------------------------------------------------------------------
# AC2: Compound statuses → single coherent rewrite
# ---------------------------------------------------------------------------


class TestCompoundStatuses:
    """AC2: Compound statuses produce a single coherent rewrite prompt."""

    def test_prompt_includes_all_statuses(self, rewriter):
        """The rewrite prompt should list all statuses in a single prompt."""
        char = Character(
            name="Kael",
            statuses=["secret objective: steal the Heartstone", "telepathic link with Morvain"],
        )
        prompt = rewriter._build_rewrite_prompt(SCENARIO_5_TRUE, char)
        assert "secret objective: steal the Heartstone" in prompt
        assert "telepathic link with Morvain" in prompt

    def test_prompt_is_single_prompt_not_multiple(self, rewriter):
        """Compound statuses should produce one prompt, not one per status."""
        char = Character(
            name="Kael",
            statuses=["blinded", "charmed by Lady Ashworth", "paranoid delusion"],
        )
        prompt = rewriter._build_rewrite_prompt(SCENARIO_1_TRUE, char)
        # The prompt should be a single string containing all statuses
        assert isinstance(prompt, str)
        assert "blinded" in prompt
        assert "charmed by Lady Ashworth" in prompt
        assert "paranoid delusion" in prompt

    def test_prompt_includes_character_name(self, rewriter):
        """The prompt should reference the character by name."""
        char = Character(name="Elara", statuses=["blinded"])
        prompt = rewriter._build_rewrite_prompt(SCENARIO_1_TRUE, char)
        assert "Elara" in prompt

    def test_prompt_includes_original_narration(self, rewriter):
        """The prompt should include the full original narration text."""
        char = Character(name="Kael", statuses=["blinded"])
        prompt = rewriter._build_rewrite_prompt(SCENARIO_1_TRUE, char)
        assert SCENARIO_1_TRUE in prompt

    def test_prompt_instructs_length_preservation(self, rewriter):
        """The prompt should explicitly instruct length/style preservation."""
        char = Character(name="Kael", statuses=["blinded"])
        prompt = rewriter._build_rewrite_prompt(SCENARIO_1_TRUE, char)
        assert "length" in prompt.lower() or "same length" in prompt.lower()

    def test_prompt_instructs_no_meta_commentary(self, rewriter):
        """The prompt should instruct no meta-commentary or OOC notes."""
        char = Character(name="Kael", statuses=["blinded"])
        prompt = rewriter._build_rewrite_prompt(SCENARIO_1_TRUE, char)
        prompt_lower = prompt.lower()
        assert "meta" in prompt_lower or "out-of-character" in prompt_lower or "condition itself" in prompt_lower


# ---------------------------------------------------------------------------
# AC3: Timeout → true narration fallback without error
# ---------------------------------------------------------------------------


class TestTimeoutFallback:
    """AC3: Timeout at the _rewrite level produces true narration fallback."""

    @pytest.mark.asyncio()
    async def test_rewrite_timeout_falls_back(self, rewriter):
        """When _rewrite_agent.send times out, _rewrite returns true narration."""
        char = Character(name="Kael", statuses=["blinded"])
        players = {"p1": char}

        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(side_effect=AgentTimeoutError("timed out"))
            result = await rewriter.rewrite_for_players(SCENARIO_1_TRUE, players)
            assert result.narration["p1"] == SCENARIO_1_TRUE

    @pytest.mark.asyncio()
    async def test_timeout_does_not_raise(self, rewriter):
        """Timeout should never propagate to the caller."""
        char = Character(name="Kael", statuses=["blinded"])
        players = {"p1": char}

        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(side_effect=AgentTimeoutError("timed out"))
            # Should not raise
            result = await rewriter.rewrite_for_players(SCENARIO_1_TRUE, players)
            assert isinstance(result, PartyResponse)

    @pytest.mark.asyncio()
    async def test_timeout_logs_warning(self, rewriter):
        """Timeout fallback should log a warning for observability."""
        char = Character(name="Kael", statuses=["blinded"])
        players = {"p1": char}

        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(side_effect=AgentTimeoutError("timed out"))
            with patch("sidequest.discord.perception.logger") as mock_logger:
                await rewriter.rewrite_for_players(SCENARIO_1_TRUE, players)
                mock_logger.warning.assert_called()


# ---------------------------------------------------------------------------
# AC4: Empty LLM response → true narration fallback without error
# ---------------------------------------------------------------------------


class TestEmptyResponseFallback:
    """AC4: Empty or whitespace-only LLM responses fallback to true narration."""

    @pytest.mark.asyncio()
    async def test_empty_string_response_falls_back(self, rewriter):
        """An empty string from the LLM should trigger fallback."""
        players = {"p1": Character(name="Kael", statuses=["blinded"])}

        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(return_value="")
            result = await rewriter.rewrite_for_players(SCENARIO_1_TRUE, players)
            assert result.narration["p1"] == SCENARIO_1_TRUE

    @pytest.mark.asyncio()
    async def test_whitespace_only_response_falls_back(self, rewriter):
        """A whitespace-only response should trigger fallback."""
        players = {"p1": Character(name="Kael", statuses=["blinded"])}

        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(return_value="   \n\t  ")
            result = await rewriter.rewrite_for_players(SCENARIO_1_TRUE, players)
            assert result.narration["p1"] == SCENARIO_1_TRUE

    @pytest.mark.asyncio()
    async def test_none_response_falls_back(self, rewriter):
        """A None response from the LLM should trigger fallback."""
        players = {"p1": Character(name="Kael", statuses=["blinded"])}

        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(return_value=None)
            result = await rewriter.rewrite_for_players(SCENARIO_1_TRUE, players)
            assert result.narration["p1"] == SCENARIO_1_TRUE

    @pytest.mark.asyncio()
    async def test_empty_response_does_not_raise(self, rewriter):
        """Empty response fallback should never propagate an error."""
        players = {"p1": Character(name="Kael", statuses=["blinded"])}

        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(return_value="")
            result = await rewriter.rewrite_for_players(SCENARIO_1_TRUE, players)
            assert isinstance(result, PartyResponse)

    @pytest.mark.asyncio()
    async def test_malformed_json_response_falls_back(self, rewriter):
        """If the LLM returns JSON or other non-narration content, fallback."""
        players = {"p1": Character(name="Kael", statuses=["blinded"])}

        with patch.object(
            rewriter, "_rewrite_agent", create=True
        ) as mock_agent:
            mock_agent.send = MagicMock(return_value='{"error": "malformed"}')
            result = await rewriter.rewrite_for_players(SCENARIO_1_TRUE, players)
            assert result.narration["p1"] == SCENARIO_1_TRUE


# ---------------------------------------------------------------------------
# AC5: Example scenarios — prompt composition quality
# ---------------------------------------------------------------------------


class TestScenarioPromptComposition:
    """AC5: Verify prompt composition against the 5 canonical scenarios.

    These tests verify the rewrite prompt is correctly assembled for each
    scenario. They test prompt structure, not LLM output quality.
    """

    def test_scenario_1_blinded_prompt(self, rewriter):
        """Scenario 1: Blinded — prompt includes 'blinded' status and full narration."""
        char = Character(name="Kael", statuses=["blinded"])
        prompt = rewriter._build_rewrite_prompt(SCENARIO_1_TRUE, char)
        assert "blinded" in prompt
        assert "Kael" in prompt
        assert "Bioluminescent fungi" in prompt

    def test_scenario_2_charmed_prompt(self, rewriter):
        """Scenario 2: Charmed — prompt includes charm target in status."""
        char = Character(name="Mira", statuses=["charmed by Lady Ashworth"])
        prompt = rewriter._build_rewrite_prompt(SCENARIO_2_TRUE, char)
        assert "charmed by Lady Ashworth" in prompt
        assert "Mira" in prompt
        assert "Lady Ashworth descends" in prompt

    def test_scenario_3_ancient_runic_prompt(self, rewriter):
        """Scenario 3: Can read Ancient Runic — prompt includes knowledge status."""
        char = Character(name="Elara", statuses=["can read Ancient Runic"])
        prompt = rewriter._build_rewrite_prompt(SCENARIO_3_TRUE, char)
        assert "can read Ancient Runic" in prompt
        assert "Elara" in prompt
        assert "Strange symbols" in prompt

    def test_scenario_4_paranoid_prompt(self, rewriter):
        """Scenario 4: Paranoid delusion — prompt includes paranoia status."""
        char = Character(name="Brennan", statuses=["paranoid delusion"])
        prompt = rewriter._build_rewrite_prompt(SCENARIO_4_TRUE, char)
        assert "paranoid delusion" in prompt
        assert "Brennan" in prompt
        assert "camp in a clearing" in prompt

    def test_scenario_5_compound_traitor_prompt(self, rewriter):
        """Scenario 5: Traitor — compound statuses both present in single prompt."""
        char = Character(
            name="Vex",
            statuses=["secret objective: steal the Heartstone", "telepathic link with Morvain"],
        )
        prompt = rewriter._build_rewrite_prompt(SCENARIO_5_TRUE, char)
        assert "secret objective: steal the Heartstone" in prompt
        assert "telepathic link with Morvain" in prompt
        assert "Vex" in prompt
        assert "Heartstone sits in its reliquary" in prompt


# ---------------------------------------------------------------------------
# System prompt quality gates
# ---------------------------------------------------------------------------


class TestSystemPrompt:
    """The perception rewriter system prompt should contain quality guardrails."""

    def test_system_prompt_instructs_length_preservation(self):
        assert "length" in PERCEPTION_REWRITER_SYSTEM_PROMPT.lower()

    def test_system_prompt_instructs_style_preservation(self):
        assert "style" in PERCEPTION_REWRITER_SYSTEM_PROMPT.lower()

    def test_system_prompt_forbids_meta_commentary(self):
        prompt_lower = PERCEPTION_REWRITER_SYSTEM_PROMPT.lower()
        assert "meta-commentary" in prompt_lower or "meta commentary" in prompt_lower

    def test_system_prompt_forbids_condition_mention(self):
        """Prompt should instruct not to mention the condition itself."""
        prompt_lower = PERCEPTION_REWRITER_SYSTEM_PROMPT.lower()
        assert "condition" in prompt_lower

    def test_system_prompt_instructs_narration_only(self):
        """System prompt should tell the LLM to output only narration prose."""
        prompt_lower = PERCEPTION_REWRITER_SYSTEM_PROMPT.lower()
        assert "narrat" in prompt_lower or "prose" in prompt_lower or "voice" in prompt_lower
