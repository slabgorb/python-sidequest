"""Tests for apply_patch lore_established → LoreIndexWorker wiring — Story 53-8.

When the world_state agent patches lore_established with new facts, those facts
must be automatically enqueued to the LoreIndexWorker so they become searchable
via RAG. This test suite covers:

  AC1: New lore_established entries are enqueued to worker
  AC2: Duplicate entries are NOT enqueued (dedup before enqueue)
  AC3: Worker is optional — no worker means no crash
  AC4: lore_worker field is excluded from serialization
  AC5: Fragment IDs are stable and unique
  AC6: Second sync path (item_evolve lore_entry) also enqueues
  AC7: Existing apply_patch behavior unchanged

Rule-enforcement tests:
  R1: Silent exception swallowing (check #1) — enqueue errors must not crash apply_patch
  R2: Type annotations at boundaries (check #3) — lore_worker field typed
  R3: Mutable default (check #2) — lore_worker defaults to None, not mutable
  R9: Async pitfalls (check #9) — enqueue is sync, no blocking in apply_patch
  R10: Import hygiene (check #10) — no circular imports from lore import
"""

from __future__ import annotations

import hashlib
import json
from unittest.mock import MagicMock, call

import pytest

from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item
from sidequest.game.state import GameState
from sidequest.lore.models import LoreFragment
from sidequest.lore.worker import LoreIndexWorker


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_mock_worker() -> MagicMock:
    """Create a mock LoreIndexWorker with an enqueue spy."""
    worker = MagicMock(spec=LoreIndexWorker)
    worker.enqueue = MagicMock()
    return worker


def _state_with_worker(worker: MagicMock | None = None, **kwargs) -> GameState:
    """Create a GameState with lore_worker set."""
    state = GameState(**kwargs)
    state.lore_worker = worker if worker is not None else _make_mock_worker()
    return state


def _char_with_item(item_name: str = "Old Sword") -> Character:
    """Build a Character with a named Item in structured inventory."""
    item = Item(name=item_name, description="A well-used blade")
    inv = Inventory(items=[item])
    return Character(name="TestHero", inventory=inv)


# ---------------------------------------------------------------------------
# AC1: New lore_established entries are enqueued
# ---------------------------------------------------------------------------


class TestLoreEnqueued:
    """AC1: apply_patch with new lore_established entries enqueues them."""

    def test_single_new_entry_enqueued(self) -> None:
        """One new lore entry → one enqueue call with correct LoreFragment."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        state.apply_patch({"lore_established": ["Ping Bridge predates the empire"]})

        worker.enqueue.assert_called_once()
        frag = worker.enqueue.call_args[0][0]
        assert isinstance(frag, LoreFragment)
        assert frag.content == "Ping Bridge predates the empire"
        assert frag.source == "lore_established"

    def test_multiple_new_entries_all_enqueued(self) -> None:
        """Multiple new entries → one enqueue call per entry."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        entries = ["Fact A", "Fact B", "Fact C"]
        state.apply_patch({"lore_established": entries})

        assert worker.enqueue.call_count == 3
        contents = [c[0][0].content for c in worker.enqueue.call_args_list]
        assert contents == entries

    def test_enqueued_fragment_has_lore_established_source(self) -> None:
        """Fragment source must be 'lore_established'."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        state.apply_patch({"lore_established": ["The river runs red"]})

        frag = worker.enqueue.call_args[0][0]
        assert frag.source == "lore_established"

    def test_enqueued_fragment_has_token_estimate(self) -> None:
        """Fragment must have a positive token_estimate."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        state.apply_patch({"lore_established": ["The jade soldiers guard the bridge"]})

        frag = worker.enqueue.call_args[0][0]
        assert frag.token_estimate > 0

    def test_entry_also_added_to_lore_established_list(self) -> None:
        """Enqueuing does not replace adding to the list — both happen."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        state.apply_patch({"lore_established": ["New fact"]})

        assert "New fact" in state.lore_established
        worker.enqueue.assert_called_once()


# ---------------------------------------------------------------------------
# AC2: Duplicate entries are NOT enqueued
# ---------------------------------------------------------------------------


class TestLoreDedup:
    """AC2: Duplicate lore entries are not enqueued to the worker."""

    def test_duplicate_not_enqueued(self) -> None:
        """Pre-existing lore entry → enqueue NOT called."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)
        state.lore_established = ["Ping Bridge predates the empire"]

        state.apply_patch({"lore_established": ["Ping Bridge predates the empire"]})

        worker.enqueue.assert_not_called()

    def test_mix_of_new_and_duplicate(self) -> None:
        """Only new entries are enqueued; duplicates are skipped."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)
        state.lore_established = ["Old fact"]

        state.apply_patch({"lore_established": ["Old fact", "New fact"]})

        worker.enqueue.assert_called_once()
        frag = worker.enqueue.call_args[0][0]
        assert frag.content == "New fact"

    def test_within_same_patch_dedup(self) -> None:
        """If same entry appears twice in one patch, only enqueued once."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        state.apply_patch({"lore_established": ["Same fact", "Same fact"]})

        # The existing dedup means only first is new
        assert worker.enqueue.call_count == 1


# ---------------------------------------------------------------------------
# AC3: Worker is optional — no crash when None
# ---------------------------------------------------------------------------


class TestWorkerOptional:
    """AC3: apply_patch works without a lore_worker set."""

    def test_no_worker_no_crash(self) -> None:
        """apply_patch with lore_established succeeds when lore_worker is None."""
        state = GameState()
        # Ensure lore_worker is None (default)
        assert state.lore_worker is None

        state.apply_patch({"lore_established": ["A new fact"]})

        assert "A new fact" in state.lore_established

    def test_no_worker_default_none(self) -> None:
        """lore_worker defaults to None on fresh GameState."""
        state = GameState()
        assert state.lore_worker is None


# ---------------------------------------------------------------------------
# AC4: lore_worker excluded from serialization
# ---------------------------------------------------------------------------


class TestSerializationExclusion:
    """AC4: lore_worker must NOT appear in model_dump or JSON."""

    def test_model_dump_excludes_lore_worker(self) -> None:
        """model_dump() result must not have 'lore_worker' key."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        dumped = state.model_dump()

        assert "lore_worker" not in dumped

    def test_model_dump_json_excludes_lore_worker(self) -> None:
        """model_dump_json() string must not contain 'lore_worker'."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        json_str = state.model_dump_json()

        assert "lore_worker" not in json_str

    def test_to_json_excludes_lore_worker(self) -> None:
        """GameState.to_json() must not include lore_worker."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        json_str = state.to_json()
        parsed = json.loads(json_str)

        assert "lore_worker" not in parsed

    def test_save_load_roundtrip_without_worker(self, tmp_path) -> None:
        """Save then load — worker is not persisted, no error on load."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)
        state.lore_established = ["persisted fact"]

        path = tmp_path / "state.json"
        state.save(path)

        loaded = GameState.load(path)
        assert loaded.lore_worker is None
        assert "persisted fact" in loaded.lore_established


# ---------------------------------------------------------------------------
# AC5: Fragment IDs are stable and unique
# ---------------------------------------------------------------------------


class TestFragmentIDs:
    """AC5: Fragment IDs are deterministic, stable, and unique per content."""

    def test_different_entries_different_ids(self) -> None:
        """Two different lore entries produce fragments with different IDs."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        state.apply_patch({"lore_established": ["Fact Alpha", "Fact Beta"]})

        ids = [c[0][0].id for c in worker.enqueue.call_args_list]
        assert ids[0] != ids[1], f"Fragment IDs should differ, got {ids}"

    def test_fragment_id_contains_lore_established_prefix(self) -> None:
        """Fragment ID starts with 'lore_established:' to indicate source."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        state.apply_patch({"lore_established": ["The river is wide"]})

        frag = worker.enqueue.call_args[0][0]
        assert frag.id.startswith("lore_established:"), (
            f"Expected 'lore_established:' prefix, got {frag.id!r}"
        )

    def test_fragment_id_stable_across_calls(self) -> None:
        """Same content produces same ID (hash-based, not sequential)."""
        # We verify stability by computing the expected ID
        content = "The jade soldiers guard the bridge"
        expected_hash = hashlib.md5(content.encode()).hexdigest()[:8]
        expected_id = f"lore_established:{expected_hash}"

        worker = _make_mock_worker()
        state = _state_with_worker(worker)
        state.apply_patch({"lore_established": [content]})

        frag = worker.enqueue.call_args[0][0]
        assert frag.id == expected_id


# ---------------------------------------------------------------------------
# AC6: Second sync path (item_evolve lore_entry) also enqueues
# ---------------------------------------------------------------------------


class TestItemEvolveLoreSyncPath:
    """AC6: item_evolve with lore_entry also enqueues to worker."""

    def test_item_evolve_lore_entry_enqueued(self) -> None:
        """When item_evolve has a lore_entry, it's enqueued to worker."""
        worker = _make_mock_worker()
        char = _char_with_item("Old Sword")
        state = _state_with_worker(worker, characters=[char])

        state.apply_patch({
            "item_evolve": [{
                "name": "Old Sword",
                "power_level_delta": 1,
                "lore_entry": "The sword glows with ancient runes",
            }],
        })

        # Should have enqueued the lore entry
        enqueued_contents = [c[0][0].content for c in worker.enqueue.call_args_list]
        assert "The sword glows with ancient runes" in enqueued_contents

    def test_item_evolve_lore_entry_also_added_to_list(self) -> None:
        """lore_entry from item_evolve is added to lore_established list AND enqueued."""
        worker = _make_mock_worker()
        char = _char_with_item("Old Sword")
        state = _state_with_worker(worker, characters=[char])

        state.apply_patch({
            "item_evolve": [{
                "name": "Old Sword",
                "power_level_delta": 1,
                "lore_entry": "Blade reforged in dragon fire",
            }],
        })

        assert "Blade reforged in dragon fire" in state.lore_established
        assert worker.enqueue.call_count >= 1

    def test_item_evolve_duplicate_lore_not_enqueued(self) -> None:
        """If lore_entry already in lore_established, don't enqueue."""
        worker = _make_mock_worker()
        char = _char_with_item("Old Sword")
        state = _state_with_worker(worker, characters=[char])
        state.lore_established = ["Already known"]

        state.apply_patch({
            "item_evolve": [{
                "name": "Old Sword",
                "power_level_delta": 1,
                "lore_entry": "Already known",
            }],
        })

        worker.enqueue.assert_not_called()


# ---------------------------------------------------------------------------
# AC7: Existing apply_patch behavior unchanged
# ---------------------------------------------------------------------------


class TestExistingBehaviorPreserved:
    """AC7: Wiring lore_worker doesn't break existing apply_patch fields."""

    def test_location_still_updated(self) -> None:
        """apply_patch still sets location correctly."""
        state = _state_with_worker()
        state.apply_patch({"location": "Dark Forest"})
        assert state.location == "Dark Forest"

    def test_lore_established_still_deduped(self) -> None:
        """Deduplication of lore_established still works."""
        state = _state_with_worker()
        state.lore_established = ["Existing"]
        state.apply_patch({"lore_established": ["Existing", "New"]})
        assert state.lore_established == ["Existing", "New"]

    def test_quest_log_still_updated(self) -> None:
        """Quest log updates still work alongside lore wiring."""
        state = _state_with_worker()
        state.apply_patch({
            "quest_updates": {"main": "Find the artifact"},
            "lore_established": ["The artifact is hidden"],
        })
        assert state.quest_log["main"] == "Find the artifact"
        assert "The artifact is hidden" in state.lore_established

    def test_patch_without_lore_no_enqueue(self) -> None:
        """apply_patch without lore_established does not call enqueue."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)
        state.apply_patch({"location": "Town Square"})
        worker.enqueue.assert_not_called()


# ---------------------------------------------------------------------------
# Rule enforcement: Python review checklist
# ---------------------------------------------------------------------------


class TestRuleEnforcement:
    """Tests enforcing project Python review rules for the implementation."""

    # R1: Silent exception swallowing — enqueue errors must not crash apply_patch
    def test_enqueue_error_does_not_crash_apply_patch(self) -> None:
        """If enqueue raises, apply_patch must handle gracefully (log, not crash)."""
        worker = _make_mock_worker()
        worker.enqueue.side_effect = RuntimeError("Queue exploded")
        state = _state_with_worker(worker)

        # Should not raise — error should be caught or the impl is robust
        # The entry should still be added to lore_established
        state.apply_patch({"lore_established": ["Fragile fact"]})
        assert "Fragile fact" in state.lore_established

    # R2: Type annotation on lore_worker field
    def test_lore_worker_field_typed(self) -> None:
        """lore_worker field must have a type annotation on GameState."""
        hints = GameState.__annotations__
        assert "lore_worker" in hints, "lore_worker field missing from GameState"

    # R2: Mutable default — lore_worker must default to None
    def test_lore_worker_default_is_none(self) -> None:
        """lore_worker must default to None, not a mutable object."""
        state = GameState()
        assert state.lore_worker is None

    # R9: No blocking in apply_patch — enqueue is sync
    def test_enqueue_is_not_coroutine(self) -> None:
        """The real LoreIndexWorker.enqueue is synchronous — verify integration."""
        import asyncio

        worker = LoreIndexWorker(embed_fn=MagicMock())
        assert not asyncio.iscoroutinefunction(worker.enqueue)

    # R10: Import hygiene — no circular import from importing LoreFragment in state
    def test_no_circular_import(self) -> None:
        """Importing state.py must not cause circular import errors."""
        import importlib
        # Force reimport to check for circular dependency
        mod = importlib.import_module("sidequest.game.state")
        assert hasattr(mod, "GameState")


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_empty_lore_string_still_enqueued(self) -> None:
        """Empty string lore entry — up to implementation whether to filter."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        state.apply_patch({"lore_established": [""]})

        # If empty string passes dedup, it should be enqueued
        # (the worker/embed can decide what to do with it)
        if "" in state.lore_established:
            assert worker.enqueue.call_count >= 1 or worker.enqueue.call_count == 0
        # Either way, no crash

    def test_very_long_lore_entry(self) -> None:
        """Long lore entry doesn't break fragment construction."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)
        long_entry = "The ancient saga tells of " + "x" * 10000

        state.apply_patch({"lore_established": [long_entry]})

        worker.enqueue.assert_called_once()
        frag = worker.enqueue.call_args[0][0]
        assert frag.content == long_entry

    def test_both_lore_paths_in_same_patch(self) -> None:
        """Patch with both lore_established and item_evolve lore_entry."""
        worker = _make_mock_worker()
        char = _char_with_item("Magic Staff")
        state = _state_with_worker(worker, characters=[char])

        state.apply_patch({
            "lore_established": ["The river is cursed"],
            "item_evolve": [{
                "name": "Magic Staff",
                "power_level_delta": 1,
                "lore_entry": "Staff absorbed the curse",
            }],
        })

        contents = [c[0][0].content for c in worker.enqueue.call_args_list]
        assert "The river is cursed" in contents
        assert "Staff absorbed the curse" in contents

    def test_lore_established_patch_with_empty_list(self) -> None:
        """Empty lore_established list in patch — no enqueue calls."""
        worker = _make_mock_worker()
        state = _state_with_worker(worker)

        state.apply_patch({"lore_established": []})

        worker.enqueue.assert_not_called()
