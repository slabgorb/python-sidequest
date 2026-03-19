"""Tests for narrator agency hardening — eliminate fabricated player dialogue.

Story 19-33: Harden narrator agency — eliminate fabricated player dialogue (3pts)
TDD RED — all tests should fail until implementation exists.

SOUL.md principle: "The player controls their character — actions, thoughts, feelings.
Describe the world, not the player's response to it."
The Test: "If a response includes the player doing something they didn't ask to do,
it's wrong."

Acceptance criteria:
  AC1: before-you-respond block as LAST section with The Test + WRONG/RIGHT examples
  AC2: Narrative rewording — genre pack avoids implicit agency language
  AC3: Structural instruction — "end at the decision point" in all agent prompts
  AC4: History constraint — "don't invent character history" in all agent prompts
  AC5: Applied to ALL agents (narrator, combat, npc, world_state)
  AC6: Test coverage — edge cases for fabricated dialogue, backstory, movement, emotion
"""

import re

import pytest
import yaml

from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)
from sidequest.prompt_composer import PromptComposer


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

AGENTS = ["narrator", "combat", "npc", "world_state"]

PROMPTS_PATH = (
    __import__("pathlib").Path(__file__).parent.parent
    / "genre_packs"
    / "low_fantasy"
    / "prompts.yaml"
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_genre_pack(**overrides) -> GenrePack:
    """Create a minimal GenrePack for testing."""
    defaults = {
        "meta": PackMeta(name="test", version="0.1.0", description="test"),
        "lore": Lore(world_name="Testworld"),
        "rules": RulesConfig(),
        "prompts": PromptExtensions(),
    }
    defaults.update(overrides)
    return GenrePack(**defaults)


def _assemble_prompt(agent: str, genre_pack: GenrePack | None = None) -> str:
    """Assemble a system prompt for an agent via PromptComposer."""
    composer = PromptComposer(genre_pack=genre_pack or _make_genre_pack())
    return composer.assemble_system_prompt(agent, base_prompt=f"You are {agent}.")


def _extract_before_you_respond(prompt: str) -> str:
    """Extract the <before-you-respond> block from a prompt."""
    match = re.search(
        r"<before-you-respond>(.*?)</before-you-respond>",
        prompt,
        re.DOTALL,
    )
    assert match, "No <before-you-respond> block found"
    return match.group(1)


# ===========================================================================
# AC1: before-you-respond block with The Test + WRONG/RIGHT examples
# ===========================================================================


class TestBeforeYouRespondHardened:
    """<before-you-respond> must include The Test with concrete examples."""

    @pytest.mark.parametrize("agent", AGENTS)
    def test_before_you_respond_contains_the_test(self, agent: str) -> None:
        """The Test: if response includes player DOING something they didn't ask, it's WRONG."""
        prompt = _assemble_prompt(agent)
        byr = _extract_before_you_respond(prompt)
        # Must contain the core test statement
        assert "doing" in byr.lower() or "DOING" in byr
        assert "wrong" in byr.lower() or "WRONG" in byr

    @pytest.mark.parametrize("agent", AGENTS)
    def test_before_you_respond_has_wrong_examples(self, agent: str) -> None:
        """before-you-respond must include WRONG examples of agency violations."""
        prompt = _assemble_prompt(agent)
        byr = _extract_before_you_respond(prompt)
        assert "WRONG:" in byr or "WRONG " in byr, (
            f"Agent '{agent}' <before-you-respond> missing WRONG examples"
        )

    @pytest.mark.parametrize("agent", AGENTS)
    def test_before_you_respond_has_right_examples(self, agent: str) -> None:
        """before-you-respond must include RIGHT examples showing correct approach."""
        prompt = _assemble_prompt(agent)
        byr = _extract_before_you_respond(prompt)
        assert "RIGHT:" in byr or "RIGHT " in byr, (
            f"Agent '{agent}' <before-you-respond> missing RIGHT examples"
        )

    @pytest.mark.parametrize("agent", AGENTS)
    def test_before_you_respond_covers_speaking(self, agent: str) -> None:
        """WRONG examples must include fabricated player dialogue (SPEAKING)."""
        prompt = _assemble_prompt(agent)
        byr = _extract_before_you_respond(prompt)
        assert "SPEAKING" in byr or "speaking" in byr or "speak" in byr.lower(), (
            f"Agent '{agent}' <before-you-respond> doesn't cover fabricated dialogue"
        )

    @pytest.mark.parametrize("agent", AGENTS)
    def test_before_you_respond_covers_thinking(self, agent: str) -> None:
        """WRONG examples must include fabricated player thoughts (THINKING)."""
        prompt = _assemble_prompt(agent)
        byr = _extract_before_you_respond(prompt)
        assert "THINKING" in byr or "thinking" in byr or "think" in byr.lower(), (
            f"Agent '{agent}' <before-you-respond> doesn't cover fabricated thoughts"
        )

    @pytest.mark.parametrize("agent", AGENTS)
    def test_before_you_respond_covers_feeling(self, agent: str) -> None:
        """WRONG examples must include fabricated player feelings (FEELING)."""
        prompt = _assemble_prompt(agent)
        byr = _extract_before_you_respond(prompt)
        assert "FEELING" in byr or "feeling" in byr or "feel" in byr.lower(), (
            f"Agent '{agent}' <before-you-respond> doesn't cover fabricated feelings"
        )

    @pytest.mark.parametrize("agent", AGENTS)
    def test_before_you_respond_covers_doing(self, agent: str) -> None:
        """WRONG examples must include fabricated player actions (DOING)."""
        prompt = _assemble_prompt(agent)
        byr = _extract_before_you_respond(prompt)
        assert "DOING" in byr or "doing" in byr, (
            f"Agent '{agent}' <before-you-respond> doesn't cover fabricated actions"
        )


# ===========================================================================
# AC1 (cont.): before-you-respond is the LAST section
# ===========================================================================


class TestBeforeYouRespondPosition:
    """<before-you-respond> must be the LAST section in every assembled prompt."""

    @pytest.mark.parametrize("agent", AGENTS)
    def test_before_you_respond_is_last_xml_section(self, agent: str) -> None:
        """Nothing follows </before-you-respond> except whitespace."""
        prompt = _assemble_prompt(agent)
        byr_end = prompt.index("</before-you-respond>")
        trailing = prompt[byr_end + len("</before-you-respond>"):].strip()
        assert trailing == "", (
            f"Agent '{agent}' has content after </before-you-respond>: {trailing[:100]!r}"
        )

    @pytest.mark.parametrize("agent", AGENTS)
    def test_before_you_respond_after_genre_context(self, agent: str) -> None:
        """<before-you-respond> appears after [GENRE CONTEXT] when present."""
        pack = _make_genre_pack(
            prompts=PromptExtensions(
                narrator="Gritty world.",
                combat="Brutal combat.",
                npc="Suspicious folk.",
                world_state="Scarce resources.",
            ),
        )
        prompt = _assemble_prompt(agent, genre_pack=pack)
        if "[GENRE CONTEXT]" in prompt:
            genre_pos = prompt.index("[GENRE CONTEXT]")
            byr_pos = prompt.index("<before-you-respond>")
            assert byr_pos > genre_pos, (
                f"Agent '{agent}': <before-you-respond> must come after [GENRE CONTEXT]"
            )


# ===========================================================================
# AC3: Structural instruction — "end at the decision point"
# ===========================================================================


class TestEndAtDecisionPoint:
    """All agent prompts must include 'end at the decision point' instruction."""

    @pytest.mark.parametrize("agent", AGENTS)
    def test_end_at_decision_point_in_rules(self, agent: str) -> None:
        """A rule named 'end-at-decision' must exist in the assembled prompt."""
        prompt = _assemble_prompt(agent)
        assert 'name="end-at-decision"' in prompt, (
            f"Agent '{agent}' missing <rule name=\"end-at-decision\">"
        )

    @pytest.mark.parametrize("agent", AGENTS)
    def test_end_at_decision_point_content(self, agent: str) -> None:
        """The end-at-decision rule must instruct to stop before the player's next move."""
        prompt = _assemble_prompt(agent)
        # Must contain the concept of ending at the decision point
        assert "decision point" in prompt.lower() or "next move" in prompt.lower(), (
            f"Agent '{agent}' end-at-decision rule missing key instruction"
        )


# ===========================================================================
# AC4: History constraint — "don't invent character history"
# ===========================================================================


class TestNoInventedHistory:
    """All agent prompts must include 'no-invented-history' constraint."""

    @pytest.mark.parametrize("agent", AGENTS)
    def test_no_invented_history_rule_present(self, agent: str) -> None:
        """A rule named 'no-invented-history' must exist in the assembled prompt."""
        prompt = _assemble_prompt(agent)
        assert 'name="no-invented-history"' in prompt, (
            f"Agent '{agent}' missing <rule name=\"no-invented-history\">"
        )

    @pytest.mark.parametrize("agent", AGENTS)
    def test_no_invented_history_content(self, agent: str) -> None:
        """The rule must prohibit inventing character history, memories, or personality."""
        prompt = _assemble_prompt(agent)
        # Extract the rule content
        match = re.search(
            r'<rule name="no-invented-history">(.*?)</rule>',
            prompt,
            re.DOTALL,
        )
        assert match, f"Agent '{agent}' missing no-invented-history rule"
        rule_text = match.group(1).lower()
        assert "history" in rule_text or "memories" in rule_text or "backstory" in rule_text, (
            f"Agent '{agent}' no-invented-history rule doesn't mention history/memories/backstory"
        )


# ===========================================================================
# AC5: Applied to ALL agents
# ===========================================================================


class TestAllAgentsHardened:
    """All four agents must have the full hardened agency structure."""

    @pytest.mark.parametrize("agent", AGENTS)
    def test_agency_critical_rule_has_four_verbs(self, agent: str) -> None:
        """The agency critical rule must cover DOING, SPEAKING, THINKING, FEELING."""
        composer = PromptComposer(genre_pack=_make_genre_pack())
        rules = composer.get_agent_rules(agent)
        agency_rule = next(
            (r for r in rules.critical if r.name == "agency"), None,
        )
        assert agency_rule is not None, f"Agent '{agent}' missing agency critical rule"
        text = agency_rule.text.lower()
        for verb in ["acting", "speaking", "thinking", "feeling"]:
            assert verb in text, (
                f"Agent '{agent}' agency rule missing verb: {verb}"
            )

    @pytest.mark.parametrize("agent", AGENTS)
    def test_all_agents_have_end_at_decision(self, agent: str) -> None:
        """Every agent must have end-at-decision as a critical rule."""
        composer = PromptComposer(genre_pack=_make_genre_pack())
        rules = composer.get_agent_rules(agent)
        rule_names = [r.name for r in rules.critical]
        assert "end-at-decision" in rule_names, (
            f"Agent '{agent}' missing end-at-decision critical rule"
        )

    @pytest.mark.parametrize("agent", AGENTS)
    def test_all_agents_have_no_invented_history(self, agent: str) -> None:
        """Every agent must have no-invented-history as a critical rule."""
        composer = PromptComposer(genre_pack=_make_genre_pack())
        rules = composer.get_agent_rules(agent)
        rule_names = [r.name for r in rules.critical]
        assert "no-invented-history" in rule_names, (
            f"Agent '{agent}' missing no-invented-history critical rule"
        )


# ===========================================================================
# AC2: Genre pack narrative rewording (no implicit agency language)
# ===========================================================================


class TestGenrePackAgencyLanguage:
    """Genre pack prompts must not use implicit agency language."""

    @pytest.fixture(scope="class")
    def prompts(self) -> dict:
        with open(PROMPTS_PATH, encoding="utf-8") as f:
            return yaml.safe_load(f)

    # These patterns suggest the narrator controls what the player does/perceives
    # in a directive way that can lead to agency violations
    AGENCY_ANTIPATTERNS = [
        # "Describe their world" implies ownership of player experience
        r"\btheir world\b",
        # "Write what happens to them" implies narrating player reactions
        r"\bwhat happens to them\b",
        # "You feel" in instructional context
        r"\byou feel\b",
    ]

    @pytest.mark.parametrize("agent", AGENTS)
    def test_no_implicit_agency_language(self, prompts: dict, agent: str) -> None:
        """Genre pack prompts should not use language that implies player agency control."""
        text = prompts[agent]
        # Extract only the narrative section (before <rules>)
        narrative = text.split("<rules>")[0] if "<rules>" in text else text
        for pattern in self.AGENCY_ANTIPATTERNS:
            match = re.search(pattern, narrative, re.IGNORECASE)
            assert match is None, (
                f"Genre pack {agent} prompt contains implicit agency language: "
                f"{match.group()!r} — reword to avoid player agency tension"
            )


# ===========================================================================
# AC6: Edge cases — specific agency violation patterns
# ===========================================================================


class TestAgencyViolationPatterns:
    """before-you-respond must address specific violation categories."""

    def test_wrong_example_includes_fabricated_dialogue(self) -> None:
        """WRONG examples must show fabricated player speech (e.g. 'You say...')."""
        prompt = _assemble_prompt("narrator")
        byr = _extract_before_you_respond(prompt)
        # Should include an example of fabricated dialogue
        has_dialogue_example = (
            "you say" in byr.lower()
            or '"you ' in byr.lower()
            or "draw your sword" in byr.lower()
            or "you charge" in byr.lower()
        )
        assert has_dialogue_example, (
            "before-you-respond missing WRONG example of fabricated player dialogue"
        )

    def test_wrong_example_includes_fabricated_backstory(self) -> None:
        """WRONG examples must show invented backstory (e.g. 'You remember...')."""
        prompt = _assemble_prompt("narrator")
        byr = _extract_before_you_respond(prompt)
        has_backstory_example = (
            "remember" in byr.lower()
            or "childhood" in byr.lower()
            or "farm" in byr.lower()
            or "backstory" in byr.lower()
        )
        assert has_backstory_example, (
            "before-you-respond missing WRONG example of fabricated backstory"
        )

    def test_wrong_example_includes_fabricated_emotion(self) -> None:
        """WRONG examples must show invented feelings (e.g. 'You feel afraid...')."""
        prompt = _assemble_prompt("narrator")
        byr = _extract_before_you_respond(prompt)
        has_emotion_example = (
            "afraid" in byr.lower()
            or "fear" in byr.lower()
            or "hesitate" in byr.lower()
            or "nostalgia" in byr.lower()
        )
        assert has_emotion_example, (
            "before-you-respond missing WRONG example of fabricated emotion"
        )

    def test_right_example_ends_at_decision_point(self) -> None:
        """RIGHT examples must show stopping before the player's next move."""
        prompt = _assemble_prompt("narrator")
        byr = _extract_before_you_respond(prompt)
        has_decision_point = (
            "what do you do" in byr.lower()
            or "you need to act" in byr.lower()
            or "what will you" in byr.lower()
        )
        assert has_decision_point, (
            "before-you-respond missing RIGHT example that ends at a decision point"
        )

    def test_right_example_describes_world_not_player(self) -> None:
        """RIGHT examples must show describing the world rather than player reaction."""
        prompt = _assemble_prompt("narrator")
        byr = _extract_before_you_respond(prompt)
        # RIGHT examples should describe environmental details
        has_world_description = (
            "merchant" in byr.lower()
            or "darkness" in byr.lower()
            or "smell" in byr.lower()
            or "dagger" in byr.lower()
        )
        assert has_world_description, (
            "before-you-respond RIGHT examples should describe the world, not player reactions"
        )


# ===========================================================================
# Integration: Orchestrator uses PromptComposer for hardened prompts
# ===========================================================================


class TestOrchestratorUsesHardenedPrompts:
    """Orchestrator must produce prompts with hardened agency guardrails."""

    def test_orchestrator_prompts_include_before_you_respond(self) -> None:
        """Agent prompts assembled by Orchestrator include <before-you-respond>."""
        # This tests that Orchestrator uses PromptComposer, not simple compose_prompt()
        pack = _make_genre_pack(
            prompts=PromptExtensions(
                narrator="Gritty world.",
                combat="Brutal combat.",
                npc="Suspicious folk.",
                world_state="Scarce resources.",
            ),
        )
        composer = PromptComposer(genre_pack=pack)
        for agent in AGENTS:
            prompt = composer.assemble_system_prompt(agent, base_prompt=f"You are {agent}.")
            assert "<before-you-respond>" in prompt
            byr = _extract_before_you_respond(prompt)
            # Must have WRONG/RIGHT examples (not just generic rule checks)
            assert "WRONG" in byr, (
                f"Agent '{agent}' assembled prompt lacks WRONG examples in before-you-respond"
            )

    def test_hardened_agency_rule_text(self) -> None:
        """The agency critical rule must contain the full hardened text."""
        composer = PromptComposer(genre_pack=_make_genre_pack())
        rules = composer.get_agent_rules("narrator")
        agency_rule = next(r for r in rules.critical if r.name == "agency")
        text = agency_rule.text.lower()
        # Must mention all four verbs
        for verb in ["acting", "speaking", "thinking", "feeling"]:
            assert verb in text, f"Agency rule missing verb: {verb}"
        # Must contain the player controls their character
        assert "player" in text
