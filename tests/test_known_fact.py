"""Tests for KnownFact model — play-derived knowledge accumulation.

Story 62-5: KnownFact model
TDD RED phase — all tests should FAIL until implementation is complete.

Acceptance criteria:
  AC1: KnownFact model with fact, source, session_acquired, category fields
  AC2: Character gains known_facts: list[KnownFact] field
  AC3: WorldStatePatch accepts character_knowledge field
  AC4: apply_patch() appends KnownFact entries to correct character
  AC5: Duplicate facts not re-added (same fact text for same character)
  AC6: World state agent prompt includes CHARACTER KNOWLEDGE instruction
  AC7: Character serialization includes known_facts (save/load round-trip)
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sidequest.game.character import Character


# ---------------------------------------------------------------------------
# AC1: KnownFact model with fact, source, session_acquired, category fields
# ---------------------------------------------------------------------------


class TestKnownFactModel:
    """AC1: KnownFact model exists with the required fields."""

    def test_known_fact_importable(self):
        """KnownFact should be importable from game.character."""
        from sidequest.game.character import KnownFact

        assert KnownFact is not None

    def test_known_fact_requires_fact_field(self):
        """KnownFact must have a required 'fact' field."""
        from sidequest.game.character import KnownFact

        with pytest.raises(Exception):
            KnownFact(source="Overheard at the market")  # type: ignore[call-arg]

    def test_known_fact_requires_source_field(self):
        """KnownFact must have a required 'source' field."""
        from sidequest.game.character import KnownFact

        with pytest.raises(Exception):
            KnownFact(fact="The Syndicate moves crates at night")  # type: ignore[call-arg]

    def test_known_fact_basic_construction(self):
        """KnownFact with fact and source should construct successfully."""
        from sidequest.game.character import KnownFact

        kf = KnownFact(
            fact="The Syndicate moves crates at night",
            source="Overheard at the market",
        )
        assert kf.fact == "The Syndicate moves crates at night"
        assert kf.source == "Overheard at the market"

    def test_known_fact_session_acquired_defaults_none(self):
        """session_acquired should default to None."""
        from sidequest.game.character import KnownFact

        kf = KnownFact(
            fact="The bridge is guarded",
            source="Observed from hilltop",
        )
        assert kf.session_acquired is None

    def test_known_fact_session_acquired_accepts_int(self):
        """session_acquired should accept an integer session number."""
        from sidequest.game.character import KnownFact

        kf = KnownFact(
            fact="The bridge is guarded",
            source="Observed from hilltop",
            session_acquired=3,
        )
        assert kf.session_acquired == 3

    def test_known_fact_category_defaults_observation(self):
        """category should default to 'observation'."""
        from sidequest.game.character import KnownFact

        kf = KnownFact(
            fact="Guards patrol at dusk",
            source="Watched from rooftop",
        )
        assert kf.category == "observation"

    def test_known_fact_category_accepts_valid_values(self):
        """category should accept all defined category values."""
        from sidequest.game.character import KnownFact

        valid_categories = ["observation", "secret", "lore", "relationship", "ability_tell"]
        for cat in valid_categories:
            kf = KnownFact(
                fact=f"Test fact for {cat}",
                source="Test source",
                category=cat,
            )
            assert kf.category == cat

    def test_known_fact_serialization(self):
        """KnownFact should serialize to dict with all fields."""
        from sidequest.game.character import KnownFact

        kf = KnownFact(
            fact="The Syndicate moves crates at night",
            source="Overheard at the market",
            session_acquired=2,
            category="secret",
        )
        data = kf.model_dump()
        assert data["fact"] == "The Syndicate moves crates at night"
        assert data["source"] == "Overheard at the market"
        assert data["session_acquired"] == 2
        assert data["category"] == "secret"

    def test_known_fact_from_dict(self):
        """KnownFact should deserialize from dict."""
        from sidequest.game.character import KnownFact

        data = {
            "fact": "The innkeeper is a spy",
            "source": "NPC confession",
            "session_acquired": 1,
            "category": "secret",
        }
        kf = KnownFact(**data)
        assert kf.fact == "The innkeeper is a spy"
        assert kf.category == "secret"


# ---------------------------------------------------------------------------
# AC2: Character gains known_facts: list[KnownFact] field
# ---------------------------------------------------------------------------


class TestCharacterKnownFacts:
    """AC2: Character has a known_facts field."""

    def test_character_has_known_facts_field(self):
        """Character should have a known_facts attribute."""
        char = Character(name="Kael")
        assert hasattr(char, "known_facts")

    def test_character_known_facts_defaults_empty(self):
        """known_facts should default to an empty list."""
        char = Character(name="Kael")
        assert char.known_facts == []

    def test_character_known_facts_accepts_known_fact_list(self):
        """known_facts should accept a list of KnownFact objects."""
        from sidequest.game.character import KnownFact

        facts = [
            KnownFact(fact="The bridge is guarded", source="Observed"),
            KnownFact(fact="The well is poisoned", source="NPC told us"),
        ]
        char = Character(name="Kael", known_facts=facts)
        assert len(char.known_facts) == 2
        assert char.known_facts[0].fact == "The bridge is guarded"
        assert char.known_facts[1].fact == "The well is poisoned"


# ---------------------------------------------------------------------------
# AC3: WorldStatePatch accepts character_knowledge field
# ---------------------------------------------------------------------------


class TestWorldStatePatchCharacterKnowledge:
    """AC3: WorldStatePatch has character_knowledge field."""

    def test_patch_accepts_character_knowledge(self):
        """WorldStatePatch should accept a character_knowledge field."""
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(
            character_knowledge=[
                {
                    "character": "Kael",
                    "fact": "The Syndicate moves crates at night",
                    "source": "Observed in market",
                }
            ]
        )
        assert patch.character_knowledge is not None
        assert len(patch.character_knowledge) == 1
        assert patch.character_knowledge[0]["character"] == "Kael"

    def test_patch_character_knowledge_defaults_none(self):
        """character_knowledge should default to None when not provided."""
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(location="Town Square")
        assert patch.character_knowledge is None

    def test_patch_character_knowledge_with_category(self):
        """character_knowledge entries should support category field."""
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(
            character_knowledge=[
                {
                    "character": "Kael",
                    "fact": "The innkeeper is a spy",
                    "source": "Overheard whisper",
                    "category": "secret",
                }
            ]
        )
        assert patch.character_knowledge[0]["category"] == "secret"

    def test_patch_character_knowledge_multiple_characters(self):
        """character_knowledge should support entries for different characters."""
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(
            character_knowledge=[
                {"character": "Kael", "fact": "Fact A", "source": "Source A"},
                {"character": "Elara", "fact": "Fact B", "source": "Source B"},
            ]
        )
        assert len(patch.character_knowledge) == 2


# ---------------------------------------------------------------------------
# AC4: apply_patch() appends KnownFact entries to correct character
# ---------------------------------------------------------------------------


class TestApplyPatchCharacterKnowledge:
    """AC4: apply_patch handles character_knowledge by adding KnownFact entries."""

    def _make_state(self) -> "GameState":
        from sidequest.game.state import GameState

        return GameState(
            characters=[
                Character(name="Kael", char_class="Scout", race="Human", hp=10, max_hp=10),
                Character(name="Elara", char_class="Wizard", race="Elf", hp=6, max_hp=6),
            ]
        )

    def test_apply_patch_adds_known_fact_to_character(self):
        """Patch with character_knowledge should add a KnownFact to the named character."""
        state = self._make_state()
        state.apply_patch({
            "character_knowledge": [
                {
                    "character": "Kael",
                    "fact": "The Syndicate moves crates at night",
                    "source": "Observed in market",
                }
            ]
        })
        assert len(state.characters[0].known_facts) == 1
        assert state.characters[0].known_facts[0].fact == "The Syndicate moves crates at night"
        assert state.characters[0].known_facts[0].source == "Observed in market"

    def test_apply_patch_targets_correct_character(self):
        """Knowledge should be added to the named character, not others."""
        state = self._make_state()
        state.apply_patch({
            "character_knowledge": [
                {
                    "character": "Elara",
                    "fact": "The spell requires moonlight",
                    "source": "Read in ancient tome",
                }
            ]
        })
        # Kael should have no facts
        assert len(state.characters[0].known_facts) == 0
        # Elara should have the fact
        assert len(state.characters[1].known_facts) == 1
        assert state.characters[1].known_facts[0].fact == "The spell requires moonlight"

    def test_apply_patch_multiple_facts_one_character(self):
        """Multiple facts for the same character should all be added."""
        state = self._make_state()
        state.apply_patch({
            "character_knowledge": [
                {"character": "Kael", "fact": "Fact one", "source": "Source one"},
                {"character": "Kael", "fact": "Fact two", "source": "Source two"},
            ]
        })
        assert len(state.characters[0].known_facts) == 2

    def test_apply_patch_multiple_facts_different_characters(self):
        """Facts for different characters should go to the right character."""
        state = self._make_state()
        state.apply_patch({
            "character_knowledge": [
                {"character": "Kael", "fact": "Kael fact", "source": "Source"},
                {"character": "Elara", "fact": "Elara fact", "source": "Source"},
            ]
        })
        assert len(state.characters[0].known_facts) == 1
        assert state.characters[0].known_facts[0].fact == "Kael fact"
        assert len(state.characters[1].known_facts) == 1
        assert state.characters[1].known_facts[0].fact == "Elara fact"

    def test_apply_patch_unknown_character_ignored(self):
        """Knowledge for a character not in the game should be silently ignored."""
        state = self._make_state()
        state.apply_patch({
            "character_knowledge": [
                {"character": "Zyx", "fact": "Unknown char fact", "source": "Source"},
            ]
        })
        # No character should have gained facts
        assert all(len(c.known_facts) == 0 for c in state.characters)

    def test_apply_patch_preserves_category(self):
        """Category from the patch should be preserved on the KnownFact."""
        state = self._make_state()
        state.apply_patch({
            "character_knowledge": [
                {
                    "character": "Kael",
                    "fact": "Secret passage behind waterfall",
                    "source": "Explored cave",
                    "category": "secret",
                }
            ]
        })
        assert state.characters[0].known_facts[0].category == "secret"

    def test_apply_patch_category_defaults_observation(self):
        """When category is omitted from patch, KnownFact should default to 'observation'."""
        state = self._make_state()
        state.apply_patch({
            "character_knowledge": [
                {
                    "character": "Kael",
                    "fact": "The guards change shift at noon",
                    "source": "Watched from rooftop",
                }
            ]
        })
        assert state.characters[0].known_facts[0].category == "observation"

    def test_apply_patch_character_knowledge_in_known_keys(self):
        """character_knowledge should be in the _known_keys set (not logged as ignored)."""
        from sidequest.game.state import GameState

        state = self._make_state()
        # If character_knowledge is not in _known_keys, it will be in the ignored list
        # We verify by checking that the fact was actually applied
        state.apply_patch({
            "character_knowledge": [
                {"character": "Kael", "fact": "Test", "source": "Test"},
            ]
        })
        assert len(state.characters[0].known_facts) == 1


# ---------------------------------------------------------------------------
# AC5: Duplicate facts not re-added (same fact text for same character)
# ---------------------------------------------------------------------------


class TestDuplicateFactDetection:
    """AC5: Duplicate facts should not be re-added to the same character."""

    def _make_state_with_fact(self):
        from sidequest.game.character import KnownFact
        from sidequest.game.state import GameState

        kf = KnownFact(
            fact="The Syndicate moves crates at night",
            source="Observed in market",
        )
        return GameState(
            characters=[
                Character(
                    name="Kael", char_class="Scout", race="Human",
                    hp=10, max_hp=10, known_facts=[kf],
                ),
            ]
        )

    def test_duplicate_fact_not_readded(self):
        """Applying the same fact text again should not create a duplicate."""
        state = self._make_state_with_fact()
        assert len(state.characters[0].known_facts) == 1

        state.apply_patch({
            "character_knowledge": [
                {
                    "character": "Kael",
                    "fact": "The Syndicate moves crates at night",
                    "source": "Saw it again",
                }
            ]
        })
        # Should still be 1, not 2
        assert len(state.characters[0].known_facts) == 1

    def test_different_fact_text_is_added(self):
        """A fact with different text should be added even if source matches."""
        state = self._make_state_with_fact()
        state.apply_patch({
            "character_knowledge": [
                {
                    "character": "Kael",
                    "fact": "The Syndicate has a hideout in the sewers",
                    "source": "Observed in market",
                }
            ]
        })
        assert len(state.characters[0].known_facts) == 2

    def test_same_fact_different_character_is_added(self):
        """The same fact text for a different character should be added."""
        from sidequest.game.state import GameState
        from sidequest.game.character import KnownFact

        state = GameState(
            characters=[
                Character(
                    name="Kael", char_class="Scout", race="Human",
                    hp=10, max_hp=10,
                    known_facts=[
                        KnownFact(fact="Shared knowledge", source="Source"),
                    ],
                ),
                Character(
                    name="Elara", char_class="Wizard", race="Elf",
                    hp=6, max_hp=6,
                ),
            ]
        )
        state.apply_patch({
            "character_knowledge": [
                {"character": "Elara", "fact": "Shared knowledge", "source": "Source"},
            ]
        })
        # Elara should get the fact even though Kael already has it
        assert len(state.characters[1].known_facts) == 1

    def test_duplicate_detection_case_sensitive(self):
        """Duplicate detection should match on exact fact text (case-sensitive)."""
        state = self._make_state_with_fact()
        state.apply_patch({
            "character_knowledge": [
                {
                    "character": "Kael",
                    "fact": "the syndicate moves crates at night",  # lowercase
                    "source": "Saw it again",
                }
            ]
        })
        # Different casing = different fact (case-sensitive match)
        assert len(state.characters[0].known_facts) == 2


# ---------------------------------------------------------------------------
# AC6: World state agent prompt includes CHARACTER KNOWLEDGE instruction
# ---------------------------------------------------------------------------


class TestWorldStatePromptCharacterKnowledge:
    """AC6: The world state system prompt includes CHARACTER KNOWLEDGE instruction."""

    def test_prompt_contains_character_knowledge_section(self):
        """WORLD_STATE_SYSTEM_PROMPT should contain CHARACTER KNOWLEDGE instruction."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        assert "[CHARACTER KNOWLEDGE]" in WORLD_STATE_SYSTEM_PROMPT

    def test_prompt_contains_character_knowledge_json_example(self):
        """The prompt should include a character_knowledge JSON example."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        assert "character_knowledge" in WORLD_STATE_SYSTEM_PROMPT

    def test_prompt_mentions_character_not_player_knowledge(self):
        """The prompt should instruct to record character knowledge, not meta-knowledge."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        assert "CHARACTER would know" in WORLD_STATE_SYSTEM_PROMPT


# ---------------------------------------------------------------------------
# AC7: Character serialization includes known_facts (save/load round-trip)
# ---------------------------------------------------------------------------


class TestKnownFactSaveLoadRoundtrip:
    """AC7: known_facts survive save/load cycle."""

    def test_character_serializes_known_facts(self):
        """Character.model_dump() should include known_facts."""
        from sidequest.game.character import KnownFact

        char = Character(
            name="Kael",
            known_facts=[
                KnownFact(
                    fact="The bridge is guarded",
                    source="Observed",
                    session_acquired=1,
                    category="observation",
                ),
            ],
        )
        data = char.model_dump()
        assert "known_facts" in data
        assert len(data["known_facts"]) == 1
        assert data["known_facts"][0]["fact"] == "The bridge is guarded"

    def test_character_deserializes_known_facts(self):
        """Character should reconstruct known_facts from dict."""
        from sidequest.game.character import KnownFact

        data = {
            "name": "Kael",
            "known_facts": [
                {
                    "fact": "The bridge is guarded",
                    "source": "Observed",
                    "session_acquired": 1,
                    "category": "observation",
                },
            ],
        }
        char = Character(**data)
        assert len(char.known_facts) == 1
        assert isinstance(char.known_facts[0], KnownFact)
        assert char.known_facts[0].fact == "The bridge is guarded"
        assert char.known_facts[0].session_acquired == 1

    def test_game_state_save_load_roundtrip(self, tmp_path):
        """GameState save/load should preserve known_facts on characters."""
        from sidequest.game.character import KnownFact
        from sidequest.game.state import GameState

        facts = [
            KnownFact(fact="Fact one", source="Source one", category="lore"),
            KnownFact(
                fact="Fact two", source="Source two",
                session_acquired=3, category="secret",
            ),
        ]
        state = GameState(
            characters=[
                Character(
                    name="Kael", char_class="Scout", race="Human",
                    hp=10, max_hp=10, known_facts=facts,
                ),
            ]
        )

        save_path = tmp_path / "state.json"
        state.save(save_path)

        loaded = GameState.load(save_path)
        assert len(loaded.characters[0].known_facts) == 2
        assert loaded.characters[0].known_facts[0].fact == "Fact one"
        assert loaded.characters[0].known_facts[0].category == "lore"
        assert loaded.characters[0].known_facts[1].fact == "Fact two"
        assert loaded.characters[0].known_facts[1].session_acquired == 3
        assert loaded.characters[0].known_facts[1].category == "secret"

    def test_game_state_json_includes_known_facts(self):
        """GameState.to_json() should include known_facts in the JSON output."""
        from sidequest.game.character import KnownFact
        from sidequest.game.state import GameState

        state = GameState(
            characters=[
                Character(
                    name="Kael", char_class="Scout", race="Human",
                    hp=10, max_hp=10,
                    known_facts=[
                        KnownFact(fact="A secret", source="NPC", category="secret"),
                    ],
                ),
            ]
        )
        json_str = state.to_json()
        data = json.loads(json_str)
        char_data = data["characters"][0]
        assert "known_facts" in char_data
        assert len(char_data["known_facts"]) == 1
        assert char_data["known_facts"][0]["fact"] == "A secret"

    def test_backward_compat_no_known_facts_key(self):
        """Loading a character without known_facts key should default to empty list."""
        data = {
            "name": "OldCharacter",
            "char_class": "Fighter",
            "race": "Dwarf",
            "hp": 12,
            "max_hp": 12,
        }
        char = Character(**data)
        assert char.known_facts == []
