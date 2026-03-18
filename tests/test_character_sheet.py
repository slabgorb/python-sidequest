"""Tests for Character Sheet Overlay — Detailed View on Demand.

Story 4-9: Character Sheet Overlay — Detailed View on /party Command
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Modal/overlay widget exists showing stats, equipment, abilities, conditions
  AC2: /party command toggles the overlay (show/dismiss)
  AC3: Navigation cycles through party members (arrow keys or next/prev)
  AC4: Overlay does not block narrative panel (or blocks cleanly when opaque)
  AC5: Character sheet rendered from Character model without truncation
  AC6: Overlay dismissed with Escape or close button
  AC7: Uses Textual's Screen or Modal API
  AC8: All acceptance criteria have test coverage via Textual pilot
  AC9: Overlay themed via genre pack settings
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.ui.app import SidequestApp

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_character(**overrides) -> Character:
    """Create a test character with sensible defaults."""
    defaults = {
        "name": "Aldric",
        "char_class": "Fighter",
        "race": "Human",
        "level": 3,
        "hp": 25,
        "max_hp": 30,
        "ac": 16,
        "inventory": ["Longsword", "Shield", "Healing Potion"],
        "description": "A battle-scarred veteran",
        "backstory": "Former soldier turned adventurer",
        "personality": "Stoic but kind",
    }
    defaults.update(overrides)
    return Character(**defaults)


def _make_party() -> list[Character]:
    """Create a test party of three characters."""
    return [
        _make_character(
            name="Aldric",
            char_class="Fighter",
            hp=25,
            max_hp=30,
            ac=16,
            inventory=["Longsword", "Shield", "Healing Potion"],
        ),
        _make_character(
            name="Brynn",
            char_class="Wizard",
            hp=12,
            max_hp=18,
            ac=11,
            inventory=["Staff", "Spellbook", "Arcane Focus"],
        ),
        _make_character(
            name="Cael",
            char_class="Rogue",
            hp=20,
            max_hp=24,
            ac=14,
            inventory=["Daggers", "Lockpicks", "Cloak of Shadows"],
        ),
    ]


def _make_game_state(characters: list[Character] | None = None) -> GameState:
    """Create a GameState with the given characters."""
    return GameState(characters=characters or _make_party())


# ---------------------------------------------------------------------------
# AC1: Modal/overlay widget exists with stats, equipment, abilities
# ---------------------------------------------------------------------------


class TestCharacterSheetWidgetExists:
    """A CharacterSheetScreen must exist and be importable."""

    def test_character_sheet_screen_importable(self):
        """CharacterSheetScreen should be importable from sidequest.ui."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        assert CharacterSheetScreen is not None

    def test_character_sheet_screen_is_textual_screen(self):
        """CharacterSheetScreen must be a Textual Screen subclass."""
        from textual.screen import Screen

        from sidequest.ui.character_sheet import CharacterSheetScreen

        assert issubclass(CharacterSheetScreen, Screen)

    def test_screen_accepts_characters_and_index(self):
        """CharacterSheetScreen should accept a list of characters and starting index."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        screen = CharacterSheetScreen(characters=party, index=0)
        assert screen is not None


# ---------------------------------------------------------------------------
# AC1 continued: Character sheet displays stats, equipment, abilities
# ---------------------------------------------------------------------------


class TestCharacterSheetContent:
    """The overlay must display full character details."""

    async def test_sheet_shows_character_name(self):
        """The character's name should appear in the sheet."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            text = screen.get_display_text()
            assert "Aldric" in text

    async def test_sheet_shows_class_and_race(self):
        """Class and race should appear in the sheet."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            text = screen.get_display_text()
            assert "Fighter" in text
            assert "Human" in text

    async def test_sheet_shows_level(self):
        """Character level should appear."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            text = screen.get_display_text()
            assert "3" in text

    async def test_sheet_shows_hp(self):
        """HP (current/max) should appear."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            text = screen.get_display_text()
            assert "25" in text
            assert "30" in text

    async def test_sheet_shows_ac(self):
        """Armor class should appear."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            text = screen.get_display_text()
            assert "16" in text

    async def test_sheet_shows_inventory(self):
        """All inventory items should appear."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            text = screen.get_display_text()
            assert "Longsword" in text
            assert "Shield" in text
            assert "Healing Potion" in text

    async def test_sheet_shows_description(self):
        """Character description should appear."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            text = screen.get_display_text()
            assert "battle-scarred" in text


# ---------------------------------------------------------------------------
# AC2: /party command toggles the overlay
# ---------------------------------------------------------------------------


class TestPartyCommandToggle:
    """/party command should show and dismiss the overlay."""

    async def test_party_command_opens_sheet(self):
        """Entering /party should push the character sheet screen."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            # Type /party into the command input
            input_widget = pilot.app.query_one("#input-widget")
            input_widget.submit_command("/party")
            await pilot.pause()
            # The app should now have the character sheet screen on the stack
            assert len(app.screen_stack) > 1, (
                "/party should push CharacterSheetScreen onto the screen stack"
            )

    async def test_party_command_second_call_dismisses(self):
        """Calling /party again while sheet is open should dismiss it."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            input_widget = pilot.app.query_one("#input-widget")
            # First call: opens
            input_widget.submit_command("/party")
            await pilot.pause()
            assert len(app.screen_stack) > 1
            # Second call: closes
            input_widget.submit_command("/party")
            await pilot.pause()
            assert len(app.screen_stack) == 1, (
                "Second /party should dismiss the character sheet"
            )


# ---------------------------------------------------------------------------
# AC3: Navigation cycles through party members
# ---------------------------------------------------------------------------


class TestPartyNavigation:
    """Arrow keys or next/prev should cycle through party members."""

    async def test_right_arrow_shows_next_character(self):
        """Pressing right arrow should show the next party member."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            # Should start on Aldric
            assert "Aldric" in screen.get_display_text()
            # Navigate to next
            await pilot.press("right")
            await pilot.pause()
            assert "Brynn" in screen.get_display_text()

    async def test_left_arrow_shows_previous_character(self):
        """Pressing left arrow should show the previous party member."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=1)
            await app.push_screen(screen)
            await pilot.pause()
            assert "Brynn" in screen.get_display_text()
            await pilot.press("left")
            await pilot.pause()
            assert "Aldric" in screen.get_display_text()

    async def test_navigation_wraps_forward(self):
        """Right arrow on last character should wrap to the first."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=2)
            await app.push_screen(screen)
            await pilot.pause()
            assert "Cael" in screen.get_display_text()
            await pilot.press("right")
            await pilot.pause()
            assert "Aldric" in screen.get_display_text()

    async def test_navigation_wraps_backward(self):
        """Left arrow on first character should wrap to the last."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            assert "Aldric" in screen.get_display_text()
            await pilot.press("left")
            await pilot.pause()
            assert "Cael" in screen.get_display_text()

    async def test_single_character_navigation_stays(self):
        """With only one character, navigation should stay on that character."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = [_make_character(name="Solo")]
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            await pilot.press("right")
            await pilot.pause()
            assert "Solo" in screen.get_display_text()


# ---------------------------------------------------------------------------
# AC5: Character sheet rendered without truncation
# ---------------------------------------------------------------------------


class TestNoTruncation:
    """The full character sheet must render without truncation."""

    async def test_long_inventory_not_truncated(self):
        """A character with many items should show all of them."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        items = [f"Item {i}" for i in range(10)]
        char = _make_character(name="Hoarder", inventory=items)
        party = [char]
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 60)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            text = screen.get_display_text()
            for item in items:
                assert item in text, f"Item '{item}' missing from character sheet"

    async def test_backstory_not_truncated(self):
        """Long backstory text should appear in full."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        long_backstory = "Born in the northern wastes, raised by wolves, " * 5
        char = _make_character(name="Wolfchild", backstory=long_backstory)
        party = [char]
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 60)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            text = screen.get_display_text()
            # At least the first sentence should appear
            assert "northern wastes" in text


# ---------------------------------------------------------------------------
# AC6: Overlay dismissed with Escape
# ---------------------------------------------------------------------------


class TestDismissOverlay:
    """The overlay must be dismissible with Escape."""

    async def test_escape_dismisses_sheet(self):
        """Pressing Escape should pop the character sheet screen."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            assert len(app.screen_stack) > 1
            await pilot.press("escape")
            await pilot.pause()
            assert len(app.screen_stack) == 1, (
                "Escape should dismiss the character sheet screen"
            )

    async def test_dismiss_returns_to_main_screen(self):
        """After dismissal, the main app screen should be visible."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            await pilot.press("escape")
            await pilot.pause()
            # Narrative panel should be queryable again
            assert pilot.app.query_one("#narrative") is not None


# ---------------------------------------------------------------------------
# AC7: Uses Textual's Screen API
# ---------------------------------------------------------------------------


class TestScreenAPI:
    """Must use Textual's Screen system, not a custom widget overlay."""

    def test_character_sheet_extends_screen(self):
        """CharacterSheetScreen should extend textual.screen.Screen."""
        from textual.screen import Screen

        from sidequest.ui.character_sheet import CharacterSheetScreen

        assert issubclass(CharacterSheetScreen, Screen)

    async def test_screen_pushed_to_stack(self):
        """The character sheet should be managed via app.push_screen."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            # The current screen should be our character sheet
            assert isinstance(app.screen, CharacterSheetScreen)


# ---------------------------------------------------------------------------
# AC8: Pilot integration tests
# ---------------------------------------------------------------------------


class TestPilotIntegration:
    """Full Textual pilot tests for end-to-end rendering."""

    async def test_full_app_with_sheet_overlay(self):
        """App should render correctly with the character sheet overlay active."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        state = _make_game_state(party)
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            # Sheet should be the active screen
            assert isinstance(app.screen, CharacterSheetScreen)

    async def test_party_command_via_pilot(self):
        """Test full /party flow through the Textual pilot."""
        state = _make_game_state()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            input_widget = pilot.app.query_one("#input-widget")
            input_widget.submit_command("/party")
            await pilot.pause()
            # Character sheet should be active
            from sidequest.ui.character_sheet import CharacterSheetScreen

            assert isinstance(app.screen, CharacterSheetScreen)

    async def test_navigate_and_dismiss_via_pilot(self):
        """Navigate through characters then dismiss — full pilot flow."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        party = _make_party()
        state = _make_game_state(party)
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            # Navigate forward twice
            await pilot.press("right")
            await pilot.pause()
            await pilot.press("right")
            await pilot.pause()
            assert "Cael" in screen.get_display_text()
            # Dismiss
            await pilot.press("escape")
            await pilot.pause()
            assert len(app.screen_stack) == 1


# ---------------------------------------------------------------------------
# AC9: Overlay themed via genre pack settings
# ---------------------------------------------------------------------------


class TestGenreTheming:
    """The character sheet should respect genre pack theme settings."""

    async def test_sheet_uses_genre_theme_colors(self):
        """When a genre theme is active, the sheet should apply its colors."""
        from sidequest.genre.models import GenreTheme
        from sidequest.ui.character_sheet import CharacterSheetScreen

        theme = GenreTheme(
            primary="#8B4513",
            secondary="#2F4F4F",
            accent="#DAA520",
            background="#1a1a2e",
            surface="#16213e",
            text="#e0e0e0",
            border_style="round",
        )
        party = _make_party()
        app = SidequestApp(game_state=_make_game_state(party), genre_theme=theme)
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            # The sheet should exist and be renderable under genre theming
            assert isinstance(app.screen, CharacterSheetScreen)

    async def test_theme_css_includes_character_sheet(self):
        """generate_theme_css should include rules for the character sheet."""
        from sidequest.genre.models import GenreTheme
        from sidequest.ui.theme import generate_theme_css

        theme = GenreTheme(
            primary="#8B4513",
            secondary="#2F4F4F",
            accent="#DAA520",
            background="#1a1a2e",
            surface="#16213e",
            text="#e0e0e0",
            border_style="round",
        )
        css = generate_theme_css(theme)
        assert "CharacterSheetScreen" in css or "character-sheet" in css, (
            "Theme CSS should include rules for the character sheet"
        )


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases for robustness."""

    async def test_empty_party_shows_message(self):
        """Opening sheet with no characters should show a message, not crash."""
        state = _make_game_state(characters=[])
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            input_widget = pilot.app.query_one("#input-widget")
            input_widget.submit_command("/party")
            await pilot.pause()
            # Should not crash — either show message or not open

    async def test_empty_inventory_renders(self):
        """Character with no inventory should still render cleanly."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        char = _make_character(name="Minimalist", inventory=[])
        party = [char]
        app = SidequestApp(game_state=_make_game_state(party))
        async with app.run_test(size=(120, 40)) as pilot:
            screen = CharacterSheetScreen(characters=party, index=0)
            await app.push_screen(screen)
            await pilot.pause()
            text = screen.get_display_text()
            assert "Minimalist" in text
