"""Tests for the enhanced World State agent.

Story E1-14: Enhance World State agent with narrative awareness
TDD — tests for narrative-aware state tracking and prompt content.

Acceptance criteria:
  AC1: World State agent can evaluate narrative context when processing state changes
  AC2: World State agent integrates emotional/relational state (NPC attitudes, party mood)
  AC3: State updates reflect narrative consistency (location changes, quest progression)
  AC4: World State maintains a narrative log of all state changes with timestamps
  AC5: All changes covered by tests
"""

from sidequest.agents.world_state import (
    WORLD_STATE_SYSTEM_PROMPT,
    format_world_state_context,
)
from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# AC1: World State prompt references narrative context
# ---------------------------------------------------------------------------


class TestWorldStatePrompt:
    """AC1/AC2/AC3: World State prompt is narrative-aware."""

    def test_prompt_mentions_narrative(self):
        assert "narrative" in WORLD_STATE_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_emotional(self):
        """AC2: Prompt references emotional context."""
        assert "emotional" in WORLD_STATE_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_relationships(self):
        """AC2: Prompt references relationship context."""
        assert "relationship" in WORLD_STATE_SYSTEM_PROMPT.lower()

    def test_prompt_is_genre_agnostic(self):
        """Prompt defers tone to genre pack, not hardcoded."""
        assert "genre pack" in WORLD_STATE_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_consistency(self):
        """AC3: Prompt instructs maintaining narrative consistency."""
        assert "consisten" in WORLD_STATE_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_backstory(self):
        """AC1: Prompt considers character backstory."""
        assert "backstory" in WORLD_STATE_SYSTEM_PROMPT.lower()

    def test_prompt_mentions_personality(self):
        """AC1: Prompt considers character personality."""
        assert "personality" in WORLD_STATE_SYSTEM_PROMPT.lower()


# ---------------------------------------------------------------------------
# AC1/AC3: format_world_state_context renders game state with narrative data
# ---------------------------------------------------------------------------


class TestFormatWorldStateContext:
    """AC1/AC3: format_world_state_context renders game state for the agent."""

    def test_includes_location(self):
        state = GameState(location="The Rusty Anchor tavern")
        ctx = format_world_state_context(state)
        assert "Rusty Anchor" in ctx

    def test_includes_time_of_day(self):
        state = GameState(time_of_day="midnight")
        ctx = format_world_state_context(state)
        assert "midnight" in ctx

    def test_includes_quest_log(self):
        state = GameState(quest_log={"find_the_key": "in progress"})
        ctx = format_world_state_context(state)
        assert "find_the_key" in ctx
        assert "in progress" in ctx

    def test_includes_notes(self):
        state = GameState(notes=["The barkeep is hiding something"])
        ctx = format_world_state_context(state)
        assert "barkeep is hiding" in ctx

    def test_includes_character_names(self):
        state = GameState(
            characters=[
                Character(name="Elara", char_class="Cleric"),
                Character(name="Gorm", char_class="Fighter"),
            ]
        )
        ctx = format_world_state_context(state)
        assert "Elara" in ctx
        assert "Gorm" in ctx

    def test_includes_character_hp(self):
        """AC3: Character mechanical state visible for consistency."""
        state = GameState(
            characters=[Character(name="Elara", char_class="Cleric", hp=5, max_hp=8)]
        )
        ctx = format_world_state_context(state)
        assert "5" in ctx
        assert "8" in ctx

    def test_includes_character_inventory(self):
        state = GameState(
            characters=[Character(name="Elara", inventory=["Healing herbs", "Staff"])]
        )
        ctx = format_world_state_context(state)
        assert "Healing herbs" in ctx
        assert "Staff" in ctx


# ---------------------------------------------------------------------------
# AC2: Emotional/relational state in context
# ---------------------------------------------------------------------------


class TestWorldStateEmotionalContext:
    """AC2: World State context includes emotional and relational data."""

    def test_includes_character_emotional_state(self):
        state = GameState(
            characters=[
                Character(
                    name="Elara",
                    narrative_state=NarrativeState(emotional_state="Grieving"),
                )
            ]
        )
        ctx = format_world_state_context(state)
        assert "Grieving" in ctx

    def test_includes_character_relationships(self):
        state = GameState(
            characters=[
                Character(
                    name="Elara",
                    relationships=[
                        Relationship(target="Gorm", description="Trusted ally"),
                    ],
                )
            ]
        )
        ctx = format_world_state_context(state)
        assert "Gorm" in ctx
        assert "Trusted ally" in ctx

    def test_includes_character_goals(self):
        state = GameState(
            characters=[
                Character(
                    name="Elara",
                    narrative_state=NarrativeState(
                        goals=["Find a cure for the plague"]
                    ),
                )
            ]
        )
        ctx = format_world_state_context(state)
        assert "Find a cure" in ctx

    def test_includes_character_situation(self):
        state = GameState(
            characters=[
                Character(
                    name="Elara",
                    narrative_state=NarrativeState(situation="Trapped in the ruins"),
                )
            ]
        )
        ctx = format_world_state_context(state)
        assert "Trapped in the ruins" in ctx


# ---------------------------------------------------------------------------
# AC4: Narrative log with timestamps
# ---------------------------------------------------------------------------


class TestWorldStateNarrativeLog:
    """AC4: World State maintains a narrative log of state changes."""

    def test_narrative_log_field_exists(self):
        """GameState should have a narrative_log field."""
        state = GameState()
        assert hasattr(state, "narrative_log")

    def test_narrative_log_defaults_empty(self):
        state = GameState()
        assert state.narrative_log == []

    def test_narrative_log_entry_has_timestamp(self):
        """Each log entry should have a timestamp."""
        state = GameState(
            narrative_log=[
                {
                    "timestamp": "2026-03-15T12:00:00Z",
                    "description": "Party arrived at tavern",
                }
            ]
        )
        assert len(state.narrative_log) == 1
        assert state.narrative_log[0].timestamp is not None

    def test_narrative_log_entry_has_description(self):
        state = GameState(
            narrative_log=[
                {
                    "timestamp": "2026-03-15T12:00:00Z",
                    "description": "Party arrived at tavern",
                }
            ]
        )
        assert state.narrative_log[0].description is not None
        assert "tavern" in state.narrative_log[0].description

    def test_narrative_log_in_context(self):
        """AC4: Narrative log should appear in world state context."""
        state = GameState(
            narrative_log=[
                {
                    "timestamp": "2026-03-15T12:00:00Z",
                    "description": "Party arrived at the tavern",
                },
                {
                    "timestamp": "2026-03-15T12:05:00Z",
                    "description": "Barkeep revealed secret passage",
                },
            ]
        )
        ctx = format_world_state_context(state)
        assert "arrived at the tavern" in ctx
        assert "secret passage" in ctx

    def test_apply_patch_adds_narrative_log_entry(self):
        """AC4: apply_patch should append to narrative_log when provided."""
        state = GameState()
        state.apply_patch(
            {
                "location": "The dungeon",
                "narrative_log_entry": {
                    "timestamp": "2026-03-15T12:10:00Z",
                    "description": "Party descended into the dungeon",
                },
            }
        )
        assert len(state.narrative_log) == 1
        assert "dungeon" in state.narrative_log[0].description


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestWorldStateContextEdgeCases:
    """Edge cases for format_world_state_context."""

    def test_empty_state(self):
        """Should handle a default GameState without errors."""
        state = GameState()
        ctx = format_world_state_context(state)
        assert isinstance(ctx, str)
        assert len(ctx) > 0

    def test_no_characters(self):
        """Should work with no characters in state."""
        state = GameState(location="Wilderness", characters=[])
        ctx = format_world_state_context(state)
        assert "Wilderness" in ctx

    def test_empty_quest_log(self):
        """Should not show quest section when log is empty."""
        state = GameState(quest_log={})
        ctx = format_world_state_context(state)
        assert "Quest" not in ctx or "Quests:" not in ctx

    def test_multiple_characters(self):
        state = GameState(
            characters=[
                Character(name="Elara", char_class="Cleric"),
                Character(name="Gorm", char_class="Fighter"),
                Character(name="Pip", char_class="Rogue"),
            ]
        )
        ctx = format_world_state_context(state)
        assert "Elara" in ctx
        assert "Gorm" in ctx
        assert "Pip" in ctx
