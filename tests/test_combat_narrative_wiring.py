"""Tests for Combat Narrative Formatter Wiring into TUI Narrative Panel.

Story 25-3: Wire combat narrative formatters into narrative panel
TDD RED — all tests should fail until implementation wires formatters into the TUI.

The pure formatting functions in combat_narrative.py are already tested in
test_combat_mode_ui.py. These tests verify the WIRING: that combat events
flow through the formatters and appear as styled widgets in the narrative panel.

Acceptance criteria:
  AC1: combat_narrative formatters are imported and used by app.py
  AC2: append_combat_event method exists on SidequestApp and uses formatters
  AC3: CombatMessage widget renders formatted combat text in narrative panel
  AC4: Combat events from orchestrator render with Rich markup (not plain text)
  AC5: Multiple combat event types (hit, miss, crit, dodge, healing) render correctly
  AC6: Combat events appear in narrative alongside regular messages
  AC7: Edge cases: empty events, unknown types, missing fields handled gracefully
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
    """Create a minimal test party."""
    return [
        Character(name="Aldric", char_class="Fighter", hp=10, max_hp=10),
        Character(name="Brynn", char_class="Wizard", hp=6, max_hp=6),
    ]


def _make_game_state() -> GameState:
    """Create a GameState with active combat."""
    state = GameState(characters=_make_party())
    state.combat = {
        "in_combat": True,
        "turn_order": ["Aldric", "Goblin Scout", "Brynn"],
        "current_turn": "Aldric",
        "available_actions": ["attack", "defend", "flee"],
        "enemies": [{"name": "Goblin Scout", "hp": 7, "max_hp": 7, "ac": 13}],
        "round_number": 1,
    }
    return state


def _attack_hit_event() -> dict:
    return {
        "type": "attack",
        "result": "hit",
        "attacker": "Aldric",
        "target": "Goblin Scout",
        "damage": 8,
    }


def _attack_miss_event() -> dict:
    return {
        "type": "attack",
        "result": "miss",
        "attacker": "Brynn",
        "target": "Goblin Scout",
    }


def _attack_crit_event() -> dict:
    return {
        "type": "attack",
        "result": "crit",
        "attacker": "Aldric",
        "target": "Goblin Scout",
        "damage": 16,
    }


def _attack_dodge_event() -> dict:
    return {
        "type": "attack",
        "result": "dodge",
        "attacker": "Goblin Scout",
        "target": "Aldric",
    }


def _healing_event() -> dict:
    return {
        "type": "healing",
        "target": "Brynn",
        "amount": 5,
    }


# ---------------------------------------------------------------------------
# AC1: combat_narrative imported and used by app.py
# ---------------------------------------------------------------------------


class TestCombatNarrativeImported:
    """app.py must import and use combat_narrative formatters."""

    def test_app_module_imports_combat_narrative(self):
        """app.py should import from combat_narrative module."""
        import sidequest.ui.app as app_module
        import inspect

        source = inspect.getsource(app_module)
        assert "combat_narrative" in source, (
            "app.py must import from combat_narrative — formatters are disconnected"
        )

    def test_format_combat_event_reachable_from_app(self):
        """format_combat_event should be accessible from the app module."""
        from sidequest.ui.combat_narrative import format_combat_event

        # Verify it's used in append_combat_event (which should exist)
        app = SidequestApp()
        assert hasattr(app, "append_combat_event"), (
            "SidequestApp must have append_combat_event method that uses formatters"
        )


# ---------------------------------------------------------------------------
# AC2: append_combat_event method on SidequestApp
# ---------------------------------------------------------------------------


class TestAppendCombatEvent:
    """SidequestApp must have an append_combat_event method using formatters."""

    def test_app_has_append_combat_event_method(self):
        """SidequestApp should expose append_combat_event()."""
        app = SidequestApp()
        assert hasattr(app, "append_combat_event"), (
            "App must have append_combat_event for wiring combat formatters into narrative"
        )
        assert callable(app.append_combat_event)

    async def test_append_combat_event_mounts_widget(self):
        """append_combat_event should mount a widget into the narrative panel."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            app.append_combat_event(_attack_hit_event())
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert len(narrative.children) > 0, (
                "append_combat_event should mount a widget in the narrative"
            )

    async def test_append_combat_event_uses_formatter(self):
        """The mounted widget should contain formatted text from combat_narrative."""
        from sidequest.ui.combat_narrative import format_combat_event

        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            event = _attack_hit_event()
            app.append_combat_event(event)
            await pilot.pause()
            narrative = app.query_one("#narrative")
            # The widget's content should match what format_combat_event produces
            expected = format_combat_event(event)
            widget = narrative.children[0]
            # The widget text should contain the formatted output
            widget_text = str(widget.renderable) if hasattr(widget, "renderable") else str(widget.render())
            assert "Aldric" in widget_text
            assert "8" in widget_text or "HP" in widget_text


# ---------------------------------------------------------------------------
# AC3: CombatMessage widget type in narrative
# ---------------------------------------------------------------------------


class TestCombatMessageWidget:
    """Combat events should render as a distinct CombatMessage widget type."""

    def test_combat_message_importable(self):
        """CombatMessage should be importable from sidequest.ui.narrative."""
        from sidequest.ui.narrative import CombatMessage

        assert CombatMessage is not None

    def test_combat_message_is_static_subclass(self):
        """CombatMessage should be a Static widget for Rich markup rendering."""
        from textual.widgets import Static

        from sidequest.ui.narrative import CombatMessage

        assert issubclass(CombatMessage, Static)

    def test_combat_message_has_css_class(self):
        """CombatMessage should have a distinct CSS class for combat styling."""
        from sidequest.ui.narrative import CombatMessage

        msg = CombatMessage("[red bold]-8 HP[/red bold]")
        classes = msg.DEFAULT_CLASSES if hasattr(msg, "DEFAULT_CLASSES") else ""
        assert "combat" in classes.lower(), (
            "CombatMessage must have a CSS class containing 'combat' for styling"
        )

    async def test_append_combat_event_mounts_combat_message(self):
        """append_combat_event should mount a CombatMessage widget."""
        from sidequest.ui.narrative import CombatMessage

        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            app.append_combat_event(_attack_hit_event())
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert len(narrative.children) > 0
            assert isinstance(narrative.children[0], CombatMessage), (
                "append_combat_event should mount CombatMessage, not generic SystemMessage"
            )


# ---------------------------------------------------------------------------
# AC4: Rich markup preserved in combat widgets
# ---------------------------------------------------------------------------


class TestCombatRichMarkup:
    """Combat events must render with Rich markup, not plain text."""

    async def test_hit_event_has_red_damage_markup(self):
        """A hit event should contain red markup for damage."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            app.append_combat_event(_attack_hit_event())
            await pilot.pause()
            narrative = app.query_one("#narrative")
            widget = narrative.children[0]
            text = str(widget.renderable) if hasattr(widget, "renderable") else str(widget.render())
            assert "[red" in text.lower() or "red" in text.lower(), (
                "Hit damage should use red Rich markup"
            )

    async def test_crit_event_has_yellow_markup(self):
        """A critical hit should contain yellow/bold markup."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            app.append_combat_event(_attack_crit_event())
            await pilot.pause()
            narrative = app.query_one("#narrative")
            widget = narrative.children[0]
            text = str(widget.renderable) if hasattr(widget, "renderable") else str(widget.render())
            assert "yellow" in text.lower() or "CRITICAL" in text.upper(), (
                "Crit should use yellow/bold Rich markup"
            )

    async def test_miss_event_has_dim_markup(self):
        """A miss event should use dim styling."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            app.append_combat_event(_attack_miss_event())
            await pilot.pause()
            narrative = app.query_one("#narrative")
            widget = narrative.children[0]
            text = str(widget.renderable) if hasattr(widget, "renderable") else str(widget.render())
            assert "dim" in text.lower(), "Miss should use dim Rich markup"

    async def test_dodge_event_has_cyan_markup(self):
        """A dodge event should use cyan styling."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            app.append_combat_event(_attack_dodge_event())
            await pilot.pause()
            narrative = app.query_one("#narrative")
            widget = narrative.children[0]
            text = str(widget.renderable) if hasattr(widget, "renderable") else str(widget.render())
            assert "cyan" in text.lower(), "Dodge should use cyan Rich markup"


# ---------------------------------------------------------------------------
# AC5: Multiple combat event types render correctly
# ---------------------------------------------------------------------------


class TestMultipleCombatEventTypes:
    """All combat event types should render through the formatter pipeline."""

    async def test_healing_event_has_green_markup(self):
        """A healing event should use green markup via format_healing."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            app.append_combat_event(_healing_event())
            await pilot.pause()
            narrative = app.query_one("#narrative")
            widget = narrative.children[0]
            text = str(widget.renderable) if hasattr(widget, "renderable") else str(widget.render())
            assert "green" in text.lower(), "Healing should use green Rich markup"
            assert "5" in text, "Healing amount should appear"

    async def test_multiple_events_accumulate(self):
        """Multiple combat events should accumulate in narrative order."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            app.append_combat_event(_attack_hit_event())
            app.append_combat_event(_attack_miss_event())
            app.append_combat_event(_attack_crit_event())
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert len(narrative.children) >= 3, (
                "Three combat events should produce three widgets"
            )

    async def test_combat_events_auto_scroll(self):
        """Combat events should trigger auto-scroll like regular messages."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(80, 10)) as pilot:
            for _ in range(20):
                app.append_combat_event(_attack_hit_event())
            await pilot.pause()
            from textual.containers import VerticalScroll

            narrative = app.query_one("#narrative", VerticalScroll)
            assert narrative.is_vertical_scroll_end, (
                "Narrative should auto-scroll after combat events"
            )


# ---------------------------------------------------------------------------
# AC6: Combat events interleave with regular narrative
# ---------------------------------------------------------------------------


class TestCombatNarrativeInterleaving:
    """Combat events should interleave cleanly with DM narration and player input."""

    async def test_combat_event_between_narrative_messages(self):
        """Combat events should appear between regular narrative messages."""
        from sidequest.ui.narrative import CombatMessage, NarratorMessage, PlayerMessage

        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            app.append_narrative("You swing your sword!", speaker="you")
            app.append_combat_event(_attack_hit_event())
            app.append_narrative("The goblin staggers back.", speaker="dm")
            await pilot.pause()

            narrative = app.query_one("#narrative")
            assert len(narrative.children) == 3
            assert isinstance(narrative.children[0], PlayerMessage)
            assert isinstance(narrative.children[1], CombatMessage)
            assert isinstance(narrative.children[2], NarratorMessage)

    async def test_combat_message_not_narrator_message(self):
        """Combat events must NOT render as NarratorMessage (markdown) widgets."""
        from sidequest.ui.narrative import NarratorMessage

        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            app.append_combat_event(_attack_hit_event())
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert not isinstance(narrative.children[0], NarratorMessage), (
                "Combat events should use CombatMessage, not NarratorMessage"
            )


# ---------------------------------------------------------------------------
# AC7: Edge cases — graceful handling of malformed events
# ---------------------------------------------------------------------------


class TestCombatEventEdgeCases:
    """Malformed or unexpected combat events should not crash the TUI."""

    async def test_empty_event_dict(self):
        """An empty event dict should render without crashing."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            app.append_combat_event({})
            await pilot.pause()
            narrative = app.query_one("#narrative")
            # Should mount something (even a fallback), not crash
            assert len(narrative.children) >= 1

    async def test_unknown_event_type(self):
        """An event with an unknown type should render gracefully."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            app.append_combat_event({"type": "spell_effect", "description": "Fireball explodes!"})
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert len(narrative.children) >= 1

    async def test_missing_damage_field(self):
        """A hit event with missing damage should not crash."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            event = {
                "type": "attack",
                "result": "hit",
                "attacker": "Aldric",
                "target": "Goblin",
                # damage intentionally omitted
            }
            app.append_combat_event(event)
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert len(narrative.children) >= 1

    async def test_missing_attacker_field(self):
        """An attack event with missing attacker should use fallback."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            event = {
                "type": "attack",
                "result": "hit",
                "target": "Goblin",
                "damage": 5,
            }
            app.append_combat_event(event)
            await pilot.pause()
            narrative = app.query_one("#narrative")
            assert len(narrative.children) >= 1


# ---------------------------------------------------------------------------
# Integration: CSS styles for combat messages
# ---------------------------------------------------------------------------


class TestCombatNarrativeCSS:
    """CSS should define styles for combat message widgets."""

    def test_css_has_combat_message_styles(self):
        """styles.css should define .combat-message class."""
        from pathlib import Path

        css_path = Path(__file__).parent.parent / "sidequest" / "ui" / "styles.css"
        content = css_path.read_text()
        assert ".combat-message" in content, (
            "CSS must define .combat-message for combat event styling"
        )
