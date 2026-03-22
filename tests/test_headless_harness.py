"""Tests for Headless Test Harness — Textual Pilot Integration.

Story 4-14: Headless Test Harness — Textual Pilot Tests for CI
TDD RED — all tests should fail until implementation exists.

This story creates reusable test infrastructure:
  AC1: SidequestTestHarness class wraps Pilot with convenience methods
  AC2: Harness provides fixture factories for GameState, characters, orchestrator
  AC3: Harness simulates user input (text entry, key presses, command submission)
  AC4: Harness verifies panel content (narrative text, party status, quest log)
  AC5: Harness tests screen transitions (character sheet, session picker)
  AC6: Harness supports responsive layout testing at different terminal sizes
  AC7: End-to-end integration test utilities for full gameplay flows
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState

pytestmark = pytest.mark.asyncio


# ===========================================================================
# AC1: SidequestTestHarness class wraps Pilot with convenience methods
# ===========================================================================


class TestHarnessImportAndCreation:
    """AC1: The harness module exists and provides SidequestTestHarness."""

    def test_import_harness_module(self):
        """sidequest.testing module must be importable."""
        from sidequest.testing import SidequestTestHarness

        assert SidequestTestHarness is not None

    def test_import_fixture_factories(self):
        """sidequest.testing must export fixture factory functions."""
        from sidequest.testing import (
            make_game_state,
            make_combat_state,
            make_mock_orchestrator,
        )

        assert callable(make_game_state)
        assert callable(make_combat_state)
        assert callable(make_mock_orchestrator)

    async def test_harness_as_async_context_manager(self):
        """Harness should be usable as an async context manager."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness() as harness:
            assert harness is not None
            assert harness.app is not None
            assert harness.pilot is not None

    async def test_harness_accepts_game_state(self, game_state):
        """Harness should accept a game_state parameter."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(game_state=game_state) as harness:
            assert harness.app.game_state is game_state

    async def test_harness_accepts_orchestrator(self, game_state, mock_orchestrator):
        """Harness should accept an orchestrator parameter."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=mock_orchestrator
        ) as harness:
            assert harness.app.orchestrator is mock_orchestrator

    async def test_harness_accepts_terminal_size(self):
        """Harness should accept a size parameter for headless terminal dimensions."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(size=(140, 40)) as harness:
            assert harness.app.size.width == 140
            assert harness.app.size.height == 40

    async def test_harness_default_size(self):
        """Harness should have a sensible default size (wide enough for all panels)."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness() as harness:
            # Default should be wide enough to show all panels (>= 120)
            assert harness.app.size.width >= 120


# ===========================================================================
# AC2: Fixture factories for GameState, characters, orchestrator
# ===========================================================================


class TestFixtureFactories:
    """AC2: Factory functions produce valid test objects."""

    def test_make_game_state_returns_game_state(self):
        from sidequest.testing import make_game_state

        state = make_game_state()
        assert isinstance(state, GameState)

    def test_make_game_state_has_characters(self):
        from sidequest.testing import make_game_state

        state = make_game_state()
        assert len(state.characters) >= 1
        assert all(isinstance(c, Character) for c in state.characters)

    def test_make_game_state_has_location(self):
        from sidequest.testing import make_game_state

        state = make_game_state()
        assert state.location
        assert isinstance(state.location, str)

    def test_make_game_state_custom_characters(self):
        """Factory should accept custom character list."""
        from sidequest.testing import make_game_state

        chars = [Character(name="TestChar", char_class="Rogue")]
        state = make_game_state(characters=chars)
        assert state.characters == chars

    def test_make_game_state_custom_location(self):
        from sidequest.testing import make_game_state

        state = make_game_state(location="The Pit")
        assert state.location == "The Pit"

    def test_make_combat_state_returns_combat_game_state(self):
        from sidequest.testing import make_combat_state

        state = make_combat_state()
        assert isinstance(state, GameState)
        assert state.combat.in_combat is True

    def test_make_combat_state_has_enemies(self):
        from sidequest.testing import make_combat_state

        state = make_combat_state()
        assert len(state.combat.enemies) >= 1

    def test_make_combat_state_has_turn_order(self):
        from sidequest.testing import make_combat_state

        state = make_combat_state()
        assert len(state.combat.turn_order) >= 1
        assert state.combat.current_turn != ""

    def test_make_combat_state_has_actions(self):
        from sidequest.testing import make_combat_state

        state = make_combat_state()
        assert len(state.combat.available_actions) >= 1

    def test_make_mock_orchestrator_returns_mock(self):
        from sidequest.testing import make_mock_orchestrator

        orch = make_mock_orchestrator()
        assert hasattr(orch, "handle_player_input")
        assert callable(orch.handle_player_input)

    async def test_make_mock_orchestrator_custom_response(self):
        from sidequest.testing import make_mock_orchestrator

        orch = make_mock_orchestrator(response="A dragon appears!")
        result = await orch.handle_player_input("look")
        assert result == "A dragon appears!"

    def test_make_mock_orchestrator_with_state(self):
        from sidequest.testing import make_game_state, make_mock_orchestrator

        state = make_game_state()
        orch = make_mock_orchestrator(game_state=state)
        assert orch.state is state


# ===========================================================================
# AC3: Harness simulates user input
# ===========================================================================


class TestHarnessInput:
    """AC3: Harness provides methods for simulating user interaction."""

    async def test_submit_command(self, game_state, mock_orchestrator):
        """submit_command() types text and presses enter."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=mock_orchestrator
        ) as harness:
            await harness.submit_command("look around")
            mock_orchestrator.handle_player_input.assert_called_once_with("look around")

    async def test_submit_multiple_commands(self, game_state):
        """submit_command() can be called multiple times sequentially."""
        from sidequest.testing import make_mock_orchestrator, SidequestTestHarness

        call_log = []

        def track(text):
            call_log.append(text)
            return f"Response to: {text}"

        orch = make_mock_orchestrator()
        orch.handle_player_input = track

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=orch
        ) as harness:
            await harness.submit_command("go north")
            await harness.submit_command("look around")
            await harness.submit_command("open chest")

            assert call_log == ["go north", "look around", "open chest"]

    async def test_press_key(self):
        """press_key() sends a keypress to the app."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness() as harness:
            # Should not raise — sends escape key
            await harness.press_key("escape")

    async def test_press_key_sequence(self):
        """press_keys() sends multiple keypresses."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness() as harness:
            await harness.press_keys("up", "up", "down", "enter")

    async def test_type_text(self):
        """type_text() enters text into the focused input without submitting."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness() as harness:
            await harness.type_text("hello world")
            # The input widget should contain the typed text
            input_value = harness.get_input_value()
            assert "hello world" in input_value


# ===========================================================================
# AC4: Harness verifies panel content
# ===========================================================================


class TestHarnessPanelVerification:
    """AC4: Harness provides methods to inspect UI panel content."""

    async def test_get_narrative_text(self, game_state, mock_orchestrator):
        """get_narrative_text() returns all narrative panel content as a string."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=mock_orchestrator
        ) as harness:
            await harness.submit_command("look around")
            text = harness.get_narrative_text()
            assert isinstance(text, str)
            assert len(text) > 0

    async def test_get_narrative_text_empty_initially(self):
        """Narrative should be empty when app first starts."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness() as harness:
            text = harness.get_narrative_text()
            assert text == ""

    async def test_get_narrative_lines(self, game_state, mock_orchestrator):
        """get_narrative_lines() returns a list of narrative entries."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=mock_orchestrator
        ) as harness:
            await harness.submit_command("look around")
            lines = harness.get_narrative_lines()
            assert isinstance(lines, list)
            assert len(lines) > 0

    async def test_get_party_names(self, game_state):
        """get_party_names() returns the names of characters in the party panel."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(game_state=game_state) as harness:
            names = harness.get_party_names()
            assert "Thrain" in names
            assert "Elara" in names

    async def test_get_quest_log_entries(self, game_state):
        """get_quest_entries() returns quests from the quest log panel."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(game_state=game_state) as harness:
            entries = harness.get_quest_entries()
            assert isinstance(entries, dict)
            assert "Find the missing merchant" in entries

    async def test_get_visible_panel_ids(self, game_state):
        """get_visible_panel_ids() returns set of currently visible panel IDs."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, size=(140, 40)
        ) as harness:
            visible = harness.get_visible_panel_ids()
            assert isinstance(visible, set)
            assert "narrative" in visible
            assert "input-widget" in visible

    async def test_assert_panel_visible(self, game_state):
        """assert_panel_visible() raises if panel is hidden."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, size=(140, 40)
        ) as harness:
            # Should not raise — narrative is always visible
            harness.assert_panel_visible("narrative")

    async def test_assert_panel_hidden(self, game_state):
        """assert_panel_hidden() raises if panel is visible."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, size=(140, 40)
        ) as harness:
            # Action bar should be hidden when not in combat
            harness.assert_panel_hidden("action-bar")

    async def test_assert_narrative_contains(self, game_state, mock_orchestrator):
        """assert_narrative_contains() checks for text in narrative output."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=mock_orchestrator
        ) as harness:
            await harness.submit_command("look around")
            # Wait for worker to process and UI to update
            await harness.pilot.pause()
            await harness.pilot.pause()
            harness.assert_narrative_contains("dark cave")

    async def test_get_narrative_text_includes_narrator_messages(
        self, game_state, mock_orchestrator
    ):
        """AC1: get_narrative_text() must extract text from NarratorMessage (Markdown) widgets."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=mock_orchestrator
        ) as harness:
            await harness.submit_command("look around")
            text = harness.get_narrative_text()
            # The mock returns "You see a dark cave." wrapped in NarratorMessage
            assert "dark cave" in text

    async def test_get_narrative_text_includes_player_messages(
        self, game_state, mock_orchestrator
    ):
        """AC1: get_narrative_text() must extract text from PlayerMessage (Static) widgets."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=mock_orchestrator
        ) as harness:
            await harness.submit_command("look around")
            text = harness.get_narrative_text()
            # PlayerMessage echoes the command with "> " prefix
            assert "look around" in text

    async def test_get_narrative_text_includes_system_messages(self, game_state):
        """AC1: get_narrative_text() must extract text from SystemMessage widgets."""
        from sidequest.testing import make_mock_orchestrator, SidequestTestHarness

        orch = make_mock_orchestrator()

        async def error_handler(text):
            raise RuntimeError("boom")

        orch.handle_player_input = error_handler

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=orch
        ) as harness:
            await harness.submit_command("break things")
            text = harness.get_narrative_text()
            # App posts a SystemMessage on error: "Something went wrong"
            assert "Something went wrong" in text or "went wrong" in text

    async def test_get_narrative_lines_returns_individual_messages(
        self, game_state, mock_orchestrator
    ):
        """AC2: get_narrative_lines() returns one entry per mounted message widget."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=mock_orchestrator
        ) as harness:
            await harness.submit_command("look around")
            lines = harness.get_narrative_lines()
            # Should have at least: PlayerMessage("look around") + NarratorMessage("dark cave")
            assert len(lines) >= 2
            # Each line should be a non-empty string
            assert all(isinstance(line, str) and len(line) > 0 for line in lines)

    async def test_get_narrative_lines_preserves_message_order(self, game_state):
        """AC2: get_narrative_lines() preserves chronological message order."""
        from sidequest.testing import make_mock_orchestrator, SidequestTestHarness

        responses = iter(["First response.", "Second response."])
        orch = make_mock_orchestrator(game_state=game_state)
        orch.handle_player_input = AsyncMock(side_effect=lambda t: next(responses))

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=orch
        ) as harness:
            await harness.submit_command("cmd one")
            await harness.submit_command("cmd two")
            lines = harness.get_narrative_lines()
            # Find indices of key content — first response must precede second
            first_idx = next(
                i for i, line in enumerate(lines) if "First response" in line
            )
            second_idx = next(
                i for i, line in enumerate(lines) if "Second response" in line
            )
            assert first_idx < second_idx

    async def test_assert_narrative_contains_fails_when_missing(self):
        """assert_narrative_contains() should raise AssertionError when text is absent."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness() as harness:
            with pytest.raises(AssertionError):
                harness.assert_narrative_contains("this text is not there")


# ===========================================================================
# AC5: Harness tests screen transitions
# ===========================================================================


class TestHarnessScreenTransitions:
    """AC5: Harness provides methods for testing screen push/pop."""

    async def test_open_character_sheet(self, game_state):
        """open_character_sheet() pushes CharacterSheetScreen."""
        from sidequest.testing import SidequestTestHarness
        from sidequest.ui.character_sheet import CharacterSheetScreen

        async with SidequestTestHarness(game_state=game_state) as harness:
            await harness.open_character_sheet()
            assert isinstance(harness.app.screen, CharacterSheetScreen)

    async def test_close_character_sheet(self, game_state):
        """close_screen() dismisses the current overlay screen."""
        from sidequest.testing import SidequestTestHarness
        from sidequest.ui.character_sheet import CharacterSheetScreen

        async with SidequestTestHarness(game_state=game_state) as harness:
            await harness.open_character_sheet()
            assert isinstance(harness.app.screen, CharacterSheetScreen)
            await harness.close_screen()
            assert not isinstance(harness.app.screen, CharacterSheetScreen)

    async def test_open_session_picker(self, game_state, saves_dir):
        """open_session_picker() pushes SessionPickerScreen."""
        from sidequest.testing import SidequestTestHarness
        from sidequest.ui.session_picker import SessionPickerScreen

        async with SidequestTestHarness(game_state=game_state) as harness:
            await harness.open_session_picker(saves_dir=saves_dir)
            assert isinstance(harness.app.screen, SessionPickerScreen)

    async def test_get_current_screen_name(self, game_state):
        """current_screen_name returns the class name of the active screen."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(game_state=game_state) as harness:
            # Default screen
            name = harness.current_screen_name
            assert isinstance(name, str)

            # After pushing character sheet
            await harness.open_character_sheet()
            assert harness.current_screen_name == "CharacterSheetScreen"

    async def test_open_character_sheet_with_empty_party_is_noop(self):
        """Opening character sheet with no characters should not push a screen."""
        from sidequest.testing import SidequestTestHarness

        empty_state = GameState()
        async with SidequestTestHarness(game_state=empty_state) as harness:
            initial_screen = harness.current_screen_name
            await harness.open_character_sheet()
            # Should stay on the same screen (no characters = no sheet)
            assert harness.current_screen_name == initial_screen


# ===========================================================================
# AC6: Responsive layout testing at different terminal sizes
# ===========================================================================


class TestHarnessResponsiveLayout:
    """AC6: Harness supports testing responsive layout at different sizes."""

    async def test_resize_terminal(self, game_state):
        """resize() changes the terminal dimensions."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, size=(140, 40)
        ) as harness:
            await harness.resize(80, 24)
            assert harness.app.size.width == 80
            assert harness.app.size.height == 24

    async def test_wide_layout_shows_all_panels(self, game_state):
        """At wide size (>= 120), all non-combat panels should be visible."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, size=(140, 40)
        ) as harness:
            visible = harness.get_visible_panel_ids()
            for panel in ("narrative", "party-status", "quest-log", "image-panel"):
                assert panel in visible, f"{panel} should be visible at wide layout"

    async def test_medium_layout_hides_quest_shows_image(self, game_state):
        """At medium size (80-119), quest panel hidden but image remains visible."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, size=(100, 30)
        ) as harness:
            harness.assert_panel_visible("image-panel")
            harness.assert_panel_hidden("quest-log")

    async def test_narrow_layout_only_narrative_and_input(self, game_state):
        """At narrow size (< 60), only narrative and input should be visible."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, size=(50, 20)
        ) as harness:
            harness.assert_panel_visible("narrative")
            harness.assert_panel_visible("input-widget")
            harness.assert_panel_hidden("party-status")
            harness.assert_panel_hidden("quest-log")
            harness.assert_panel_hidden("image-panel")

    async def test_combat_panels_visible_in_combat(self, combat_game_state):
        """In combat mode, action-bar should be visible."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=combat_game_state, size=(140, 40)
        ) as harness:
            harness.assert_panel_visible("action-bar")

    async def test_combat_panels_hidden_outside_combat(self, game_state):
        """Outside combat, action-bar and turn-order should be hidden."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, size=(140, 40)
        ) as harness:
            harness.assert_panel_hidden("action-bar")
            harness.assert_panel_hidden("turn-order")

    async def test_resize_updates_panel_visibility(self, game_state):
        """Resizing should dynamically update which panels are visible."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(
            game_state=game_state, size=(140, 40)
        ) as harness:
            # Start wide — all visible
            harness.assert_panel_visible("image-panel")

            # Shrink to narrow — image should hide
            await harness.resize(70, 24)
            harness.assert_panel_hidden("image-panel")

            # Expand — image should reappear
            await harness.resize(140, 40)
            harness.assert_panel_visible("image-panel")


# ===========================================================================
# AC7: End-to-end integration test utilities
# ===========================================================================


class TestHarnessEndToEnd:
    """AC7: Harness supports full gameplay flow integration tests."""

    async def test_gameplay_flow_explore(self, game_state):
        """Full flow: submit exploration command, verify narrative response."""
        from sidequest.testing import make_mock_orchestrator, SidequestTestHarness

        orch = make_mock_orchestrator(response="A winding path stretches before you.", game_state=game_state)
        async with SidequestTestHarness(
            game_state=game_state, orchestrator=orch
        ) as harness:
            await harness.submit_command("look around")
            harness.assert_narrative_contains("winding path")

    async def test_gameplay_flow_combat_round(self, combat_game_state):
        """Full flow: enter combat, submit action, verify state update."""
        from sidequest.testing import make_mock_orchestrator, SidequestTestHarness

        def combat_handler(text):
            combat_game_state.apply_patch({"hp_changes": {"Thrain": -3}})
            return "The goblin strikes Thrain for 3 damage!"

        orch = make_mock_orchestrator(game_state=combat_game_state)
        orch.handle_player_input = combat_handler

        async with SidequestTestHarness(
            game_state=combat_game_state, orchestrator=orch
        ) as harness:
            harness.assert_panel_visible("action-bar")
            await harness.submit_command("attack")
            # Thrain started at 12 HP, should now be 9
            thrain = combat_game_state.characters[0]
            assert thrain.hp == 9

    async def test_gameplay_flow_state_patch(self, game_state):
        """Full flow: command triggers state patch, verify location change."""
        from sidequest.testing import make_mock_orchestrator, SidequestTestHarness

        def move_handler(text):
            game_state.apply_patch({"location": "Inside the dark cave"})
            return "You step into the cave."

        orch = make_mock_orchestrator(game_state=game_state)
        orch.handle_player_input = move_handler

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=orch
        ) as harness:
            await harness.submit_command("enter cave")
            assert game_state.location == "Inside the dark cave"

    async def test_gameplay_flow_save_and_load(self, game_state, saves_dir):
        """Full flow: save game, verify save exists, load it back."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(game_state=game_state) as harness:
            await harness.save_game(saves_dir)
            saves = list(saves_dir.iterdir())
            assert len(saves) >= 1

    async def test_gameplay_flow_character_sheet_navigation(self, game_state):
        """Full flow: open character sheet, navigate, close."""
        from sidequest.testing import SidequestTestHarness

        async with SidequestTestHarness(game_state=game_state) as harness:
            await harness.open_character_sheet()
            assert harness.current_screen_name == "CharacterSheetScreen"

            # Navigate with arrow keys
            await harness.press_key("right")
            await harness.press_key("left")

            # Close
            await harness.close_screen()
            assert harness.current_screen_name != "CharacterSheetScreen"

    async def test_gameplay_flow_sequential_exploration(self, game_state):
        """Full flow: multiple commands in sequence, verify accumulating narrative."""
        from sidequest.testing import make_mock_orchestrator, SidequestTestHarness

        responses = iter(
            [
                "A winding path stretches north.",
                "You see a river ahead.",
                "A bridge spans the rushing water.",
            ]
        )

        orch = make_mock_orchestrator()
        orch.handle_player_input = lambda t: next(responses)

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=orch
        ) as harness:
            await harness.submit_command("go north")
            await harness.submit_command("look at river")
            await harness.submit_command("cross bridge")

            lines = harness.get_narrative_lines()
            # At least 3 DM responses + 3 echoed commands = 6+ lines
            assert len(lines) >= 6

    async def test_gameplay_flow_error_resilience(self, game_state):
        """Full flow: orchestrator error doesn't crash, app stays responsive."""
        from sidequest.testing import make_mock_orchestrator, SidequestTestHarness

        orch = make_mock_orchestrator(game_state=game_state)
        call_count = 0

        async def flaky_handler(text):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise RuntimeError("Agent session crashed")
            return "The path continues."

        orch.handle_player_input = flaky_handler

        async with SidequestTestHarness(
            game_state=game_state, orchestrator=orch
        ) as harness:
            # First command triggers error — app should survive
            await harness.submit_command("look")
            assert harness.app.is_running

            # Second command should succeed
            await harness.submit_command("go north")
            harness.assert_narrative_contains("path continues")

    async def test_harness_cleanup_on_exit(self, game_state):
        """Harness should cleanly shut down the app when exiting the context."""
        from sidequest.testing import SidequestTestHarness

        harness_ref = None
        async with SidequestTestHarness(game_state=game_state) as harness:
            harness_ref = harness
            assert harness.app.is_running

        # After exiting, the app should no longer be running
        assert not harness_ref.app.is_running
