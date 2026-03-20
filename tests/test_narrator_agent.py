"""Tests for the enhanced Narrator agent.

Story E1-11: Enhance Narrator agent with narrative-first style
TDD — tests for narrative context formatting and prompt content.

Acceptance criteria:
  AC1: Narrator prompt references character narrative fields
  AC2: format_character_context produces narrative-rich context
  AC3: Low fantasy tone in prompt guidelines
  AC4: Prompt instructs narrator to use backstory/personality/relationships
"""

from sidequest.agents.narrator import (
    NARRATOR_SYSTEM_PROMPT,
    format_character_context,
)
from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship


# ---------------------------------------------------------------------------
# AC1: Prompt references narrative fields
# ---------------------------------------------------------------------------


class TestNarratorPrompt:
    """AC1: Narrator prompt is narrative-aware."""

    def test_prompt_mentions_backstory(self):
        assert "backstory" in NARRATOR_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_personality(self):
        assert "personality" in NARRATOR_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_relationships(self):
        assert "relationship" in NARRATOR_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_emotional_state(self):
        assert "emotional" in NARRATOR_SYSTEM_PROMPT.lower()

    def test_prompt_is_genre_agnostic(self):
        """AC3: Prompt defers tone to genre pack, not hardcoded."""
        assert "genre pack" in NARRATOR_SYSTEM_PROMPT.lower()


# ---------------------------------------------------------------------------
# AC2: format_character_context
# ---------------------------------------------------------------------------


class TestFormatCharacterContext:
    """AC2: format_character_context renders narrative-rich summaries."""

    def test_includes_name_and_class(self):
        char = Character(name="Elara", char_class="Cleric", race="Half-Elf")
        ctx = format_character_context(char)
        assert "Elara" in ctx
        assert "Cleric" in ctx
        assert "Half-Elf" in ctx

    def test_includes_description(self):
        char = Character(name="Elara", description="A weathered herbalist")
        ctx = format_character_context(char)
        assert "weathered herbalist" in ctx

    def test_includes_personality(self):
        char = Character(name="Elara", personality="Cautious but kind")
        ctx = format_character_context(char)
        assert "Cautious but kind" in ctx

    def test_includes_backstory(self):
        char = Character(name="Elara", backstory="Raised in the marshlands")
        ctx = format_character_context(char)
        assert "marshlands" in ctx

    def test_includes_relationships(self):
        char = Character(
            name="Elara",
            relationships=[
                Relationship(target="Bryn", description="Trusted friend"),
            ],
        )
        ctx = format_character_context(char)
        assert "Bryn" in ctx
        assert "Trusted friend" in ctx

    def test_includes_narrative_state(self):
        char = Character(
            name="Elara",
            narrative_state=NarrativeState(
                situation="Hiding in ruins",
                emotional_state="Anxious",
                goals=["Escape the baron's men"],
            ),
        )
        ctx = format_character_context(char)
        assert "Hiding in ruins" in ctx
        assert "Anxious" in ctx
        assert "Escape the baron's men" in ctx

    def test_omits_empty_optional_fields(self):
        """Don't clutter context with blank fields."""
        char = Character(name="Elara")
        ctx = format_character_context(char)
        assert "Elara" in ctx
        # Should not have empty labels cluttering the output
        assert "Backstory:" not in ctx or "Backstory: \n" not in ctx

    def test_includes_mechanical_stats(self):
        char = Character(
            name="Elara", char_class="Cleric", level=3, hp=24, max_hp=24, ac=14
        )
        ctx = format_character_context(char)
        assert "HP" in ctx or "hp" in ctx.lower()
        assert "AC" in ctx or "ac" in ctx.lower()

    def test_multiple_characters(self):
        """format_character_context should work per-character (called in a loop)."""
        chars = [
            Character(name="Elara", char_class="Cleric"),
            Character(name="Gorm", char_class="Fighter"),
        ]
        contexts = [format_character_context(c) for c in chars]
        assert "Elara" in contexts[0]
        assert "Gorm" in contexts[1]
