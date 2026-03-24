"""Tests for state delta computation and attachment to server messages."""

from __future__ import annotations

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.game.state_delta import compute_state_delta, snapshot_state
from sidequest.server.protocol import GameMessage, MessageType


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def base_state() -> GameState:
    """A simple game state for delta tests."""
    return GameState(
        characters=[
            Character(name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12),
        ],
        location="The crossroads",
        quest_log={"Find the merchant": "active"},
    )


# ===========================================================================
# Part 1: State Delta Computation (unit tests)
# ===========================================================================


class TestComputeStateDelta:
    """Unit tests for compute_state_delta()."""

    def test_no_changes_returns_empty(self, base_state: GameState):
        """Identical snapshots produce an empty delta."""
        snap = snapshot_state(base_state)
        delta = compute_state_delta(snap, snap)
        assert delta == {}

    def test_detects_character_hp_change(self, base_state: GameState):
        """HP change on a character appears in delta."""
        before = snapshot_state(base_state)
        base_state.characters[0].hp = 8
        after = snapshot_state(base_state)

        delta = compute_state_delta(before, after)

        assert "characters" in delta
        char_deltas = delta["characters"]
        assert any(
            d["name"] == "Thrain" and d.get("hp") == 8
            for d in char_deltas
        )

    def test_detects_location_change(self, base_state: GameState):
        """Location change appears in delta."""
        before = snapshot_state(base_state)
        base_state.location = "The dark cave"
        after = snapshot_state(base_state)

        delta = compute_state_delta(before, after)

        assert "location" in delta
        assert delta["location"] == "The dark cave"

    def test_detects_quest_log_change(self, base_state: GameState):
        """Quest status change appears in delta."""
        before = snapshot_state(base_state)
        base_state.quest_log["Find the merchant"] = "completed"
        after = snapshot_state(base_state)

        delta = compute_state_delta(before, after)

        assert "quests" in delta
        assert delta["quests"]["Find the merchant"] == "completed"

    def test_detects_inventory_addition(self, base_state: GameState):
        """Adding an item to inventory appears in delta."""
        before = snapshot_state(base_state)
        base_state.characters[0].inventory.unstructured.append("Sword")
        after = snapshot_state(base_state)

        delta = compute_state_delta(before, after)

        assert "inventory" in delta
        assert any(
            entry.get("item") == "Sword" and entry.get("action") == "added"
            for entry in delta["inventory"]
        )

    def test_detects_inventory_removal(self, base_state: GameState):
        """Removing an item from inventory appears in delta."""
        base_state.characters[0].inventory.unstructured.append("Torch")
        before = snapshot_state(base_state)
        base_state.characters[0].inventory.unstructured.remove("Torch")
        after = snapshot_state(base_state)

        delta = compute_state_delta(before, after)

        assert "inventory" in delta
        assert any(
            entry.get("item") == "Torch" and entry.get("action") == "removed"
            for entry in delta["inventory"]
        )

    def test_detects_multiple_simultaneous_changes(self, base_state: GameState):
        """Multiple changes in one turn all appear in the delta."""
        before = snapshot_state(base_state)

        base_state.characters[0].hp = 5
        base_state.location = "The dungeon"
        base_state.quest_log["Slay the dragon"] = "active"

        after = snapshot_state(base_state)
        delta = compute_state_delta(before, after)

        assert "characters" in delta
        assert "location" in delta
        assert "quests" in delta


# ===========================================================================
# Part 1b: snapshot_state captures expected fields
# ===========================================================================


class TestSnapshotState:
    """Verify snapshot_state() captures all client-relevant fields."""

    def test_snapshot_captures_character_hp(self, base_state: GameState):
        """Snapshot includes character name, hp, and max_hp."""
        snap = snapshot_state(base_state)

        assert "characters" in snap
        assert len(snap["characters"]) == 1
        assert snap["characters"][0]["name"] == "Thrain"
        assert snap["characters"][0]["hp"] == 12
        assert snap["characters"][0]["max_hp"] == 12

    def test_snapshot_captures_location(self, base_state: GameState):
        """Snapshot includes current location."""
        snap = snapshot_state(base_state)
        assert snap["location"] == "The crossroads"

    def test_snapshot_captures_quest_log(self, base_state: GameState):
        """Snapshot includes quest log."""
        snap = snapshot_state(base_state)
        assert snap["quest_log"] == {"Find the merchant": "active"}

    def test_snapshot_captures_inventory(self, base_state: GameState):
        """Snapshot includes character inventory items."""
        base_state.characters[0].inventory.unstructured.append("Potion")
        snap = snapshot_state(base_state)

        assert "characters" in snap
        assert "Potion" in snap["characters"][0]["inventory"]


# ===========================================================================
# Part 2: Delta Attachment (integration tests)
# ===========================================================================


class TestDeltaAttachment:
    """Integration tests: server messages include state_delta when state changes."""

    def test_narration_includes_state_delta_after_change(self, base_state: GameState):
        """NARRATION payload should include state_delta when state changed."""
        before = snapshot_state(base_state)

        # Simulate state change during narration
        base_state.location = "A dark forest"
        after = snapshot_state(base_state)
        delta = compute_state_delta(before, after)

        # Build a NARRATION message with delta attached
        payload = {"text": "You enter a dark forest.", "state_delta": delta}
        msg = GameMessage(type=MessageType.NARRATION, payload=payload)

        assert "state_delta" in msg.payload
        assert msg.payload["state_delta"] != {}
        assert msg.payload["state_delta"]["location"] == "A dark forest"

    def test_turn_status_includes_state_delta(self, base_state: GameState):
        """TURN_STATUS payload should include state_delta when state changed."""
        before = snapshot_state(base_state)

        base_state.characters[0].hp = 10
        after = snapshot_state(base_state)
        delta = compute_state_delta(before, after)

        payload = {"active_player": "player1", "state_delta": delta}
        msg = GameMessage(type=MessageType.TURN_STATUS, payload=payload)

        assert "state_delta" in msg.payload
        assert msg.payload["state_delta"] != {}

    def test_no_state_delta_when_unchanged(self, base_state: GameState):
        """When state hasn't changed, state_delta should be empty or absent."""
        snap = snapshot_state(base_state)
        delta = compute_state_delta(snap, snap)

        payload = {"text": "Nothing happens.", "state_delta": delta}
        msg = GameMessage(type=MessageType.NARRATION, payload=payload)

        assert msg.payload["state_delta"] == {}
