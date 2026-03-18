"""Tests for encounter tagging in narrative log.

Story 2-10: Encounter Tagging in Narrative Log
TDD RED phase — all tests must fail until implementation is written.

Acceptance criteria:
  AC1: Narrative log entries can be tagged with encounter metadata (NPC ID, archetype, encounter type)
  AC2: Tags are persisted with session state
  AC3: Tagging works with the NPC Registry (2-8) and Archetype System (2-9)
  AC4: Test coverage for tag creation, persistence, and retrieval
"""

import pytest

from sidequest.game.npc import NPC, NPCRegistry
from sidequest.game.persistence import NarrativeLog
from sidequest.game.state import GameState
from sidequest.genre.models import NpcArchetype


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_npc(**overrides) -> NPC:
    defaults = {"name": "Grukk", "role": "blacksmith"}
    defaults.update(overrides)
    return NPC(**defaults)


def _make_archetype(**overrides) -> NpcArchetype:
    defaults = {
        "name": "Village Elder",
        "description": "A wise old figure",
        "role": "elder",
        "personality_traits": ["cautious", "wise"],
    }
    defaults.update(overrides)
    return NpcArchetype(**defaults)


# ---------------------------------------------------------------------------
# AC1: EncounterTag model — tag creation and structure
# ---------------------------------------------------------------------------


class TestEncounterTagCreation:
    """AC1: Narrative log entries can be tagged with encounter metadata."""

    def test_encounter_tag_requires_npc_id(self):
        """EncounterTag must include an NPC ID."""
        from sidequest.game.encounter_tag import EncounterTag

        tag = EncounterTag(npc_id="abc-123", encounter_type="dialogue")
        assert tag.npc_id == "abc-123"

    def test_encounter_tag_requires_encounter_type(self):
        """EncounterTag must include an encounter type."""
        from sidequest.game.encounter_tag import EncounterTag

        tag = EncounterTag(npc_id="abc-123", encounter_type="combat")
        assert tag.encounter_type == "combat"

    def test_encounter_tag_optional_archetype_id(self):
        """EncounterTag can optionally reference an archetype."""
        from sidequest.game.encounter_tag import EncounterTag

        tag = EncounterTag(
            npc_id="abc-123",
            encounter_type="dialogue",
            archetype_id="arch-456",
        )
        assert tag.archetype_id == "arch-456"

    def test_encounter_tag_archetype_defaults_none(self):
        """Archetype ID defaults to None when not provided."""
        from sidequest.game.encounter_tag import EncounterTag

        tag = EncounterTag(npc_id="abc-123", encounter_type="dialogue")
        assert tag.archetype_id is None

    def test_encounter_tag_optional_notes(self):
        """EncounterTag can carry free-text notes."""
        from sidequest.game.encounter_tag import EncounterTag

        tag = EncounterTag(
            npc_id="abc-123",
            encounter_type="trade",
            notes="Sold a dagger for 5 gold",
        )
        assert tag.notes == "Sold a dagger for 5 gold"

    def test_encounter_tag_serializes_to_dict(self):
        """EncounterTag must be serializable for JSON persistence."""
        from sidequest.game.encounter_tag import EncounterTag

        tag = EncounterTag(
            npc_id="abc-123",
            encounter_type="dialogue",
            archetype_id="arch-456",
        )
        data = tag.model_dump()
        assert data["npc_id"] == "abc-123"
        assert data["encounter_type"] == "dialogue"
        assert data["archetype_id"] == "arch-456"

    def test_encounter_tag_valid_encounter_types(self):
        """Encounter type must be one of the allowed types."""
        from sidequest.game.encounter_tag import EncounterTag

        for etype in ("dialogue", "combat", "trade", "quest", "ambient"):
            tag = EncounterTag(npc_id="npc-1", encounter_type=etype)
            assert tag.encounter_type == etype

    def test_encounter_tag_rejects_blank_npc_id(self):
        """EncounterTag must reject an empty NPC ID."""
        from sidequest.game.encounter_tag import EncounterTag

        with pytest.raises(ValueError):
            EncounterTag(npc_id="", encounter_type="dialogue")

    def test_encounter_tag_rejects_blank_encounter_type(self):
        """EncounterTag must reject an empty encounter type."""
        from sidequest.game.encounter_tag import EncounterTag

        with pytest.raises(ValueError):
            EncounterTag(npc_id="abc-123", encounter_type="")


# ---------------------------------------------------------------------------
# AC1 continued: Tagging narrative log entries
# ---------------------------------------------------------------------------


class TestNarrativeLogTagging:
    """AC1: Narrative log entries can carry encounter tags."""

    def test_narrative_entry_with_encounter_tag(self):
        """A narrative log entry dict can include an encounter_tags list."""
        from sidequest.game.encounter_tag import EncounterTag, tag_narrative_entry

        entry = {"timestamp": "T1", "description": "Met the blacksmith"}
        tag = EncounterTag(npc_id="npc-1", encounter_type="dialogue")
        tagged = tag_narrative_entry(entry, tag)
        assert "encounter_tags" in tagged
        assert len(tagged["encounter_tags"]) == 1
        assert tagged["encounter_tags"][0]["npc_id"] == "npc-1"

    def test_multiple_tags_on_single_entry(self):
        """A single entry can be tagged with multiple encounters."""
        from sidequest.game.encounter_tag import EncounterTag, tag_narrative_entry

        entry = {"timestamp": "T1", "description": "Tavern brawl"}
        tag1 = EncounterTag(npc_id="npc-1", encounter_type="combat")
        tag2 = EncounterTag(npc_id="npc-2", encounter_type="combat")
        tagged = tag_narrative_entry(entry, tag1)
        tagged = tag_narrative_entry(tagged, tag2)
        assert len(tagged["encounter_tags"]) == 2

    def test_tagging_preserves_original_entry_fields(self):
        """Tagging must not destroy existing entry data."""
        from sidequest.game.encounter_tag import EncounterTag, tag_narrative_entry

        entry = {
            "timestamp": "T1",
            "description": "Met the elder",
            "location": "village",
        }
        tag = EncounterTag(npc_id="npc-1", encounter_type="dialogue")
        tagged = tag_narrative_entry(entry, tag)
        assert tagged["timestamp"] == "T1"
        assert tagged["description"] == "Met the elder"
        assert tagged["location"] == "village"

    def test_tagging_does_not_mutate_original(self):
        """tag_narrative_entry must return a new dict, not mutate the original."""
        from sidequest.game.encounter_tag import EncounterTag, tag_narrative_entry

        entry = {"timestamp": "T1", "description": "Test"}
        tag = EncounterTag(npc_id="npc-1", encounter_type="dialogue")
        tagged = tag_narrative_entry(entry, tag)
        assert "encounter_tags" not in entry
        assert "encounter_tags" in tagged


# ---------------------------------------------------------------------------
# AC2: Tags persist with session state
# ---------------------------------------------------------------------------


class TestEncounterTagPersistence:
    """AC2: Tags are persisted with session state."""

    def test_tagged_entry_round_trips_through_narrative_log(self, tmp_path):
        """Tagged entries survive JSONL write/read cycle."""
        from sidequest.game.encounter_tag import EncounterTag, tag_narrative_entry

        log_path = tmp_path / "narrative_log.jsonl"
        log = NarrativeLog(log_path)

        entry = {"timestamp": "T1", "description": "Met the blacksmith"}
        tag = EncounterTag(
            npc_id="npc-1", encounter_type="dialogue", archetype_id="arch-1"
        )
        tagged = tag_narrative_entry(entry, tag)

        log.append(tagged)
        loaded = log.load()
        assert len(loaded) == 1
        assert loaded[0]["encounter_tags"][0]["npc_id"] == "npc-1"
        assert loaded[0]["encounter_tags"][0]["archetype_id"] == "arch-1"

    def test_multiple_tagged_entries_persist(self, tmp_path):
        """Multiple tagged entries all round-trip correctly."""
        from sidequest.game.encounter_tag import EncounterTag, tag_narrative_entry

        log_path = tmp_path / "narrative_log.jsonl"
        log = NarrativeLog(log_path)

        for i in range(3):
            entry = {"timestamp": f"T{i}", "description": f"Event {i}"}
            tag = EncounterTag(npc_id=f"npc-{i}", encounter_type="dialogue")
            log.append(tag_narrative_entry(entry, tag))

        loaded = log.load()
        assert len(loaded) == 3
        for i, e in enumerate(loaded):
            assert e["encounter_tags"][0]["npc_id"] == f"npc-{i}"

    def test_tagged_entries_persist_in_game_state(self, tmp_path):
        """GameState.narrative_log preserves encounter tags through save/load."""
        from sidequest.game.encounter_tag import EncounterTag, tag_narrative_entry

        entry = {"timestamp": "T1", "description": "Quest given"}
        tag = EncounterTag(npc_id="npc-1", encounter_type="quest")
        tagged = tag_narrative_entry(entry, tag)

        state = GameState(narrative_log=[tagged])
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)

        assert len(restored.narrative_log) == 1
        assert restored.narrative_log[0]["encounter_tags"][0]["npc_id"] == "npc-1"
        assert (
            restored.narrative_log[0]["encounter_tags"][0]["encounter_type"] == "quest"
        )

    def test_apply_patch_preserves_tags_on_existing_entries(self, tmp_path):
        """Applying a patch that adds a new log entry must not strip tags from existing ones."""
        from sidequest.game.encounter_tag import EncounterTag, tag_narrative_entry

        old_entry = tag_narrative_entry(
            {"timestamp": "T1", "description": "Old event"},
            EncounterTag(npc_id="npc-old", encounter_type="dialogue"),
        )
        state = GameState(narrative_log=[old_entry])

        new_entry = tag_narrative_entry(
            {"timestamp": "T2", "description": "New event"},
            EncounterTag(npc_id="npc-new", encounter_type="combat"),
        )
        state.apply_patch({"narrative_log_entry": new_entry})

        assert len(state.narrative_log) == 2
        assert state.narrative_log[0]["encounter_tags"][0]["npc_id"] == "npc-old"
        assert state.narrative_log[1]["encounter_tags"][0]["npc_id"] == "npc-new"


# ---------------------------------------------------------------------------
# AC3: Integration with NPC Registry and Archetype System
# ---------------------------------------------------------------------------


class TestEncounterTagNPCIntegration:
    """AC3: Tagging works with NPC Registry (2-8) and Archetype System (2-9)."""

    def test_tag_references_valid_npc_in_registry(self):
        """An encounter tag's npc_id should match a real NPC in the registry."""
        from sidequest.game.encounter_tag import EncounterTag

        npc = _make_npc()
        registry = NPCRegistry()
        registry.add(npc)

        tag = EncounterTag(npc_id=npc.id, encounter_type="dialogue")
        # The NPC must be retrievable by the tag's npc_id
        found = registry.get(tag.npc_id)
        assert found.name == "Grukk"

    def test_tag_references_valid_archetype(self):
        """An encounter tag's archetype_id should match an archetype in the registry."""
        from sidequest.game.encounter_tag import EncounterTag

        archetype = _make_archetype()
        registry = NPCRegistry()
        registry.add_archetype(archetype)

        tag = EncounterTag(
            npc_id="some-npc",
            encounter_type="dialogue",
            archetype_id=archetype.id,
        )
        found = registry.get_archetype(tag.archetype_id)
        assert found.name == "Village Elder"

    def test_tag_npc_instantiated_from_archetype(self):
        """Tags should correctly reference NPCs that were instantiated from archetypes."""
        from sidequest.game.encounter_tag import EncounterTag

        archetype = _make_archetype(name="Merchant", role="merchant")
        npc = archetype.instantiate(name="Olga the Merchant")
        registry = NPCRegistry()
        registry.add(npc)
        registry.add_archetype(archetype)

        tag = EncounterTag(
            npc_id=npc.id,
            encounter_type="trade",
            archetype_id=archetype.id,
        )
        assert registry.get(tag.npc_id).name == "Olga the Merchant"
        assert registry.get_archetype(tag.archetype_id).name == "Merchant"

    def test_find_encounters_by_npc(self):
        """Can look up all narrative entries for a specific NPC."""
        from sidequest.game.encounter_tag import (
            EncounterTag,
            find_entries_by_npc,
            tag_narrative_entry,
        )

        npc = _make_npc(name="Brynn")
        entries = [
            tag_narrative_entry(
                {"timestamp": "T1", "description": "Met Brynn"},
                EncounterTag(npc_id=npc.id, encounter_type="dialogue"),
            ),
            {"timestamp": "T2", "description": "Traveled the road"},  # untagged
            tag_narrative_entry(
                {"timestamp": "T3", "description": "Fought beside Brynn"},
                EncounterTag(npc_id=npc.id, encounter_type="combat"),
            ),
        ]
        found = find_entries_by_npc(entries, npc.id)
        assert len(found) == 2
        assert found[0]["description"] == "Met Brynn"
        assert found[1]["description"] == "Fought beside Brynn"

    def test_find_encounters_by_npc_returns_empty_for_unknown(self):
        """Returns empty list when no entries match the NPC ID."""
        from sidequest.game.encounter_tag import find_entries_by_npc

        entries = [{"timestamp": "T1", "description": "Nothing here"}]
        assert find_entries_by_npc(entries, "nonexistent") == []


# ---------------------------------------------------------------------------
# AC4: Tag-based lookup and retrieval
# ---------------------------------------------------------------------------


class TestEncounterTagLookup:
    """AC4: Tag-based lookup for narrative log entries."""

    def test_find_entries_by_encounter_type(self):
        """Can filter narrative entries by encounter type."""
        from sidequest.game.encounter_tag import (
            EncounterTag,
            find_entries_by_encounter_type,
            tag_narrative_entry,
        )

        entries = [
            tag_narrative_entry(
                {"timestamp": "T1", "description": "Talked to blacksmith"},
                EncounterTag(npc_id="npc-1", encounter_type="dialogue"),
            ),
            tag_narrative_entry(
                {"timestamp": "T2", "description": "Fought goblins"},
                EncounterTag(npc_id="npc-2", encounter_type="combat"),
            ),
            tag_narrative_entry(
                {"timestamp": "T3", "description": "Bought supplies"},
                EncounterTag(npc_id="npc-3", encounter_type="trade"),
            ),
        ]
        combat = find_entries_by_encounter_type(entries, "combat")
        assert len(combat) == 1
        assert combat[0]["description"] == "Fought goblins"

    def test_find_entries_by_archetype(self):
        """Can filter narrative entries by archetype ID."""
        from sidequest.game.encounter_tag import (
            EncounterTag,
            find_entries_by_archetype,
            tag_narrative_entry,
        )

        entries = [
            tag_narrative_entry(
                {"timestamp": "T1", "description": "Consulted the elder"},
                EncounterTag(
                    npc_id="npc-1", encounter_type="dialogue", archetype_id="arch-elder"
                ),
            ),
            tag_narrative_entry(
                {"timestamp": "T2", "description": "Traded with merchant"},
                EncounterTag(
                    npc_id="npc-2", encounter_type="trade", archetype_id="arch-merchant"
                ),
            ),
        ]
        elders = find_entries_by_archetype(entries, "arch-elder")
        assert len(elders) == 1
        assert elders[0]["description"] == "Consulted the elder"

    def test_find_entries_by_archetype_returns_empty_for_unknown(self):
        """Returns empty list when no entries match the archetype."""
        from sidequest.game.encounter_tag import find_entries_by_archetype

        entries = [{"timestamp": "T1", "description": "Nothing"}]
        assert find_entries_by_archetype(entries, "nonexistent") == []

    def test_find_entries_by_encounter_type_returns_empty(self):
        """Returns empty list for a type with no matches."""
        from sidequest.game.encounter_tag import find_entries_by_encounter_type

        entries = [{"timestamp": "T1", "description": "Untagged"}]
        assert find_entries_by_encounter_type(entries, "combat") == []

    def test_get_all_encounter_tags_from_entry(self):
        """Can extract all tags from a single entry."""
        from sidequest.game.encounter_tag import (
            EncounterTag,
            get_encounter_tags,
            tag_narrative_entry,
        )

        entry = {"timestamp": "T1", "description": "Tavern scene"}
        tag1 = EncounterTag(npc_id="npc-1", encounter_type="dialogue")
        tag2 = EncounterTag(npc_id="npc-2", encounter_type="ambient")
        tagged = tag_narrative_entry(entry, tag1)
        tagged = tag_narrative_entry(tagged, tag2)

        tags = get_encounter_tags(tagged)
        assert len(tags) == 2
        assert tags[0].npc_id == "npc-1"
        assert tags[1].npc_id == "npc-2"

    def test_get_encounter_tags_from_untagged_entry(self):
        """Returns empty list for entries without tags."""
        from sidequest.game.encounter_tag import get_encounter_tags

        entry = {"timestamp": "T1", "description": "No encounters"}
        assert get_encounter_tags(entry) == []

    def test_get_npc_encounter_history(self):
        """Build a history of encounter types for a specific NPC."""
        from sidequest.game.encounter_tag import (
            EncounterTag,
            get_npc_encounter_history,
            tag_narrative_entry,
        )

        npc_id = "npc-brynn"
        entries = [
            tag_narrative_entry(
                {"timestamp": "T1", "description": "Met Brynn"},
                EncounterTag(npc_id=npc_id, encounter_type="dialogue"),
            ),
            tag_narrative_entry(
                {"timestamp": "T2", "description": "Fought with Brynn"},
                EncounterTag(npc_id=npc_id, encounter_type="combat"),
            ),
            tag_narrative_entry(
                {"timestamp": "T3", "description": "Traded with Brynn"},
                EncounterTag(npc_id=npc_id, encounter_type="trade"),
            ),
        ]
        history = get_npc_encounter_history(entries, npc_id)
        assert history == ["dialogue", "combat", "trade"]

    def test_get_npc_encounter_history_empty(self):
        """Returns empty list when NPC has no encounters."""
        from sidequest.game.encounter_tag import get_npc_encounter_history

        assert get_npc_encounter_history([], "nonexistent") == []
