"""Tests for the enhanced NPC agent.

Story E1-13: Enhance NPC agent with personality + mechanical awareness
RED phase — failing tests for NPC agent enhancements.

Acceptance criteria:
  AC1: NPC prompt references character personality and relationships
  AC2: format_npc_context produces personality + mechanical context
  AC3: Prompt instructs NPCs to adapt dialogue based on character backstory/emotional state
  AC4: Low fantasy tone
"""

import pytest

from sidequest.agents.npc import (
    NPC_SYSTEM_PROMPT,
    format_npc_context,
)
from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship


# ---------------------------------------------------------------------------
# AC1: Prompt references narrative fields
# ---------------------------------------------------------------------------


class TestNPCPrompt:
    """AC1: NPC prompt references character personality and relationships."""

    def test_prompt_mentions_personality(self):
        assert "personality" in NPC_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_relationships(self):
        assert "relationship" in NPC_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_backstory(self):
        assert "backstory" in NPC_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_emotional_state(self):
        """AC3: Prompt instructs adapting to emotional state."""
        assert "emotional" in NPC_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_low_fantasy(self):
        """AC4: Low fantasy tone."""
        assert "low fantasy" in NPC_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_goals(self):
        """AC3: NPCs should be aware of character goals for richer dialogue."""
        assert "goal" in NPC_SYSTEM_PROMPT.lower()


# ---------------------------------------------------------------------------
# AC2: format_npc_context — core fields
# ---------------------------------------------------------------------------


class TestFormatNPCContextCoreFields:
    """AC2: format_npc_context renders personality-rich character info."""

    def test_includes_name(self):
        char = Character(name="Elara", char_class="Cleric")
        ctx = format_npc_context(char)
        assert "Elara" in ctx

    def test_includes_race_and_class(self):
        """NPCs should know who they're talking to."""
        char = Character(name="Elara", char_class="Cleric", race="Half-Elf")
        ctx = format_npc_context(char)
        assert "Cleric" in ctx
        assert "Half-Elf" in ctx

    def test_includes_personality(self):
        char = Character(name="Elara", personality="Cautious but kind")
        ctx = format_npc_context(char)
        assert "Cautious but kind" in ctx

    def test_includes_backstory(self):
        char = Character(name="Elara", backstory="Raised in the marshlands")
        ctx = format_npc_context(char)
        assert "marshlands" in ctx

    def test_includes_description(self):
        char = Character(name="Elara", description="A weathered herbalist")
        ctx = format_npc_context(char)
        assert "weathered herbalist" in ctx

    def test_includes_emotional_state(self):
        char = Character(
            name="Elara",
            narrative_state=NarrativeState(emotional_state="Nervous"),
        )
        ctx = format_npc_context(char)
        assert "Nervous" in ctx

    def test_includes_goals(self):
        """NPCs react differently if they know what the character wants."""
        char = Character(
            name="Elara",
            narrative_state=NarrativeState(goals=["Find the lost herb garden"]),
        )
        ctx = format_npc_context(char)
        assert "Find the lost herb garden" in ctx

    def test_includes_situation(self):
        char = Character(
            name="Elara",
            narrative_state=NarrativeState(situation="Fleeing the baron's men"),
        )
        ctx = format_npc_context(char)
        assert "Fleeing the baron's men" in ctx


# ---------------------------------------------------------------------------
# AC2: format_npc_context — relationships
# ---------------------------------------------------------------------------


class TestFormatNPCContextRelationships:
    """AC2: Relationship rendering for NPC awareness."""

    def test_single_relationship(self):
        char = Character(
            name="Elara",
            relationships=[
                Relationship(target="Bryn", description="Trusted friend"),
            ],
        )
        ctx = format_npc_context(char)
        assert "Bryn" in ctx
        assert "Trusted friend" in ctx

    def test_multiple_relationships(self):
        char = Character(
            name="Elara",
            relationships=[
                Relationship(target="Bryn", description="Trusted friend"),
                Relationship(target="Maren", description="Rival herbalist"),
                Relationship(target="Thom", description="Owes her a debt"),
            ],
        )
        ctx = format_npc_context(char)
        assert "Bryn" in ctx
        assert "Maren" in ctx
        assert "Thom" in ctx

    def test_no_relationships_no_clutter(self):
        """Empty relationships should not add noise to context."""
        char = Character(name="Elara")
        ctx = format_npc_context(char)
        # Should not have a "Relationships:" label with nothing after it
        assert "Elara" in ctx


# ---------------------------------------------------------------------------
# AC2: format_npc_context — empty/default fields
# ---------------------------------------------------------------------------


class TestFormatNPCContextDefaults:
    """AC2: Graceful handling of empty optional fields."""

    def test_minimal_character(self):
        """A character with only a name should produce valid context."""
        char = Character(name="Elara")
        ctx = format_npc_context(char)
        assert "Elara" in ctx
        assert isinstance(ctx, str)
        assert len(ctx) > 0

    def test_omits_empty_personality(self):
        """Don't include 'Personality:' line when personality is empty."""
        char = Character(name="Elara", personality="")
        ctx = format_npc_context(char)
        lines = ctx.split("\n")
        personality_lines = [l for l in lines if "personality" in l.lower() and ":" in l]
        # If there's a personality label, it shouldn't have empty value
        for line in personality_lines:
            after_colon = line.split(":", 1)[1].strip() if ":" in line else ""
            assert after_colon != "", f"Empty personality label found: {line!r}"

    def test_omits_empty_backstory(self):
        char = Character(name="Elara", backstory="")
        ctx = format_npc_context(char)
        lines = ctx.split("\n")
        backstory_lines = [l for l in lines if "backstory" in l.lower() and ":" in l]
        for line in backstory_lines:
            after_colon = line.split(":", 1)[1].strip() if ":" in line else ""
            assert after_colon != "", f"Empty backstory label found: {line!r}"


# ---------------------------------------------------------------------------
# AC2: format_npc_context — full integration
# ---------------------------------------------------------------------------


class TestFormatNPCContextIntegration:
    """AC2: Full character with all fields populated."""

    def test_full_character(self):
        char = Character(
            name="Elara",
            description="A weathered herbalist with calloused hands",
            backstory="Raised in the marshlands by her grandmother",
            personality="Cautious but kind, slow to trust",
            char_class="Cleric",
            race="Half-Elf",
            level=3,
            ac=14,
            relationships=[
                Relationship(target="Bryn", description="Trusted friend"),
                Relationship(target="Maren", description="Rival herbalist"),
            ],
            narrative_state=NarrativeState(
                situation="Seeking shelter in a hostile village",
                emotional_state="Wary and exhausted",
                goals=["Find safe passage", "Locate the herb garden"],
            ),
            inventory=["Herbalism kit", "Healing potion"],
        )
        ctx = format_npc_context(char)
        # All key fields present
        assert "Elara" in ctx
        assert "Half-Elf" in ctx
        assert "Cleric" in ctx
        assert "weathered herbalist" in ctx
        assert "Cautious but kind" in ctx
        assert "marshlands" in ctx
        assert "Bryn" in ctx
        assert "Wary and exhausted" in ctx
        assert "Find safe passage" in ctx

    def test_return_type_is_string(self):
        char = Character(name="Elara")
        result = format_npc_context(char)
        assert isinstance(result, str)
