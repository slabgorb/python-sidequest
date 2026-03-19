"""Tests for agency and self-check rules in all agent prompt sections.

Story 19-10: Add agency rules to all agent prompts.

Verifies that every agent section in prompts.yaml contains the
<rule name="agency"> and <rule name="self-check"> XML blocks.
"""

from pathlib import Path

import yaml
import pytest

PROMPTS_PATH = Path(__file__).parent.parent / "genre_packs" / "low_fantasy" / "prompts.yaml"

AGENT_SECTIONS = ["narrator", "combat", "npc", "world_state"]


@pytest.fixture(scope="module")
def prompts():
    with open(PROMPTS_PATH) as f:
        return yaml.safe_load(f)


class TestAgencyRulesPresent:
    """All four agent prompt sections must contain agency and self-check rules."""

    @pytest.mark.parametrize("agent", AGENT_SECTIONS)
    def test_agency_rule_present(self, prompts, agent):
        text = prompts[agent]
        assert '<rule name="agency">' in text, (
            f"{agent} prompt is missing <rule name=\"agency\">"
        )

    @pytest.mark.parametrize("agent", AGENT_SECTIONS)
    def test_self_check_rule_present(self, prompts, agent):
        text = prompts[agent]
        assert '<rule name="self-check">' in text, (
            f"{agent} prompt is missing <rule name=\"self-check\">"
        )

    @pytest.mark.parametrize("agent", AGENT_SECTIONS)
    def test_rules_wrapper_present(self, prompts, agent):
        text = prompts[agent]
        assert "<rules>" in text and "</rules>" in text, (
            f"{agent} prompt is missing <rules> wrapper"
        )

    @pytest.mark.parametrize("agent", AGENT_SECTIONS)
    def test_agency_rule_content(self, prompts, agent):
        """Agency rule contains the key directive about player character."""
        text = prompts[agent]
        assert "NEVER write the player character acting" in text
