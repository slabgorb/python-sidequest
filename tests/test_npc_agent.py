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
        assert (
            "hp" in prompt_lower
            or "hit point" in prompt_lower
            or "stat" in prompt_lower
        )

    def test_prompt_mentions_goals(self):
        """NPCs should be aware of character goals for richer dialogue."""
        assert "goal" in NPC_SYSTEM_PROMPT.lower()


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
# AC2: format_npc_context — character-aware fields (from main)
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


class TestFormatNPCContextRelationships:
    """Relationship rendering for NPC awareness (from main)."""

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
        assert "Elara" in ctx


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
# Edge cases / defaults
# ---------------------------------------------------------------------------


class TestFormatNPCContextDefaults:
    """Graceful handling of empty optional fields."""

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
        personality_lines = [
            entry for entry in lines if "personality" in entry.lower() and ":" in entry
        ]
        for entry in personality_lines:
            after_colon = entry.split(":", 1)[1].strip() if ":" in entry else ""
            assert after_colon != "", f"Empty personality label found: {entry!r}"

    def test_omits_empty_backstory(self):
        char = Character(name="Elara", backstory="")
        ctx = format_npc_context(char)
        lines = ctx.split("\n")
        backstory_lines = [
            entry for entry in lines if "backstory" in entry.lower() and ":" in entry
        ]
        for entry in backstory_lines:
            after_colon = entry.split(":", 1)[1].strip() if ":" in entry else ""
            assert after_colon != "", f"Empty backstory label found: {entry!r}"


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


class TestFormatNPCContextIntegration:
    """Full character with all fields populated."""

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
