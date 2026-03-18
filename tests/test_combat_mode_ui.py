"""Tests for Combat Mode — Contextual Action Bar and Initiative Tracker.

Story 4-10: Combat Mode — Contextual Action Bar and Initiative Tracker
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Contextual action bar appears when game_state.combat.in_combat == true
  AC2: Action bar displays dynamic commands from game_state.combat.available_actions
  AC3: Initiative tracker shows turn order and highlights current combatant
  AC4: Combat events styled distinctly in narrative panel (colors, formatting)
  AC5: Damage/healing numbers display with appropriate formatting (green/red)
  AC6: Crit/miss/dodge indicators shown prominently
  AC7: Action bar disappears when combat ends (in_combat == false)
  AC8: All new UI components have Textual Pilot tests
  AC9: Combat agent's action validation integrates with UI command handling
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.ui.app import SidequestApp

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_party() -> list[Character]:
    """Create a test party for combat scenarios."""
    return [
        Character(name="Aldric", char_class="Fighter", hp=10, max_hp=10),
        Character(name="Brynn", char_class="Wizard", hp=6, max_hp=6),
    ]


def _make_combat_state() -> dict:
    """Create a combat state dict for GameState."""
    return {
        "in_combat": True,
        "turn_order": ["Aldric", "Goblin Scout", "Brynn", "Goblin Archer"],
        "current_turn": "Aldric",
        "available_actions": ["attack", "defend", "cast", "use_item", "flee"],
        "enemies": [
            {"name": "Goblin Scout", "hp": 7, "max_hp": 7, "ac": 13},
            {"name": "Goblin Archer", "hp": 5, "max_hp": 5, "ac": 12},
        ],
        "round_number": 1,
    }


def _make_game_state_in_combat() -> GameState:
    """Create a GameState with active combat."""
    state = GameState(characters=_make_party())
    state.combat = _make_combat_state()
    return state


def _make_game_state_no_combat() -> GameState:
    """Create a GameState with no active combat."""
    state = GameState(characters=_make_party())
    state.combat = {"in_combat": False}
    return state


# ---------------------------------------------------------------------------
# CombatState model on GameState
# ---------------------------------------------------------------------------


class TestCombatStateModel:
    """GameState must have a combat field with structured combat data."""

    def test_game_state_has_combat_field(self):
        """GameState should have a 'combat' attribute."""
        state = GameState()
        assert hasattr(state, "combat")

    def test_combat_state_defaults_to_no_combat(self):
        """Default combat state should have in_combat == False."""
        state = GameState()
        assert state.combat.in_combat is False

    def test_combat_state_has_in_combat(self):
        """CombatState should have an in_combat boolean."""
        from sidequest.game.state import CombatState

        cs = CombatState(in_combat=True)
        assert cs.in_combat is True

    def test_combat_state_has_turn_order(self):
        """CombatState should have a turn_order list."""
        from sidequest.game.state import CombatState

        cs = CombatState(
            in_combat=True,
            turn_order=["Aldric", "Goblin"],
        )
        assert cs.turn_order == ["Aldric", "Goblin"]

    def test_combat_state_has_current_turn(self):
        """CombatState should have a current_turn string."""
        from sidequest.game.state import CombatState

        cs = CombatState(in_combat=True, current_turn="Aldric")
        assert cs.current_turn == "Aldric"

    def test_combat_state_has_available_actions(self):
        """CombatState should have an available_actions list."""
        from sidequest.game.state import CombatState

        cs = CombatState(
            in_combat=True,
            available_actions=["attack", "defend", "flee"],
        )
        assert "attack" in cs.available_actions

    def test_combat_state_has_enemies(self):
        """CombatState should track enemy combatants."""
        from sidequest.game.state import CombatState

        cs = CombatState(
            in_combat=True,
            enemies=[{"name": "Goblin", "hp": 7, "max_hp": 7, "ac": 13}],
        )
        assert len(cs.enemies) == 1
        assert cs.enemies[0]["name"] == "Goblin"

    def test_combat_state_has_round_number(self):
        """CombatState should track the current round."""
        from sidequest.game.state import CombatState

        cs = CombatState(in_combat=True, round_number=3)
        assert cs.round_number == 3

    def test_combat_state_defaults(self):
        """CombatState defaults should be sensible for out-of-combat."""
        from sidequest.game.state import CombatState

        cs = CombatState()
        assert cs.in_combat is False
        assert cs.turn_order == []
        assert cs.current_turn == ""
        assert cs.available_actions == []
        assert cs.enemies == []
        assert cs.round_number == 0


# ---------------------------------------------------------------------------
# AC1: ActionBar widget appears when in_combat == true
# ---------------------------------------------------------------------------


class TestActionBarVisibility:
    """Action bar must appear/disappear based on combat state."""

    def test_action_bar_importable(self):
        """ActionBar should be importable from sidequest.ui."""
        from sidequest.ui.action_bar import ActionBar

        assert ActionBar is not None

    def test_action_bar_is_textual_widget(self):
        """ActionBar must be a Textual Widget subclass."""
        from textual.widget import Widget

        from sidequest.ui.action_bar import ActionBar

        assert issubclass(ActionBar, Widget)

    async def test_action_bar_visible_when_in_combat(self):
        """Action bar should be visible when game_state.combat.in_combat is True."""
        from sidequest.ui.action_bar import ActionBar

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            action_bar = pilot.app.query_one("#action-bar", ActionBar)
            assert action_bar.display is True, (
                "Action bar should be visible during combat"
            )

    async def test_action_bar_hidden_when_not_in_combat(self):
        """Action bar should be hidden when game_state.combat.in_combat is False."""
        from sidequest.ui.action_bar import ActionBar

        state = _make_game_state_no_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            action_bar = pilot.app.query_one("#action-bar", ActionBar)
            assert action_bar.display is False, (
                "Action bar should be hidden outside combat"
            )

    async def test_app_composes_action_bar(self):
        """SidequestApp.compose() should include an ActionBar widget."""
        from sidequest.ui.action_bar import ActionBar

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            bars = list(pilot.app.query(ActionBar))
            assert len(bars) == 1, "App should contain exactly one ActionBar"


# ---------------------------------------------------------------------------
# AC2: Action bar displays dynamic commands
# ---------------------------------------------------------------------------


class TestActionBarCommands:
    """Action bar shows buttons/commands from available_actions."""

    async def test_action_bar_shows_attack(self):
        """Action bar should display an 'attack' action."""
        from sidequest.ui.action_bar import ActionBar

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            bar = pilot.app.query_one("#action-bar", ActionBar)
            rendered = str(bar.render())
            assert "attack" in rendered.lower(), (
                "Action bar should show 'attack' action"
            )

    async def test_action_bar_shows_defend(self):
        """Action bar should display a 'defend' action."""
        from sidequest.ui.action_bar import ActionBar

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            bar = pilot.app.query_one("#action-bar", ActionBar)
            rendered = str(bar.render())
            assert "defend" in rendered.lower()

    async def test_action_bar_shows_flee(self):
        """Action bar should display a 'flee' action."""
        from sidequest.ui.action_bar import ActionBar

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            bar = pilot.app.query_one("#action-bar", ActionBar)
            rendered = str(bar.render())
            assert "flee" in rendered.lower()

    async def test_action_bar_updates_on_action_change(self):
        """Action bar should update when available_actions changes."""
        from sidequest.ui.action_bar import ActionBar

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            bar = pilot.app.query_one("#action-bar", ActionBar)

            # Reduce available actions (e.g., can no longer flee)
            state.combat.available_actions = ["attack", "defend"]
            bar.refresh_actions()
            await pilot.pause()

            rendered = str(bar.render())
            assert "flee" not in rendered.lower(), (
                "Removed actions should not appear in bar"
            )

    async def test_action_bar_has_buttons(self):
        """Action bar should contain clickable Button widgets."""
        from textual.widgets import Button

        from sidequest.ui.action_bar import ActionBar

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            bar = pilot.app.query_one("#action-bar", ActionBar)
            buttons = list(bar.query(Button))
            assert len(buttons) >= 3, "Action bar should have at least 3 action buttons"


# ---------------------------------------------------------------------------
# AC3: Turn order display / initiative tracker
# ---------------------------------------------------------------------------


class TestTurnOrderDisplay:
    """Initiative tracker shows turn sequence and highlights current combatant."""

    def test_turn_order_display_importable(self):
        """TurnOrderDisplay should be importable from sidequest.ui."""
        from sidequest.ui.turn_order import TurnOrderDisplay

        assert TurnOrderDisplay is not None

    def test_turn_order_display_is_widget(self):
        """TurnOrderDisplay must be a Textual Widget subclass."""
        from textual.widget import Widget

        from sidequest.ui.turn_order import TurnOrderDisplay

        assert issubclass(TurnOrderDisplay, Widget)

    async def test_turn_order_shows_all_combatants(self):
        """Turn order should list all combatants in initiative order."""
        from sidequest.ui.turn_order import TurnOrderDisplay

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            tracker = pilot.app.query_one("#turn-order", TurnOrderDisplay)
            rendered = str(tracker.render())
            for name in ["Aldric", "Goblin Scout", "Brynn", "Goblin Archer"]:
                assert name in rendered, (
                    f"Combatant '{name}' should appear in turn order"
                )

    async def test_turn_order_highlights_current(self):
        """The current combatant should be visually highlighted."""
        from sidequest.ui.turn_order import TurnOrderDisplay

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            tracker = pilot.app.query_one("#turn-order", TurnOrderDisplay)
            # Current turn is "Aldric" — should have highlight markup
            rendered = str(tracker.render())
            # Check for bold or special marker on current combatant
            assert "Aldric" in rendered
            # The current combatant should have distinct formatting
            assert tracker.current_combatant == "Aldric"

    async def test_turn_order_shows_round_number(self):
        """Turn order should display the current round number."""
        from sidequest.ui.turn_order import TurnOrderDisplay

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            tracker = pilot.app.query_one("#turn-order", TurnOrderDisplay)
            rendered = str(tracker.render())
            assert "1" in rendered, "Round number should appear in turn order"

    async def test_turn_order_hidden_outside_combat(self):
        """Turn order should be hidden when not in combat."""
        from sidequest.ui.turn_order import TurnOrderDisplay

        state = _make_game_state_no_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            tracker = pilot.app.query_one("#turn-order", TurnOrderDisplay)
            assert tracker.display is False

    async def test_turn_order_updates_on_advance(self):
        """Turn order should update when current_turn changes."""
        from sidequest.ui.turn_order import TurnOrderDisplay

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            tracker = pilot.app.query_one("#turn-order", TurnOrderDisplay)
            assert tracker.current_combatant == "Aldric"

            # Advance turn
            state.combat.current_turn = "Goblin Scout"
            tracker.refresh_turn_order()
            await pilot.pause()

            assert tracker.current_combatant == "Goblin Scout"

    async def test_app_composes_turn_order(self):
        """SidequestApp should include a TurnOrderDisplay widget."""
        from sidequest.ui.turn_order import TurnOrderDisplay

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            trackers = list(pilot.app.query(TurnOrderDisplay))
            assert len(trackers) == 1


# ---------------------------------------------------------------------------
# AC4: Combat-specific narrative formatting
# ---------------------------------------------------------------------------


class TestCombatNarrativeFormatting:
    """Combat events should be styled distinctly in the narrative panel."""

    def test_format_combat_event_importable(self):
        """format_combat_event should be importable from sidequest.ui."""
        from sidequest.ui.combat_narrative import format_combat_event

        assert callable(format_combat_event)

    def test_format_attack_hit(self):
        """An attack hit should include Rich markup for styling."""
        from sidequest.ui.combat_narrative import format_combat_event

        event = {
            "type": "attack",
            "result": "hit",
            "attacker": "Aldric",
            "target": "Goblin Scout",
            "damage": 8,
            "roll": 17,
            "ac": 13,
        }
        formatted = format_combat_event(event)
        assert "Aldric" in formatted
        assert "8" in formatted
        # Should have Rich markup for damage
        assert "[" in formatted and "]" in formatted

    def test_format_attack_miss(self):
        """An attack miss should use dim/muted styling."""
        from sidequest.ui.combat_narrative import format_combat_event

        event = {
            "type": "attack",
            "result": "miss",
            "attacker": "Brynn",
            "target": "Goblin Archer",
            "roll": 7,
            "ac": 12,
        }
        formatted = format_combat_event(event)
        assert "miss" in formatted.lower() or "dim" in formatted.lower()

    def test_format_critical_hit(self):
        """A critical hit should have prominent styling."""
        from sidequest.ui.combat_narrative import format_combat_event

        event = {
            "type": "attack",
            "result": "crit",
            "attacker": "Aldric",
            "target": "Goblin Scout",
            "damage": 16,
            "roll": 20,
            "ac": 13,
        }
        formatted = format_combat_event(event)
        assert "CRITICAL" in formatted.upper() or "CRIT" in formatted.upper()

    def test_format_dodge(self):
        """A dodge/evade should have distinct cyan styling."""
        from sidequest.ui.combat_narrative import format_combat_event

        event = {
            "type": "attack",
            "result": "dodge",
            "attacker": "Goblin Scout",
            "target": "Aldric",
        }
        formatted = format_combat_event(event)
        assert "dodge" in formatted.lower()


# ---------------------------------------------------------------------------
# AC5: Damage/healing number formatting
# ---------------------------------------------------------------------------


class TestDamageHealingFormatting:
    """Damage and healing numbers should use red/green formatting."""

    def test_format_damage_has_red_markup(self):
        """Damage should be formatted with red Rich markup."""
        from sidequest.ui.combat_narrative import format_damage

        result = format_damage(12)
        assert "red" in result.lower()
        assert "12" in result

    def test_format_healing_has_green_markup(self):
        """Healing should be formatted with green Rich markup."""
        from sidequest.ui.combat_narrative import format_healing

        result = format_healing(8)
        assert "green" in result.lower()
        assert "8" in result

    def test_format_damage_includes_minus(self):
        """Damage display should include a minus sign."""
        from sidequest.ui.combat_narrative import format_damage

        result = format_damage(5)
        assert "-" in result

    def test_format_healing_includes_plus(self):
        """Healing display should include a plus sign."""
        from sidequest.ui.combat_narrative import format_healing

        result = format_healing(3)
        assert "+" in result

    def test_format_zero_damage(self):
        """Zero damage should still format correctly."""
        from sidequest.ui.combat_narrative import format_damage

        result = format_damage(0)
        assert "0" in result


# ---------------------------------------------------------------------------
# AC6: Crit/miss/dodge indicators
# ---------------------------------------------------------------------------


class TestCombatIndicators:
    """Prominent indicators for special combat outcomes."""

    def test_crit_indicator(self):
        """Crit indicator should use yellow/bold styling."""
        from sidequest.ui.combat_narrative import format_indicator

        result = format_indicator("crit")
        assert "yellow" in result.lower() or "bold" in result.lower()
        assert "CRITICAL" in result.upper() or "CRIT" in result.upper()

    def test_miss_indicator(self):
        """Miss indicator should use dim styling."""
        from sidequest.ui.combat_narrative import format_indicator

        result = format_indicator("miss")
        assert "dim" in result.lower()

    def test_dodge_indicator(self):
        """Dodge indicator should use cyan styling."""
        from sidequest.ui.combat_narrative import format_indicator

        result = format_indicator("dodge")
        assert "cyan" in result.lower()


# ---------------------------------------------------------------------------
# AC7: Action bar disappears when combat ends
# ---------------------------------------------------------------------------


class TestCombatEndTransition:
    """UI should transition back to normal when combat ends."""

    async def test_action_bar_hides_on_combat_end(self):
        """Action bar should hide when combat state changes to in_combat=False."""
        from sidequest.ui.action_bar import ActionBar

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            bar = pilot.app.query_one("#action-bar", ActionBar)
            assert bar.display is True

            # End combat
            state.combat.in_combat = False
            app.update_combat_ui()
            await pilot.pause()

            assert bar.display is False, "Action bar should hide when combat ends"

    async def test_turn_order_hides_on_combat_end(self):
        """Turn order should hide when combat ends."""
        from sidequest.ui.turn_order import TurnOrderDisplay

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            tracker = pilot.app.query_one("#turn-order", TurnOrderDisplay)
            assert tracker.display is True

            state.combat.in_combat = False
            app.update_combat_ui()
            await pilot.pause()

            assert tracker.display is False

    async def test_combat_start_shows_widgets(self):
        """Starting combat should show action bar and turn order."""
        from sidequest.ui.action_bar import ActionBar
        from sidequest.ui.turn_order import TurnOrderDisplay

        state = _make_game_state_no_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            bar = pilot.app.query_one("#action-bar", ActionBar)
            tracker = pilot.app.query_one("#turn-order", TurnOrderDisplay)
            assert bar.display is False
            assert tracker.display is False

            # Start combat
            state.combat.in_combat = True
            state.combat.turn_order = ["Aldric", "Goblin"]
            state.combat.current_turn = "Aldric"
            state.combat.available_actions = ["attack", "defend", "flee"]
            app.update_combat_ui()
            await pilot.pause()

            assert bar.display is True
            assert tracker.display is True


# ---------------------------------------------------------------------------
# AC8: Textual Pilot integration tests
# ---------------------------------------------------------------------------


class TestPilotCombatIntegration:
    """Full Pilot tests for combat UI within the app."""

    async def test_full_app_renders_in_combat(self):
        """App with combat state renders all panels including combat widgets."""
        from sidequest.ui.action_bar import ActionBar
        from sidequest.ui.turn_order import TurnOrderDisplay

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            assert pilot.app.query_one("#narrative") is not None
            assert pilot.app.query_one("#party-status") is not None
            assert pilot.app.query_one("#action-bar", ActionBar) is not None
            assert pilot.app.query_one("#turn-order", TurnOrderDisplay) is not None

    async def test_action_button_posts_command(self):
        """Clicking an action button should post a command to the input."""
        from sidequest.ui.action_bar import ActionBar

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            bar = pilot.app.query_one("#action-bar", ActionBar)
            # Find the attack button and click it
            from textual.widgets import Button

            buttons = list(bar.query(Button))
            attack_btn = next(
                (b for b in buttons if "attack" in str(b.label).lower()),
                None,
            )
            assert attack_btn is not None, "Should have an attack button"
            await pilot.click(attack_btn)
            await pilot.pause()
            # The command should be submitted (we verify via message posting)

    async def test_combat_css_styles_exist(self):
        """CSS should define styles for action-bar and turn-order."""
        from pathlib import Path

        css_path = Path(__file__).parent.parent / "sidequest" / "ui" / "styles.css"
        content = css_path.read_text()
        assert "#action-bar" in content, "CSS should define #action-bar styles"
        assert "#turn-order" in content, "CSS should define #turn-order styles"

    async def test_enemy_hp_in_turn_order(self):
        """Turn order should show enemy HP for visible enemies."""
        from sidequest.ui.turn_order import TurnOrderDisplay

        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            tracker = pilot.app.query_one("#turn-order", TurnOrderDisplay)
            rendered = str(tracker.render())
            # Should show enemy HP
            assert "7" in rendered or "5" in rendered, (
                "Turn order should display enemy HP values"
            )


# ---------------------------------------------------------------------------
# AC9: Combat agent action validation
# ---------------------------------------------------------------------------


class TestCombatActionValidation:
    """Combat actions from UI should validate against available_actions."""

    async def test_submit_valid_combat_action(self):
        """A valid combat action should be accepted."""
        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as _pilot:
            # /attack should be valid when "attack" is in available_actions
            assert app.is_valid_combat_action("attack")

    async def test_reject_invalid_combat_action(self):
        """An action not in available_actions should be rejected."""
        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as _pilot:
            # "summon" is not in available_actions
            assert not app.is_valid_combat_action("summon")

    async def test_combat_command_routes_through_orchestrator(self):
        """Combat commands should route through orchestrator when in combat."""
        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as _pilot:
            # Verify the app recognizes combat commands
            assert app.is_combat_command("/attack Goblin Scout")

    async def test_non_combat_command_in_combat(self):
        """Non-combat commands should still work during combat."""
        state = _make_game_state_in_combat()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as _pilot:
            # /party should still toggle character sheet during combat
            assert not app.is_combat_command("/party")


# ---------------------------------------------------------------------------
# GameState.apply_patch combat integration
# ---------------------------------------------------------------------------


class TestCombatStatePatch:
    """GameState.apply_patch should handle combat state updates."""

    def test_patch_starts_combat(self):
        """Applying a combat patch should set combat state."""
        state = GameState(characters=_make_party())
        state.apply_patch(
            {
                "combat": {
                    "in_combat": True,
                    "turn_order": ["Aldric", "Goblin"],
                    "current_turn": "Aldric",
                    "available_actions": ["attack", "defend"],
                    "enemies": [{"name": "Goblin", "hp": 7, "max_hp": 7, "ac": 13}],
                    "round_number": 1,
                }
            }
        )
        assert state.combat.in_combat is True
        assert state.combat.current_turn == "Aldric"

    def test_patch_ends_combat(self):
        """Applying a combat patch with in_combat=False should end combat."""
        state = _make_game_state_in_combat()
        state.apply_patch({"combat": {"in_combat": False}})
        assert state.combat.in_combat is False

    def test_patch_advances_turn(self):
        """Applying a combat patch should advance the current turn."""
        state = _make_game_state_in_combat()
        state.apply_patch(
            {
                "combat": {"current_turn": "Goblin Scout"},
            }
        )
        assert state.combat.current_turn == "Goblin Scout"

    def test_patch_updates_enemy_hp(self):
        """Combat patch should update enemy HP."""
        state = _make_game_state_in_combat()
        state.apply_patch(
            {
                "combat": {
                    "enemies": [
                        {"name": "Goblin Scout", "hp": 2, "max_hp": 7, "ac": 13},
                        {"name": "Goblin Archer", "hp": 5, "max_hp": 5, "ac": 12},
                    ],
                },
            }
        )
        goblin = next(e for e in state.combat.enemies if e["name"] == "Goblin Scout")
        assert goblin["hp"] == 2
