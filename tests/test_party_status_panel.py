"""Tests for Party Status Panel — Live HP Bars from GameState.

Story 4-3: Party Status Panel — Live HP Bars from GameState
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Party Status Panel displays live HP bars for each character
  AC2: Shows character name and current/max HP
  AC3: HP bar is reactive to GameState changes
  AC4: Uses a visual progress bar representation
  AC5: Panel integrates into Textual app layout from 4-1
  AC6: CSS styling consistent with existing panels
  AC7: Unit tests for HP bar calculation and display logic
  AC8: Integration tests for GameState reactivity
  AC9: Textual Pilot tests for UI rendering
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
    """Create a test party of three characters."""
    return [
        Character(name="Aldric", char_class="Fighter", hp=10, max_hp=10),
        Character(name="Brynn", char_class="Wizard", hp=4, max_hp=6),
        Character(name="Cael", char_class="Rogue", hp=0, max_hp=8),
    ]


def _make_game_state(characters: list[Character] | None = None) -> GameState:
    """Create a GameState with the given characters."""
    return GameState(characters=characters or _make_party())


# ---------------------------------------------------------------------------
# AC1: PartyStatusPanel widget exists
# ---------------------------------------------------------------------------


class TestPartyStatusPanelWidget:
    """A dedicated PartyStatusPanel widget must exist."""

    def test_party_status_panel_importable(self):
        """PartyStatusPanel should be importable from sidequest.ui."""
        from sidequest.ui.party_status import PartyStatusPanel

        assert PartyStatusPanel is not None

    def test_party_status_panel_is_textual_widget(self):
        """PartyStatusPanel must be a Textual Widget subclass."""
        from textual.widget import Widget

        from sidequest.ui.party_status import PartyStatusPanel

        assert issubclass(PartyStatusPanel, Widget)

    def test_panel_accepts_game_state(self):
        """PartyStatusPanel should accept a GameState for initialization."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state()
        panel = PartyStatusPanel(game_state=state)
        assert panel is not None


# ---------------------------------------------------------------------------
# AC2: Character name and current/max HP display
# ---------------------------------------------------------------------------


class TestCharacterDisplay:
    """Each character in the party should show name and HP values."""

    async def test_panel_shows_character_names(self):
        """Each character name should appear in the rendered panel."""
        from sidequest.ui.party_status import PartyStatusPanel

        app = SidequestApp()
        state = _make_game_state()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()
            rendered = panel.render()
            text = str(rendered)
            for char in state.characters:
                assert char.name in text, (
                    f"Character name '{char.name}' not found in panel output"
                )

    async def test_panel_shows_hp_values(self):
        """Current and max HP should appear for each character."""
        from sidequest.ui.party_status import PartyStatusPanel

        app = SidequestApp()
        state = _make_game_state()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()
            rendered = panel.render()
            text = str(rendered)
            for char in state.characters:
                assert str(char.hp) in text, (
                    f"HP value {char.hp} not shown for {char.name}"
                )
                assert str(char.max_hp) in text, (
                    f"Max HP value {char.max_hp} not shown for {char.name}"
                )

    async def test_panel_shows_all_party_members(self):
        """Panel should display an entry for every character in the party."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state()
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()
            rendered = panel.render()
            text = str(rendered)
            assert text.count("Aldric") >= 1
            assert text.count("Brynn") >= 1
            assert text.count("Cael") >= 1


# ---------------------------------------------------------------------------
# AC3: HP bar reactive to GameState changes
# ---------------------------------------------------------------------------


class TestGameStateReactivity:
    """HP bars must update when GameState character HP changes."""

    async def test_hp_bar_updates_on_damage(self):
        """When a character takes damage via GameState patch, HP bar updates."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state(
            [
                Character(name="Aldric", char_class="Fighter", hp=10, max_hp=10),
            ]
        )
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()

            # Apply damage
            state.apply_patch({"hp_changes": {"Aldric": -5}})
            panel.refresh_party()
            await pilot.pause()

            rendered = panel.render()
            text = str(rendered)
            assert "5" in text, "Updated HP of 5 should appear after damage"

    async def test_hp_bar_updates_on_healing(self):
        """When a character heals via GameState patch, HP bar updates."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state(
            [
                Character(name="Brynn", char_class="Wizard", hp=3, max_hp=6),
            ]
        )
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()

            # Apply healing
            state.apply_patch({"hp_changes": {"Brynn": 2}})
            panel.refresh_party()
            await pilot.pause()

            rendered = panel.render()
            text = str(rendered)
            assert "5" in text, "Updated HP of 5 should appear after healing"

    async def test_hp_clamped_to_max(self):
        """HP should not exceed max_hp after healing."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state(
            [
                Character(name="Aldric", char_class="Fighter", hp=9, max_hp=10),
            ]
        )
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()

            state.apply_patch({"hp_changes": {"Aldric": 5}})
            panel.refresh_party()
            await pilot.pause()

            # HP should be 10 (clamped), not 14
            rendered = panel.render()
            text = str(rendered)
            assert "10" in text

    async def test_hp_clamped_to_zero(self):
        """HP should not go below zero after damage."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state(
            [
                Character(name="Cael", char_class="Rogue", hp=3, max_hp=8),
            ]
        )
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()

            state.apply_patch({"hp_changes": {"Cael": -10}})
            panel.refresh_party()
            await pilot.pause()

            rendered = panel.render()
            text = str(rendered)
            assert "0" in text, "HP should be clamped to 0"


# ---------------------------------------------------------------------------
# AC4: Visual progress bar representation
# ---------------------------------------------------------------------------


class TestHPBarVisual:
    """HP bars should use a visual progress bar representation."""

    def test_hp_ratio_full_health(self):
        """Full HP should produce a ratio of 1.0."""
        from sidequest.ui.party_status import hp_ratio

        assert hp_ratio(10, 10) == 1.0

    def test_hp_ratio_half_health(self):
        """Half HP should produce a ratio of 0.5."""
        from sidequest.ui.party_status import hp_ratio

        assert hp_ratio(5, 10) == 0.5

    def test_hp_ratio_zero_health(self):
        """Zero HP should produce a ratio of 0.0."""
        from sidequest.ui.party_status import hp_ratio

        assert hp_ratio(0, 10) == 0.0

    def test_hp_ratio_zero_max_hp(self):
        """Zero max_hp should not raise (edge case)."""
        from sidequest.ui.party_status import hp_ratio

        result = hp_ratio(0, 0)
        assert result == 0.0

    async def test_panel_contains_progress_bar_elements(self):
        """Panel should render visual bar elements (not just text numbers)."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state(
            [
                Character(name="Aldric", char_class="Fighter", hp=7, max_hp=10),
            ]
        )
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()
            # The panel should contain ProgressBar widgets or bar characters
            from textual.widgets import ProgressBar

            bars = panel.query(ProgressBar)
            assert len(list(bars)) >= 1, (
                "Panel should contain at least one ProgressBar widget"
            )

    async def test_progress_bar_reflects_hp_ratio(self):
        """ProgressBar value should match character's HP ratio."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state(
            [
                Character(name="Aldric", char_class="Fighter", hp=7, max_hp=10),
            ]
        )
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()
            from textual.widgets import ProgressBar

            bar = list(panel.query(ProgressBar))[0]
            assert bar.progress == pytest.approx(70.0, abs=1.0), (
                "ProgressBar should show 70% for 7/10 HP"
            )


# ---------------------------------------------------------------------------
# AC5: Integration with Textual app layout from 4-1
# ---------------------------------------------------------------------------


class TestAppIntegration:
    """PartyStatusPanel must integrate into SidequestApp's layout."""

    async def test_app_uses_party_status_panel_widget(self):
        """The #party-status slot should now be a PartyStatusPanel, not plain Static."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#party-status")
            assert isinstance(widget, PartyStatusPanel), (
                f"Expected PartyStatusPanel, got {type(widget).__name__}"
            )

    async def test_app_accepts_game_state(self):
        """SidequestApp should accept an optional game_state parameter."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        assert app.game_state is state

    async def test_app_works_without_game_state(self):
        """SidequestApp should still work with no game_state (empty party panel)."""
        from sidequest.ui.party_status import PartyStatusPanel

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#party-status")
            assert isinstance(widget, PartyStatusPanel), (
                "Even without game_state, party-status should be a PartyStatusPanel"
            )

    async def test_party_panel_positioned_in_layout(self):
        """PartyStatusPanel should be in the right column of the grid layout."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            panel = pilot.app.query_one("#party-status")
            narrative = pilot.app.query_one("#narrative")
            # Party status should be to the right of narrative
            assert panel.region.x >= narrative.region.x, (
                "Party panel should be positioned to the right of narrative"
            )


# ---------------------------------------------------------------------------
# AC6: CSS styling
# ---------------------------------------------------------------------------


class TestPartyPanelStyling:
    """Party status panel should have consistent CSS styling."""

    async def test_party_panel_has_border(self):
        """Panel should have a visible border defined in CSS."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            panel = pilot.app.query_one("#party-status")
            # Should have a border set via CSS
            assert panel.styles.border is not None


# ---------------------------------------------------------------------------
# AC7: HP bar calculation unit tests
# ---------------------------------------------------------------------------


class TestHPBarCalculation:
    """Unit tests for HP percentage and display logic."""

    def test_hp_ratio_typical_values(self):
        """Standard HP values produce correct ratios."""
        from sidequest.ui.party_status import hp_ratio

        assert hp_ratio(8, 12) == pytest.approx(0.6667, abs=0.01)

    def test_hp_ratio_one_hp(self):
        """One HP out of many."""
        from sidequest.ui.party_status import hp_ratio

        assert hp_ratio(1, 100) == pytest.approx(0.01)

    def test_hp_display_format(self):
        """HP should be formatted as 'current/max' string."""
        from sidequest.ui.party_status import format_hp

        assert format_hp(7, 10) == "7/10"

    def test_hp_display_format_zero(self):
        """Zero HP should display correctly."""
        from sidequest.ui.party_status import format_hp

        assert format_hp(0, 10) == "0/10"

    def test_hp_display_format_full(self):
        """Full HP should display correctly."""
        from sidequest.ui.party_status import format_hp

        assert format_hp(10, 10) == "10/10"


# ---------------------------------------------------------------------------
# AC8: Integration tests — multiple state changes
# ---------------------------------------------------------------------------


class TestMultipleStateChanges:
    """Panel correctly reflects a sequence of GameState mutations."""

    async def test_sequential_damage_and_heal(self):
        """Panel tracks multiple rounds of damage and healing."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state(
            [
                Character(name="Aldric", char_class="Fighter", hp=10, max_hp=10),
            ]
        )
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()

            # Round 1: take 3 damage
            state.apply_patch({"hp_changes": {"Aldric": -3}})
            panel.refresh_party()
            await pilot.pause()
            assert state.characters[0].hp == 7

            # Round 2: heal 1
            state.apply_patch({"hp_changes": {"Aldric": 1}})
            panel.refresh_party()
            await pilot.pause()
            assert state.characters[0].hp == 8

            rendered = panel.render()
            text = str(rendered)
            assert "8" in text, "Panel should show current HP of 8"

    async def test_multi_character_updates(self):
        """Damage to multiple characters updates all bars."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state(
            [
                Character(name="Aldric", char_class="Fighter", hp=10, max_hp=10),
                Character(name="Brynn", char_class="Wizard", hp=6, max_hp=6),
            ]
        )
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()

            state.apply_patch({"hp_changes": {"Aldric": -2, "Brynn": -3}})
            panel.refresh_party()
            await pilot.pause()

            rendered = panel.render()
            text = str(rendered)
            assert "Aldric" in text
            assert "Brynn" in text

    async def test_empty_party_displays_message(self):
        """An empty party should show a placeholder message, not crash."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = GameState(characters=[])
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()
            rendered = panel.render()
            text = str(rendered)
            # Should not be empty — show some placeholder
            assert len(text.strip()) > 0


# ---------------------------------------------------------------------------
# AC9: Textual Pilot rendering tests
# ---------------------------------------------------------------------------


class TestPilotRendering:
    """End-to-end Pilot tests for full app rendering with party panel."""

    async def test_full_app_renders_with_party(self):
        """App with a game state renders all panels including party status."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            # All core panels should exist
            assert pilot.app.query_one("#narrative") is not None
            assert pilot.app.query_one("#party-status") is not None
            assert pilot.app.query_one("#input-widget") is not None

    async def test_party_panel_updates_visible_in_pilot(self):
        """HP changes should be reflected in the Pilot-rendered app."""
        state = _make_game_state(
            [
                Character(name="Aldric", char_class="Fighter", hp=10, max_hp=10),
            ]
        )
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            # Apply damage through state
            state.apply_patch({"hp_changes": {"Aldric": -4}})
            # Tell the app to refresh
            panel = pilot.app.query_one("#party-status")
            panel.refresh_party()
            await pilot.pause()
            rendered = panel.render()
            text = str(rendered)
            assert "6" in text, "Pilot should show updated HP of 6"

    async def test_dead_character_visual_indicator(self):
        """A character at 0 HP should have a distinct visual state."""
        from sidequest.ui.party_status import PartyStatusPanel

        state = _make_game_state(
            [
                Character(name="Cael", char_class="Rogue", hp=0, max_hp=8),
            ]
        )
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = PartyStatusPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()
            from textual.widgets import ProgressBar

            bars = list(panel.query(ProgressBar))
            assert len(bars) >= 1
            assert bars[0].progress == pytest.approx(0.0, abs=0.1), (
                "Dead character should have 0% progress bar"
            )
