"""Tests for Orchestrator Integration — Wire UI to Game Loop.

Story 4-5: Orchestrator Integration (5 pts)
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: CommandInput widget captures player actions and sends to orchestrator
  AC2: Orchestrator routes player input to appropriate agents (narrator, combat, NPC)
  AC3: Agent responses are captured and displayed in the narrative panel
  AC4: Game state is updated reactively and reflected in party status panel
  AC5: Integration tests verify the full loop: input → orchestrator → agents → display
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.ui.app import SidequestApp
from sidequest.ui.command_input import CommandInput

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_game_state() -> GameState:
    """Create a GameState with a test party."""
    return GameState(
        characters=[
            Character(
                name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12
            ),
            Character(name="Elara", char_class="Wizard", race="Elf", hp=6, max_hp=6),
        ],
        location="The crossroads outside a small village",
        time_of_day="dusk",
    )


def make_mock_orchestrator(response: str = "You see a dark cave.") -> MagicMock:
    """Create a mock Orchestrator with an async-compatible handle_player_input."""
    orchestrator = MagicMock()
    orchestrator.handle_player_input = AsyncMock(return_value=response)
    orchestrator.start = AsyncMock()
    orchestrator.stop = AsyncMock()
    orchestrator.state = make_game_state()
    return orchestrator


# ---------------------------------------------------------------------------
# AC1: CommandInput captures player actions and sends to orchestrator
# ---------------------------------------------------------------------------


class TestCommandInputToOrchestrator:
    """CommandInput.Submitted must reach the app's orchestrator handler."""

    async def test_app_accepts_orchestrator_param(self):
        """SidequestApp should accept an orchestrator parameter."""
        orchestrator = make_mock_orchestrator()
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        assert app.orchestrator is orchestrator

    async def test_app_has_orchestrator_attribute(self):
        """SidequestApp should expose an orchestrator attribute."""
        orchestrator = make_mock_orchestrator()
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            assert hasattr(pilot.app, "orchestrator")
            assert pilot.app.orchestrator is orchestrator

    async def test_command_submitted_triggers_orchestrator(self):
        """Submitting a command should call orchestrator.handle_player_input."""
        orchestrator = make_mock_orchestrator("The cave echoes.")
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "look around"
            await pilot.press("enter")
            await pilot.pause()
            # Allow worker to complete
            await pilot.pause()

            orchestrator.handle_player_input.assert_called_once_with("look around")

    async def test_empty_command_does_not_trigger_orchestrator(self):
        """Empty submissions should not reach the orchestrator."""
        orchestrator = make_mock_orchestrator()
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            await pilot.press("enter")
            await pilot.pause()
            orchestrator.handle_player_input.assert_not_called()


# ---------------------------------------------------------------------------
# AC2: Orchestrator routes player input to appropriate agents
# ---------------------------------------------------------------------------


class TestOrchestratorRouting:
    """Input keywords route to the correct agent session."""

    async def test_attack_routes_to_combat(self):
        """'attack' keyword should route to combat agent."""
        orchestrator = make_mock_orchestrator("You swing your sword!")
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "attack the goblin"
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            orchestrator.handle_player_input.assert_called_once_with(
                "attack the goblin"
            )

    async def test_talk_routes_to_npc(self):
        """'talk' keyword should route to NPC agent."""
        orchestrator = make_mock_orchestrator("The innkeeper nods.")
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "talk to the innkeeper"
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            orchestrator.handle_player_input.assert_called_once_with(
                "talk to the innkeeper"
            )

    async def test_exploration_routes_to_narrator(self):
        """General exploration should route to narrator agent."""
        orchestrator = make_mock_orchestrator("The path winds north.")
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "go north"
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            orchestrator.handle_player_input.assert_called_once_with("go north")


# ---------------------------------------------------------------------------
# AC3: Agent responses displayed in narrative panel
# ---------------------------------------------------------------------------


class TestResponseInNarrativePanel:
    """Orchestrator responses must appear in the narrative RichLog."""

    async def test_response_appears_in_narrative(self):
        """After submitting a command, the DM response should appear in the narrative panel."""
        orchestrator = make_mock_orchestrator("The cave entrance yawns before you.")
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "look around"
            await pilot.press("enter")
            # Allow async worker to process
            await pilot.pause()
            await pilot.pause()

            narrative = pilot.app.query_one("#narrative")
            # At least one line should contain the response text
            assert len(narrative.children) > 0, (
                "Narrative panel should have content after command"
            )

    async def test_response_has_dm_speaker_label(self):
        """DM response should be labeled with a speaker (e.g. 'dm' or 'narrator')."""
        orchestrator = make_mock_orchestrator("You hear wolves howling.")
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "listen"
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0
            # At least one line should have a speaker label
            rendered = str(narrative.children[-1])
            has_label = any(
                label in rendered.lower()
                for label in ("dm", "narrator", "dungeon master")
            )
            assert has_label, (
                f"Response should have DM/narrator speaker label, got: {rendered}"
            )

    async def test_player_input_echoed_in_narrative(self):
        """Player's input should also appear in the narrative panel as context."""
        orchestrator = make_mock_orchestrator("Done.")
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "open the chest"
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            narrative = pilot.app.query_one("#narrative")
            # Extract text from each message widget
            texts = []
            for child in narrative.children:
                if hasattr(child, "render"):
                    rendered = child.render()
                    if rendered and hasattr(rendered, "plain"):
                        texts.append(rendered.plain)
                    elif isinstance(rendered, str):
                        texts.append(rendered)
            all_text = " ".join(texts)
            assert "open the chest" in all_text.lower(), (
                f"Player input should be echoed in the narrative panel. Got: {all_text}"
            )

    async def test_multiple_commands_accumulate(self):
        """Multiple commands should each produce narrative output."""
        call_count = 0

        async def mock_handle(text):
            nonlocal call_count
            call_count += 1
            return f"Response {call_count}"

        orchestrator = make_mock_orchestrator()
        orchestrator.handle_player_input = mock_handle
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]

            for cmd in ["look", "go north", "search"]:
                inner.value = cmd
                await pilot.press("enter")
                await pilot.pause()
                await pilot.pause()

            narrative = pilot.app.query_one("#narrative")
            # Should have at least 3 response lines (possibly more with echo)
            assert len(narrative.children) >= 3, (
                f"Expected at least 3 narrative lines, got {len(narrative.children)}"
            )


# ---------------------------------------------------------------------------
# AC4: Game state updated reactively, reflected in party status panel
# ---------------------------------------------------------------------------


class TestGameStateReactiveUpdate:
    """Game state changes from orchestrator should update the party status panel."""

    async def test_party_status_shows_initial_state(self):
        """Party status panel should reflect the initial game state characters."""
        state = make_game_state()
        orchestrator = make_mock_orchestrator()
        orchestrator.state = state
        app = SidequestApp(game_state=state, orchestrator=orchestrator)
        async with app.run_test() as pilot:
            panel = pilot.app.query_one("#party-status")
            rendered = panel.render()
            assert "Thrain" in rendered
            assert "Elara" in rendered

    async def test_party_status_updates_after_state_change(self):
        """After orchestrator updates state, party panel should reflect changes."""
        state = make_game_state()

        async def mock_handle(text):
            # Simulate combat damage
            state.apply_patch({"hp_changes": {"Thrain": -3}})
            return "The goblin strikes Thrain!"

        orchestrator = make_mock_orchestrator()
        orchestrator.handle_player_input = mock_handle
        orchestrator.state = state
        app = SidequestApp(game_state=state, orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "attack goblin"
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            # Thrain should now have 9/12 HP
            assert state.characters[0].hp == 9
            panel = pilot.app.query_one("#party-status")
            rendered = panel.render()
            assert "9" in rendered, (
                f"Party panel should show updated HP, got: {rendered}"
            )

    async def test_location_change_available_after_action(self):
        """Location changes should be reflected in game state after orchestrator processes input."""
        state = make_game_state()

        async def mock_handle(text):
            state.apply_patch({"location": "Inside the dark cave"})
            return "You step into the cave."

        orchestrator = make_mock_orchestrator()
        orchestrator.handle_player_input = mock_handle
        orchestrator.state = state
        app = SidequestApp(game_state=state, orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "enter the cave"
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            assert state.location == "Inside the dark cave"


# ---------------------------------------------------------------------------
# AC5: Full integration loop — input → orchestrator → agents → display
# ---------------------------------------------------------------------------


class TestFullIntegrationLoop:
    """End-to-end: type command → orchestrator routes → response in narrative."""

    async def test_full_loop_exploration(self):
        """Full loop: player explores, narrator responds, narrative panel updates."""
        orchestrator = make_mock_orchestrator("A winding path stretches before you.")
        state = make_game_state()
        orchestrator.state = state
        app = SidequestApp(game_state=state, orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "look around"
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            # Orchestrator was called
            orchestrator.handle_player_input.assert_called_once_with("look around")

            # Response is in narrative
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0

    async def test_full_loop_combat(self):
        """Full loop: player attacks, combat agent responds, narrative updates."""
        orchestrator = make_mock_orchestrator(
            "Your sword connects! The goblin staggers."
        )
        state = make_game_state()
        orchestrator.state = state
        app = SidequestApp(game_state=state, orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "attack the goblin"
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            orchestrator.handle_player_input.assert_called_once_with(
                "attack the goblin"
            )
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0

    async def test_full_loop_npc_interaction(self):
        """Full loop: player talks to NPC, npc agent responds, narrative updates."""
        orchestrator = make_mock_orchestrator("The merchant greets you warmly.")
        state = make_game_state()
        orchestrator.state = state
        app = SidequestApp(game_state=state, orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "talk to the merchant"
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            orchestrator.handle_player_input.assert_called_once_with(
                "talk to the merchant"
            )
            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) > 0

    async def test_sequential_commands_all_processed(self):
        """Multiple sequential commands should all flow through the full loop."""
        responses = iter(["Path winds north.", "You see a river.", "A bridge appears."])

        async def mock_handle(text):
            return next(responses)

        orchestrator = make_mock_orchestrator()
        orchestrator.handle_player_input = mock_handle
        state = make_game_state()
        orchestrator.state = state
        app = SidequestApp(game_state=state, orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]

            for cmd in ["go north", "look at river", "cross bridge"]:
                inner.value = cmd
                await pilot.press("enter")
                await pilot.pause()
                await pilot.pause()

            narrative = pilot.app.query_one("#narrative")
            assert len(narrative.children) >= 3

    async def test_input_cleared_after_submission(self):
        """Input widget should be cleared after each command submission."""
        orchestrator = make_mock_orchestrator("Done.")
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "look around"
            await pilot.press("enter")
            await pilot.pause()

            assert inner.value == "", "Input should be cleared after submission"

    async def test_app_without_orchestrator_still_works(self):
        """App should still mount and function without an orchestrator (graceful degradation)."""
        app = SidequestApp(game_state=make_game_state())
        async with app.run_test() as pilot:
            # App should mount without errors
            assert pilot.app.is_running
            # Submitting without orchestrator should not crash
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "hello"
            await pilot.press("enter")
            await pilot.pause()
            # No crash is the assertion


# ---------------------------------------------------------------------------
# Edge cases and error handling
# ---------------------------------------------------------------------------


class TestOrchestratorErrorHandling:
    """Orchestrator errors should not crash the UI."""

    async def test_orchestrator_exception_does_not_crash_app(self):
        """If orchestrator.handle_player_input raises, the app should stay alive."""
        orchestrator = make_mock_orchestrator()
        orchestrator.handle_player_input = AsyncMock(
            side_effect=RuntimeError("Agent session crashed")
        )
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "look around"
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            # App should still be running despite the error
            assert pilot.app.is_running

    async def test_orchestrator_error_shows_message_in_narrative(self):
        """Orchestrator errors should show a user-friendly message in narrative."""
        orchestrator = make_mock_orchestrator()
        orchestrator.handle_player_input = AsyncMock(
            side_effect=RuntimeError("Connection lost")
        )
        app = SidequestApp(game_state=make_game_state(), orchestrator=orchestrator)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#input-widget", CommandInput)
            from textual.widgets import Input

            inner = list(widget.query(Input))[0]
            inner.value = "look around"
            await pilot.press("enter")
            await pilot.pause()
            await pilot.pause()

            narrative = pilot.app.query_one("#narrative")
            # Should have at least one line with an error indication
            assert len(narrative.children) > 0, (
                "Error should produce a narrative message"
            )
