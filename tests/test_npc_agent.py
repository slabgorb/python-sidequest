"""Tests for the enhanced NPC agent.

Story E1-13: Enhance NPC agent with personality + mechanical awareness
TDD — tests for personality-driven NPC context and prompt content.

Acceptance criteria:
  AC1: NPC agent can evaluate personality traits when generating responses
  AC2: NPC agent integrates mechanical stats (HP, armor, skill modifiers) in dialogue
  AC3: Personality traits influence response style and tone
  AC4: NPC dialogue reflects current game state and relationships
  AC5: All changes covered by tests
"""

from sidequest.agents.npc import (
    NPC_SYSTEM_PROMPT,
    format_npc_context,
)
from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# AC1: NPC prompt references personality traits
# ---------------------------------------------------------------------------


class TestNpcPrompt:
    """AC1/AC3: NPC prompt is personality-aware and narrative-driven."""

    def test_prompt_mentions_personality(self):
        assert "personality" in NPC_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_backstory(self):
        assert "backstory" in NPC_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_relationships(self):
        assert "relationship" in NPC_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_emotional_state(self):
        assert "emotional" in NPC_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_low_fantasy(self):
        """Low fantasy tone consistent with other agents."""
        assert "low fantasy" in NPC_SYSTEM_PROMPT.lower()

    def test_prompt_instructs_personality_driven_tone(self):
        """AC3: Prompt instructs NPC to vary tone based on personality."""
        prompt_lower = NPC_SYSTEM_PROMPT.lower()
        # Should mention adapting voice/tone to personality traits
        assert "tone" in prompt_lower or "voice" in prompt_lower

    def test_prompt_instructs_mechanical_awareness(self):
        """AC2: Prompt instructs NPC to consider stats in dialogue."""
        prompt_lower = NPC_SYSTEM_PROMPT.lower()
        assert "hp" in prompt_lower or "hit point" in prompt_lower or "stat" in prompt_lower


# ---------------------------------------------------------------------------
# AC2: format_npc_context integrates mechanical stats
# ---------------------------------------------------------------------------


class TestFormatNpcContext:
    """AC2: format_npc_context renders NPC info with personality + stats."""

    def test_includes_name_and_class(self):
        npc = Character(name="Brin", char_class="Rogue", race="Halfling")
        ctx = format_npc_context(npc)
        assert "Brin" in ctx
        assert "Rogue" in ctx
        assert "Halfling" in ctx

    def test_includes_personality(self):
        """AC1: Personality traits appear in NPC context."""
        npc = Character(name="Brin", personality="Sly and opportunistic")
        ctx = format_npc_context(npc)
        assert "Sly and opportunistic" in ctx

    def test_includes_backstory(self):
        npc = Character(name="Brin", backstory="Former pickpocket turned fence")
        ctx = format_npc_context(npc)
        assert "pickpocket" in ctx

    def test_includes_hp(self):
        """AC2: HP visible in NPC context for wounded-NPC dialogue."""
        npc = Character(name="Brin", char_class="Rogue", hp=3, max_hp=8)
        ctx = format_npc_context(npc)
        assert "3" in ctx
        assert "8" in ctx

    def test_includes_ac(self):
        """AC2: AC visible for NPC threat assessment."""
        npc = Character(name="Brin", char_class="Rogue", ac=14)
        ctx = format_npc_context(npc)
        assert "14" in ctx

    def test_includes_inventory(self):
        """AC2: Inventory shown so NPC can reference their gear."""
        npc = Character(name="Brin", inventory=["Dagger", "Lockpicks"])
        ctx = format_npc_context(npc)
        assert "Dagger" in ctx
        assert "Lockpicks" in ctx

    def test_includes_description(self):
        npc = Character(name="Brin", description="A wiry halfling with darting eyes")
        ctx = format_npc_context(npc)
        assert "wiry halfling" in ctx

    def test_includes_emotional_state(self):
        """AC1: Emotional state affects NPC dialogue tone."""
        npc = Character(
            name="Brin",
            narrative_state=NarrativeState(emotional_state="Nervous"),
        )
        ctx = format_npc_context(npc)
        assert "Nervous" in ctx

    def test_includes_situation(self):
        npc = Character(
            name="Brin",
            narrative_state=NarrativeState(situation="Cornered in an alley"),
        )
        ctx = format_npc_context(npc)
        assert "Cornered in an alley" in ctx

    def test_includes_goals(self):
        npc = Character(
            name="Brin",
            narrative_state=NarrativeState(goals=["Escape the city guard"]),
        )
        ctx = format_npc_context(npc)
        assert "Escape the city guard" in ctx


# ---------------------------------------------------------------------------
# AC4: NPC dialogue reflects game state and relationships
# ---------------------------------------------------------------------------


class TestNpcRelationships:
    """AC4: NPC context includes relationship info for dialogue."""

    def test_includes_relationships(self):
        npc = Character(
            name="Brin",
            relationships=[
                Relationship(target="Elara", description="Owes her a favour"),
            ],
        )
        ctx = format_npc_context(npc)
        assert "Elara" in ctx
        assert "Owes her a favour" in ctx

    def test_multiple_relationships(self):
        npc = Character(
            name="Brin",
            relationships=[
                Relationship(target="Elara", description="Owes her a favour"),
                Relationship(target="Gorm", description="Terrified of the dwarf"),
            ],
        )
        ctx = format_npc_context(npc)
        assert "Elara" in ctx
        assert "Gorm" in ctx
        assert "Terrified of the dwarf" in ctx


class TestNpcGameStateAwareness:
    """AC4: NPC context incorporates game state."""

    def test_includes_game_location(self):
        """NPC should know where the scene is set."""
        npc = Character(name="Brin", char_class="Rogue")
        game_state = GameState(
            location="The Rusty Anchor tavern",
            time_of_day="midnight",
        )
        ctx = format_npc_context(npc, game_state=game_state)
        assert "Rusty Anchor" in ctx
        assert "midnight" in ctx

    def test_includes_game_time(self):
        npc = Character(name="Brin")
        game_state = GameState(time_of_day="dawn")
        ctx = format_npc_context(npc, game_state=game_state)
        assert "dawn" in ctx

    def test_works_without_game_state(self):
        """format_npc_context should not require game_state."""
        npc = Character(name="Brin")
        ctx = format_npc_context(npc)
        assert "Brin" in ctx


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestNpcContextEdgeCases:
    """Edge cases for format_npc_context."""

    def test_omits_empty_optional_fields(self):
        """Don't clutter NPC context with blank sections."""
        npc = Character(name="Brin")
        ctx = format_npc_context(npc)
        assert "Brin" in ctx
        # Should not show empty labels
        assert "Backstory:" not in ctx or "Backstory: \n" not in ctx

    def test_wounded_npc_hp_visible(self):
        """AC2: A wounded NPC's low HP should be visible for dialogue flavour."""
        npc = Character(name="Brin", char_class="Rogue", hp=1, max_hp=8)
        ctx = format_npc_context(npc)
        # HP info must be present so the NPC can act wounded
        assert "1" in ctx
        assert "8" in ctx

    def test_level_visible(self):
        """AC2: Level visible for power-level context."""
        npc = Character(name="Brin", char_class="Rogue", level=5)
        ctx = format_npc_context(npc)
        assert "5" in ctx
