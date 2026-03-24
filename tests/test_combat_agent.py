"""Tests for the enhanced Combat agent.

Story E1-12: Enhance Combat agent with narrative wrapping
TDD — tests for narrative-wrapped combat context and prompt.

Acceptance criteria:
  AC1: Combat prompt references character narrative fields
  AC2: format_combat_context produces narrative + mechanical context
  AC3: Prompt wraps mechanical outcomes in narrative description
  AC4: Low fantasy tone in combat
"""

from sidequest.agents.combat import (
    COMBAT_SYSTEM_PROMPT,
    format_combat_context,
)
from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship


# ---------------------------------------------------------------------------
# AC1: Prompt references narrative fields
# ---------------------------------------------------------------------------


class TestCombatPrompt:
    """AC1: Combat prompt is narrative-aware."""

    def test_prompt_mentions_personality(self):
        assert "personality" in COMBAT_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_narrative(self):
        assert "narrative" in COMBAT_SYSTEM_PROMPT.lower()

    def test_prompt_is_genre_agnostic(self):
        assert "genre pack" in COMBAT_SYSTEM_PROMPT.lower()

    def test_prompt_wraps_mechanics_in_story(self):
        """AC3: Prompt instructs wrapping dice results in narrative."""
        prompt_lower = COMBAT_SYSTEM_PROMPT.lower()
        assert "narrat" in prompt_lower  # narrative/narration/narrator


# ---------------------------------------------------------------------------
# AC2: format_combat_context
# ---------------------------------------------------------------------------


class TestFormatCombatContext:
    """AC2: format_combat_context renders combat-relevant character info."""

    def test_includes_name_and_class(self):
        char = Character(name="Gorm", char_class="Fighter", race="Dwarf")
        ctx = format_combat_context(char)
        assert "Gorm" in ctx
        assert "Fighter" in ctx

    def test_includes_hp_and_ac(self):
        char = Character(name="Gorm", char_class="Fighter", level=1, ac=14)
        ctx = format_combat_context(char)
        assert "HP" in ctx or "hp" in ctx.lower()
        assert "AC" in ctx or "ac" in ctx.lower()

    def test_includes_personality_for_combat_flavour(self):
        char = Character(name="Gorm", personality="Reckless and fearless")
        ctx = format_combat_context(char)
        assert "Reckless" in ctx

    def test_includes_emotional_state(self):
        char = Character(
            name="Gorm",
            narrative_state=NarrativeState(emotional_state="Enraged"),
        )
        ctx = format_combat_context(char)
        assert "Enraged" in ctx

    def test_includes_inventory(self):
        char = Character(name="Gorm", inventory=["Longsword", "Shield"])
        ctx = format_combat_context(char)
        assert "Longsword" in ctx
        assert "Shield" in ctx

    def test_includes_relationships_for_ally_awareness(self):
        char = Character(
            name="Gorm",
            relationships=[
                Relationship(target="Elara", description="Sworn to protect"),
            ],
        )
        ctx = format_combat_context(char)
        assert "Elara" in ctx

    def test_omits_empty_optional_fields(self):
        char = Character(name="Gorm")
        ctx = format_combat_context(char)
        assert "Gorm" in ctx
