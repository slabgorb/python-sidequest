"""Tests for 41-5: Player agency boundaries — narrator must not act for players.

TDD RED — tests should fail until the [Agency Rules] section in
NARRATOR_SYSTEM_PROMPT is strengthened.

This story focuses on hardening the NARRATOR_SYSTEM_PROMPT itself (not the
PromptComposer layer tested in story 19-33). The [Agency Rules] section must
be explicit enough that the LLM cannot rationalize indirect agency violations.

Acceptance criteria:
  AC1: Narrator must never describe actions the player character performs
       without explicit player input
  AC2: Implementation guided by SOUL.md's Agency principle
  AC3: Narrator can still describe world state and NPC actions
  AC4: [Agency Rules] section strengthened against indirect violations
"""

from __future__ import annotations

import re

from sidequest.agents.narrator import NARRATOR_SYSTEM_PROMPT


# ===========================================================================
# AC1: Narrator enforces player agency boundaries
# ===========================================================================


class TestAgencyRulesExplicitBoundaries:
    """[Agency Rules] must explicitly forbid describing PC actions."""

    def test_forbids_describing_player_actions(self):
        """Must explicitly state that the narrator cannot describe player actions."""
        rules = _extract_agency_rules()
        assert "action" in rules.lower(), (
            "[Agency Rules] must mention 'action' in its prohibitions"
        )

    def test_forbids_describing_player_thoughts(self):
        """Must forbid narrating what the player thinks."""
        rules = _extract_agency_rules()
        assert "thought" in rules.lower() or "think" in rules.lower(), (
            "[Agency Rules] must forbid narrating player thoughts"
        )

    def test_forbids_describing_player_feelings(self):
        """Must forbid narrating what the player feels."""
        rules = _extract_agency_rules()
        assert "feel" in rules.lower(), (
            "[Agency Rules] must forbid narrating player feelings"
        )

    def test_forbids_speaking_for_player(self):
        """Must forbid the narrator from generating player dialogue."""
        rules = _extract_agency_rules()
        assert "speak" in rules.lower() or "say" in rules.lower() or "dialogue" in rules.lower(), (
            "[Agency Rules] must forbid generating player dialogue"
        )


# ===========================================================================
# AC2: SOUL.md Agency principle reflected in prompt
# ===========================================================================


class TestSoulMdAgencyPrinciple:
    """The prompt must reflect SOUL.md's core Agency statement."""

    def test_prompt_contains_agency_principle_text(self):
        """The SOUL.md principle must appear in the prompt."""
        # SOUL.md: "The player controls their character — actions, thoughts, feelings."
        assert "player controls" in NARRATOR_SYSTEM_PROMPT.lower() or \
               "player control" in NARRATOR_SYSTEM_PROMPT.lower(), (
            "NARRATOR_SYSTEM_PROMPT must contain the SOUL.md agency principle"
        )

    def test_prompt_contains_describe_world_not_response(self):
        """The SOUL.md instruction to describe world, not player response, must appear."""
        # SOUL.md: "Describe the world, not the player's response to it."
        assert "describe the world" in NARRATOR_SYSTEM_PROMPT.lower() or \
               "world, not" in NARRATOR_SYSTEM_PROMPT.lower(), (
            "NARRATOR_SYSTEM_PROMPT must instruct to describe world, not player response"
        )


# ===========================================================================
# AC3: Narrator can still describe world and NPC actions
# ===========================================================================


class TestWorldAndNpcFreedom:
    """[Agency Rules] must preserve narrator freedom for world/NPC descriptions."""

    def test_agency_rules_scope_limited_to_player_character(self):
        """Agency restrictions must be scoped to the player character, not NPCs."""
        rules = _extract_agency_rules()
        # Must mention "player" to scope the restriction
        assert "player" in rules.lower(), (
            "[Agency Rules] must scope restrictions to 'player' character"
        )

    def test_narrator_role_includes_describing_environments(self):
        """The narrator role section must include describing environments."""
        assert "environment" in NARRATOR_SYSTEM_PROMPT.lower() or \
               "scenery" in NARRATOR_SYSTEM_PROMPT.lower() or \
               "atmosphere" in NARRATOR_SYSTEM_PROMPT.lower(), (
            "Narrator role must include describing environments/scenery/atmosphere"
        )

    def test_narrator_role_includes_npc_freedom(self):
        """The prompt must not restrict NPC actions — only player character."""
        # The [Agency Rules] should NOT prohibit NPC agency
        rules = _extract_agency_rules()
        # Verify the rules specifically target the "player" not "characters" generically
        has_player_scope = "player character" in rules.lower() or \
                          "player's character" in rules.lower() or \
                          "the player" in rules.lower()
        assert has_player_scope, (
            "[Agency Rules] must scope to 'player character', not all characters"
        )


# ===========================================================================
# AC4: Strengthened against indirect violations
# ===========================================================================


class TestIndirectViolationPrevention:
    """[Agency Rules] must block indirect agency violations."""

    def test_blocks_compelled_pattern(self):
        """Must address 'You feel compelled to...' as an indirect violation."""
        rules = _extract_agency_rules()
        has_compulsion_guidance = (
            "compel" in rules.lower() or
            "indirect" in rules.lower() or
            "imply" in rules.lower() or
            "suggest" in rules.lower()
        )
        assert has_compulsion_guidance, (
            "[Agency Rules] must address indirect agency violations "
            "(compelled, implied, suggested actions)"
        )

    def test_blocks_involuntary_action_pattern(self):
        """Must address involuntary actions like 'Your hand reaches for...'"""
        rules = _extract_agency_rules()
        has_involuntary_guidance = (
            "involuntary" in rules.lower() or
            "your hand" in rules.lower() or
            "your body" in rules.lower() or
            "reflexive" in rules.lower() or
            "physical response" in rules.lower()
        )
        assert has_involuntary_guidance, (
            "[Agency Rules] must address involuntary/reflexive player actions"
        )

    def test_provides_correct_alternative(self):
        """Must show how to rewrite violations — describe world, not player response."""
        rules = _extract_agency_rules()
        has_alternative = (
            "instead" in rules.lower() or
            "describe the world" in rules.lower() or
            "what do you do" in rules.lower() or
            "present" in rules.lower()
        )
        assert has_alternative, (
            "[Agency Rules] must provide guidance on correct alternatives"
        )

    def test_agency_rules_section_is_substantial(self):
        """[Agency Rules] must have at least 5 distinct rules/guidelines."""
        rules = _extract_agency_rules()
        # Count bullet points (lines starting with -)
        bullet_lines = [line.strip() for line in rules.split("\n")
                       if line.strip().startswith("-")]
        assert len(bullet_lines) >= 7, (
            f"[Agency Rules] has only {len(bullet_lines)} bullet points — "
            f"needs at least 7 for comprehensive coverage"
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _extract_agency_rules() -> str:
    """Extract the [Agency Rules] section from NARRATOR_SYSTEM_PROMPT."""
    match = re.search(
        r"\[Agency Rules\](.*?)(?:\[|\Z)",
        NARRATOR_SYSTEM_PROMPT,
        re.DOTALL,
    )
    assert match, "No [Agency Rules] section found in NARRATOR_SYSTEM_PROMPT"
    return match.group(1)
