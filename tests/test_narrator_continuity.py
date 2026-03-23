"""Tests for narrator continuity drift detection and correction feedback.

Story 32-17: Narrator continuity drift — state validation feedback to narrator context
TDD RED — defines the interface for state validation that catches narrator contradictions.

Acceptance criteria:
  AC1: State validation layer validates narrator output against GameState
  AC2: Contradictions detected (dead NPCs as alive, wrong locations, invalid inventory, wrong time)
  AC3: Validation feedback automatically injected into subsequent narrator prompts
  AC4: Narrator receives correction context on next turn
  AC5: Tests cover all contradiction types with assertion feedback
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.npc import NPC, NPCRegistry
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_state(**overrides) -> GameState:
    """Build a minimal GameState with sensible defaults for testing."""
    defaults = dict(
        location="The Rusty Tankard",
        time_of_day="evening",
        characters=[
            Character(
                name="Kael",
                race="human",
                char_class="ranger",
                hp=20,
                max_hp=20,
            ),
        ],
        npc_registry=NPCRegistry(
            npcs=[
                NPC(id="old_marta", name="Old Marta", role="barkeep", hp=10, max_hp=10),
                NPC(id="captain_voss", name="Captain Voss", role="guard", hp=0, max_hp=15),
            ]
        ),
    )
    defaults.update(overrides)
    return GameState(**defaults)


# ---------------------------------------------------------------------------
# AC1: StateValidator exists and validates narrator output against GameState
# ---------------------------------------------------------------------------


class TestStateValidatorInterface:
    """AC1: A validator compares narrator output against game state."""

    def test_import_validator(self):
        """The validator module and class can be imported."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        assert validator is not None

    def test_validate_returns_result(self):
        """validate() accepts narrator text + GameState and returns a result."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator, ValidationResult

        validator = NarratorStateValidator()
        state = _make_state()
        result = validator.validate("The evening wind blows through the Rusty Tankard.", state)
        assert isinstance(result, ValidationResult)

    def test_clean_output_has_no_contradictions(self):
        """Narrator text consistent with state produces zero contradictions."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state()
        result = validator.validate(
            "The evening light filters through the Rusty Tankard's windows.",
            state,
        )
        assert result.is_clean
        assert len(result.contradictions) == 0


# ---------------------------------------------------------------------------
# AC2: Contradiction detection — location
# ---------------------------------------------------------------------------


class TestLocationContradiction:
    """AC2: Detect when narrator mentions wrong location."""

    def test_wrong_location_detected(self):
        """Narrator says party is in the wrong place."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state(location="The Rusty Tankard")
        result = validator.validate(
            "You step into the Crystal Caverns, the stalactites glittering above.",
            state,
        )
        assert not result.is_clean
        location_issues = [c for c in result.contradictions if c.category == "location"]
        assert len(location_issues) >= 1

    def test_location_contradiction_includes_correct_value(self):
        """The contradiction carries the actual game-state location."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state(location="The Rusty Tankard")
        result = validator.validate(
            "The market square bustles with activity around you.",
            state,
        )
        location_issues = [c for c in result.contradictions if c.category == "location"]
        assert any("Rusty Tankard" in c.expected for c in location_issues)


# ---------------------------------------------------------------------------
# AC2: Contradiction detection — dead NPCs mentioned as alive
# ---------------------------------------------------------------------------


class TestDeadNPCContradiction:
    """AC2: Detect when narrator references a dead NPC as alive/active."""

    def test_dead_npc_mentioned_as_alive(self):
        """Captain Voss has 0 HP but narrator describes them acting."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state()
        result = validator.validate(
            "Captain Voss steps forward and draws his sword, blocking your path.",
            state,
        )
        assert not result.is_clean
        npc_issues = [c for c in result.contradictions if c.category == "dead_npc"]
        assert len(npc_issues) >= 1
        assert any("Captain Voss" in c.detail for c in npc_issues)

    def test_alive_npc_no_contradiction(self):
        """Old Marta has full HP — mentioning her is fine."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state()
        result = validator.validate(
            "Old Marta slides a tankard of ale across the bar toward you.",
            state,
        )
        dead_issues = [c for c in result.contradictions if c.category == "dead_npc"]
        assert len(dead_issues) == 0


# ---------------------------------------------------------------------------
# AC2: Contradiction detection — inventory
# ---------------------------------------------------------------------------


class TestInventoryContradiction:
    """AC2: Detect when narrator references items not in player inventory."""

    def test_item_not_in_inventory(self):
        """Narrator says player uses an item they don't have."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        state = _make_state()
        state.characters[0].inventory.unstructured = ["worn leather boots", "copper coin"]

        validator = NarratorStateValidator()
        result = validator.validate(
            "You pull the enchanted silver blade from your belt and strike.",
            state,
        )
        assert not result.is_clean
        inv_issues = [c for c in result.contradictions if c.category == "inventory"]
        assert len(inv_issues) >= 1

    def test_item_in_inventory_no_contradiction(self):
        """Narrator references an item the player actually has — no issue."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        state = _make_state()
        state.characters[0].inventory.unstructured = ["iron shortsword", "healing potion"]

        validator = NarratorStateValidator()
        result = validator.validate(
            "You draw your iron shortsword and take a defensive stance.",
            state,
        )
        inv_issues = [c for c in result.contradictions if c.category == "inventory"]
        assert len(inv_issues) == 0


# ---------------------------------------------------------------------------
# AC2: Contradiction detection — time of day
# ---------------------------------------------------------------------------


class TestTimeOfDayContradiction:
    """AC2: Detect when narrator describes wrong time of day."""

    def test_wrong_time_detected(self):
        """State says evening but narrator describes morning sun."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state(time_of_day="evening")
        result = validator.validate(
            "The morning sun rises over the hills as you begin your journey.",
            state,
        )
        assert not result.is_clean
        time_issues = [c for c in result.contradictions if c.category == "time_of_day"]
        assert len(time_issues) >= 1

    def test_correct_time_no_contradiction(self):
        """State says evening and narrator matches — no issue."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state(time_of_day="evening")
        result = validator.validate(
            "The evening sky darkens as torches are lit along the street.",
            state,
        )
        time_issues = [c for c in result.contradictions if c.category == "time_of_day"]
        assert len(time_issues) == 0


# ---------------------------------------------------------------------------
# AC3/AC4: Correction feedback formatting
# ---------------------------------------------------------------------------


class TestCorrectionFeedback:
    """AC3/AC4: Contradictions produce correction text for narrator context."""

    def test_format_corrections_returns_string(self):
        """format_corrections() produces a string block for prompt injection."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state(location="The Rusty Tankard")
        result = validator.validate(
            "Captain Voss greets you at the Crystal Caverns entrance.",
            state,
        )
        assert not result.is_clean
        correction_text = result.format_corrections()
        assert isinstance(correction_text, str)
        assert len(correction_text) > 0

    def test_corrections_mention_actual_state(self):
        """Correction text includes what the game state actually says."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state(location="The Rusty Tankard")
        result = validator.validate(
            "You find yourself in the Whispering Woods.",
            state,
        )
        correction_text = result.format_corrections()
        assert "Rusty Tankard" in correction_text

    def test_dead_npc_correction_mentions_status(self):
        """Correction for dead NPC explains they are dead/incapacitated."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state()
        result = validator.validate(
            "Captain Voss nods approvingly at your plan.",
            state,
        )
        correction_text = result.format_corrections()
        assert "Captain Voss" in correction_text
        # Should mention death/incapacitation
        assert any(
            word in correction_text.lower()
            for word in ("dead", "incapacitated", "fallen", "0 hp")
        )

    def test_clean_result_returns_empty_corrections(self):
        """No contradictions → empty correction string."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state()
        result = validator.validate(
            "The evening wind rustles through the Rusty Tankard.",
            state,
        )
        assert result.format_corrections() == ""


# ---------------------------------------------------------------------------
# AC5: Contradiction model structure
# ---------------------------------------------------------------------------


class TestContradictionModel:
    """AC5: Contradiction objects carry structured data for each issue."""

    def test_contradiction_has_required_fields(self):
        """Each contradiction has category, detail, and expected fields."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state(location="The Rusty Tankard")
        result = validator.validate(
            "Captain Voss waves to you from across the Crystal Caverns.",
            state,
        )
        assert len(result.contradictions) >= 1
        for c in result.contradictions:
            assert hasattr(c, "category")
            assert hasattr(c, "detail")
            assert hasattr(c, "expected")
            assert c.category in ("location", "dead_npc", "inventory", "time_of_day")

    def test_multiple_contradictions_in_single_output(self):
        """A single narrator output can trigger multiple contradiction types."""
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        validator = NarratorStateValidator()
        state = _make_state(location="The Rusty Tankard", time_of_day="evening")
        result = validator.validate(
            "The morning sun shines on the Crystal Caverns as Captain Voss draws his blade.",
            state,
        )
        categories = {c.category for c in result.contradictions}
        assert len(categories) >= 2
