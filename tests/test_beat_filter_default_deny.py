"""Tests for beat filter default-deny — Story 38-2.

The beat filter currently defaults to `return True` (line 68), allowing every
narrative beat that doesn't match a skip pattern to trigger image generation.
This causes excessive renders on quiet narration.

The fix: invert to default-deny.  Only beats matching explicit allow patterns
(location change, combat, NPC intro, dramatic action) should trigger renders.
Everything else is suppressed.

Acceptance criteria:
  AC1: Same-location quiet narration → should_generate() returns False
  AC2: Location change → returns True (allow)
  AC3: Combat active → returns True (allow)
  AC4: NPC introduction → returns True (allow)
  AC5: Inventory/meta text → returns False (existing skip, must not regress)
  AC6: Generic ambient narration → returns False (new default-deny)
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.state import CombatState, GameState
from sidequest.renderer.beat_filter import should_generate


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _state(**overrides) -> GameState:
    """Build a GameState with sensible defaults."""
    defaults = {
        "characters": [Character(name="Brokk", description="A dwarf smith")],
        "location": "forest clearing",
        "time_of_day": "dusk",
    }
    defaults.update(overrides)
    return GameState(**defaults)


# ---------------------------------------------------------------------------
# AC1: Same-location quiet narration → deny
# ---------------------------------------------------------------------------


class TestSameLocationQuietDeny:
    """Quiet narration at the same location must NOT trigger renders."""

    def test_wind_blows_same_location(self):
        """Ambient description with no dramatic content → deny."""
        state = _state(location="forest clearing")
        result = should_generate(
            "The wind blows gently through the trees. Leaves rustle overhead.",
            state,
            previous_location="forest clearing",
        )
        assert result is False, "Ambient narration at same location should not render"

    def test_sitting_quietly(self):
        state = _state(location="tavern")
        result = should_generate(
            "You sit quietly by the fire, warming your hands.",
            state,
            previous_location="tavern",
        )
        assert result is False, "Quiet scene at same location should not render"

    def test_nothing_happens(self):
        state = _state(location="camp")
        result = should_generate(
            "Nothing stirs. The night is calm and uneventful.",
            state,
            previous_location="camp",
        )
        assert result is False, "Uneventful narration should not render"

    def test_looking_around(self):
        """Generic 'look around' narration — no dramatic markers."""
        state = _state(location="dungeon corridor")
        result = should_generate(
            "You glance around the corridor. The stone walls are damp and cold.",
            state,
            previous_location="dungeon corridor",
        )
        assert result is False, "Looking around with no drama should not render"

    def test_waiting(self):
        state = _state(location="gate")
        result = should_generate(
            "You wait patiently. Time passes slowly.",
            state,
            previous_location="gate",
        )
        assert result is False, "Waiting narration should not render"


# ---------------------------------------------------------------------------
# AC2: Location change → allow
# ---------------------------------------------------------------------------


class TestLocationChangeAllow:
    """Location changes must ALWAYS trigger renders."""

    def test_enter_tavern_from_forest(self):
        state = _state(location="tavern")
        result = should_generate(
            "You push open the heavy wooden door and step inside the tavern.",
            state,
            previous_location="forest clearing",
        )
        assert result is True, "Location change should trigger render"

    def test_exit_to_street(self):
        state = _state(location="market street")
        result = should_generate(
            "You step outside into the bright morning light.",
            state,
            previous_location="tavern",
        )
        assert result is True, "Location change should trigger render"

    def test_location_change_even_with_mundane_text(self):
        """Location change overrides mundane text content."""
        state = _state(location="cellar")
        result = should_generate(
            "You walk down the stairs.",
            state,
            previous_location="kitchen",
        )
        assert result is True, "Location change should render even with plain text"

    def test_first_location_no_previous(self):
        """First turn with no previous location — this is a new scene."""
        state = _state(location="tavern")
        result = should_generate(
            "You find yourself in a dimly lit tavern.",
            state,
            previous_location=None,
        )
        # First turn with a set location but no previous — should render the
        # opening scene. The current code only triggers on location *change*
        # (previous != current), so this is a judgment call for the fix.
        # We mark this as allow to ensure the opening scene renders.
        assert result is True, "First scene should render even without previous location"


# ---------------------------------------------------------------------------
# AC3: Combat active → allow
# ---------------------------------------------------------------------------


class TestCombatAllow:
    """Active combat must ALWAYS trigger renders."""

    def test_combat_triggers_render(self):
        state = _state(combat=CombatState(in_combat=True))
        result = should_generate(
            "The goblin lunges at you with a rusty blade!",
            state,
            previous_location="forest clearing",
        )
        assert result is True, "Combat should trigger render"

    def test_combat_overrides_same_location(self):
        """Combat triggers render even at the same location."""
        state = _state(location="arena", combat=CombatState(in_combat=True))
        result = should_generate(
            "You dodge the attack and counter-strike.",
            state,
            previous_location="arena",
        )
        assert result is True, "Combat should render regardless of location"

    def test_combat_overrides_mundane_text(self):
        """Even boring text during combat should render (tactical context)."""
        state = _state(combat=CombatState(in_combat=True))
        result = should_generate(
            "You look around the room.",
            state,
            previous_location=None,
        )
        assert result is True, "Active combat should always trigger render"


# ---------------------------------------------------------------------------
# AC4: NPC introduction → allow
# ---------------------------------------------------------------------------


class TestNpcIntroAllow:
    """Significant NPC introductions should trigger renders."""

    def test_cloaked_figure_emerges(self):
        state = _state()
        result = should_generate(
            "A cloaked figure emerges from the shadows, their face hidden beneath a deep hood.",
            state,
            previous_location="forest clearing",
        )
        assert result is True, "NPC emergence should trigger render"

    def test_stranger_appears(self):
        state = _state()
        result = should_generate(
            "A stranger appears at the doorway, tall and imposing.",
            state,
            previous_location="forest clearing",
        )
        assert result is True, "Stranger appearing should trigger render"

    def test_figure_steps_forward(self):
        state = _state()
        result = should_generate(
            "A tall figure steps forward from the crowd and introduces herself.",
            state,
            previous_location="forest clearing",
        )
        assert result is True, "NPC stepping forward should trigger render"

    def test_mysterious_arrival(self):
        state = _state()
        result = should_generate(
            "A mysterious woman announces her presence with a sharp whistle.",
            state,
            previous_location="forest clearing",
        )
        assert result is True, "Mysterious announcement should trigger render"


# ---------------------------------------------------------------------------
# AC5: Inventory/meta text → deny (existing skip, regression guard)
# ---------------------------------------------------------------------------


class TestInventoryMetaDeny:
    """Inventory management and meta text must remain denied."""

    def test_pick_up_item(self):
        state = _state()
        result = should_generate(
            "You pick up the rusty key and add it to your inventory.",
            state,
            previous_location="forest clearing",
        )
        assert result is False, "Inventory pickup should not render"

    def test_equip_item(self):
        state = _state()
        result = should_generate(
            "You equip the leather armor and store the old tunic.",
            state,
            previous_location="forest clearing",
        )
        assert result is False, "Equipment change should not render"

    def test_game_save(self):
        state = _state()
        result = should_generate(
            "Game saved. Your progress has been recorded.",
            state,
            previous_location="forest clearing",
        )
        assert result is False, "Save notification should not render"

    def test_orders_another_round(self):
        state = _state(location="tavern")
        result = should_generate(
            "The barkeep nods and orders another round of ale.",
            state,
            previous_location="tavern",
        )
        assert result is False, "Mundane tavern action should not render"


# ---------------------------------------------------------------------------
# AC6: Generic ambient narration → deny (the new default-deny behavior)
# ---------------------------------------------------------------------------


class TestGenericNarrationDeny:
    """Generic narration with no dramatic markers must be denied under
    the new default-deny policy. These are the tests that fail with
    the current `return True` default on line 68."""

    def test_wind_blows(self):
        """The canonical 'the wind blows' case from the bug report."""
        state = _state()
        result = should_generate(
            "The wind blows across the open field.",
            state,
            previous_location="forest clearing",
        )
        assert result is False, "Generic ambient narration should not render"

    def test_birds_singing(self):
        state = _state()
        result = should_generate(
            "Birds sing in the distance. The morning air is crisp.",
            state,
            previous_location="forest clearing",
        )
        assert result is False, "Ambient nature description should not render"

    def test_thinking(self):
        state = _state()
        result = should_generate(
            "You ponder your next move, weighing the options carefully.",
            state,
            previous_location="forest clearing",
        )
        assert result is False, "Internal thought narration should not render"

    def test_smelling_food(self):
        state = _state(location="tavern")
        result = should_generate(
            "The smell of roasted meat fills the air.",
            state,
            previous_location="tavern",
        )
        assert result is False, "Sensory ambient narration should not render"

    def test_torch_flickers(self):
        state = _state(location="dungeon")
        result = should_generate(
            "The torch on the wall flickers, casting dancing shadows.",
            state,
            previous_location="dungeon",
        )
        assert result is False, "Minor atmospheric detail should not render"

    def test_empty_text(self):
        state = _state()
        result = should_generate("", state, previous_location=None)
        assert result is False, "Empty text should not render"

    def test_whitespace_only(self):
        state = _state()
        result = should_generate("   \n  ", state, previous_location=None)
        assert result is False, "Whitespace-only text should not render"


# ---------------------------------------------------------------------------
# Edge cases: dialogue filtering
# ---------------------------------------------------------------------------


class TestDialogueFiltering:
    """Dialogue-heavy text should be denied (existing behavior)."""

    def test_mostly_dialogue(self):
        state = _state(location="tavern")
        text = (
            '"Hello there, traveler," the innkeeper says. '
            '"Would you like a room for the night?" '
            '"Yes please," you reply. "How much?"'
        )
        result = should_generate(text, state, previous_location="tavern")
        assert result is False, "Dialogue-heavy text should not render"

    def test_dialogue_with_dramatic_intro(self):
        """Dialogue that also has NPC intro patterns should still render."""
        state = _state()
        text = (
            'A cloaked stranger emerges from the shadows. '
            '"I have been waiting for you," the figure says.'
        )
        result = should_generate(text, state, previous_location="forest clearing")
        assert result is True, "NPC intro should override dialogue content"


# ---------------------------------------------------------------------------
# Priority allows override skip patterns (Granny review fix)
# ---------------------------------------------------------------------------


class TestPriorityAllowOverridesSkip:
    """Combat and location changes must render even when text has skip keywords."""

    def test_combat_with_pickup_keyword(self):
        """Combat text containing 'picks up' should still render."""
        state = _state(combat=CombatState(in_combat=True))
        text = "Brokk picks up the fallen sword and swings at the orc."
        result = should_generate(text, state, previous_location="arena")
        assert result is True, "Combat should override skip patterns"

    def test_combat_with_equip_keyword(self):
        """Combat text containing 'equips' should still render."""
        state = _state(combat=CombatState(in_combat=True))
        text = "The warrior equips a shield mid-combat and braces for impact."
        result = should_generate(text, state, previous_location="arena")
        assert result is True, "Combat should override skip patterns"

    def test_location_change_with_pickup_keyword(self):
        """Location change text containing 'pick up' should still render."""
        state = _state(location="dungeon")
        text = "You pick up the rusty key as you enter the dungeon."
        result = should_generate(text, state, previous_location="corridor")
        assert result is True, "Location change should override skip patterns"

    def test_location_change_with_inventory_keyword(self):
        """Location change text mentioning inventory should still render."""
        state = _state(location="market square")
        text = "You add the merchant's map to your inventory as you arrive at the market square."
        result = should_generate(text, state, previous_location="side street")
        assert result is True, "Location change should override skip patterns"

    def test_first_scene_with_skip_keyword(self):
        """First scene (no previous location) with skip keyword should still render."""
        state = _state(location="tavern")
        text = "You pick up your ale and survey the crowded tavern."
        result = should_generate(text, state, previous_location=None)
        assert result is True, "First scene should override skip patterns"
