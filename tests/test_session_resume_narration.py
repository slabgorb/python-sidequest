"""Tests for 32-20: Session resume narration — narrator sets the scene on connect.

Instead of the canned "You may begin your adventure. What do you do?" message,
the narrator generates a scene description based on saved game state.

Acceptance criteria:
  AC1: Orchestrator has generate_scene_greeting(state) that produces a narrator
       prompt with current location, atmosphere, notes
  AC2: The greeting includes last N narrative_log entries (default 20) as
       "Previously..." context
  AC3: When state has no location (fresh start), falls back to a generic opening
  AC4: The server calls generate_scene_greeting instead of the canned message
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.state import GameState
from sidequest.game.character import Character


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_state(**overrides) -> GameState:
    """Build a minimal GameState with sensible defaults for testing."""
    defaults = dict(
        genre_slug="low_fantasy",
        world_slug="default",
        location="the crossroads inn",
        atmosphere="warm firelight and murmured conversation",
        notes=["The innkeeper mentioned strange lights in the forest"],
        narrative_log=[
            {"speaker": "narrator", "description": f"Log entry {i}"}
            for i in range(5)
        ],
        characters=[
            Character(
                name="Kael",
                player_name="player1",
                char_class="ranger",
                description="A quiet tracker from the northern woods.",
            )
        ],
    )
    defaults.update(overrides)
    return GameState(**defaults)


def _make_empty_state() -> GameState:
    """Build a GameState with no location — simulates a fresh start."""
    return GameState(
        genre_slug="low_fantasy",
        world_slug="default",
        location="",
        atmosphere="",
        notes=[],
        narrative_log=[],
        characters=[],
    )


# ---------------------------------------------------------------------------
# AC1: Orchestrator.generate_scene_greeting produces narrator prompt
# ---------------------------------------------------------------------------


class TestGenerateSceneGreetingExists:
    """AC1: The method exists on Orchestrator and accepts a GameState."""

    def test_method_exists(self):
        """generate_scene_greeting should be importable from Orchestrator."""
        from sidequest.orchestrator import Orchestrator

        assert hasattr(Orchestrator, "generate_scene_greeting")

    def test_method_is_async(self):
        """generate_scene_greeting should be async (it calls the narrator agent)."""
        from sidequest.orchestrator import Orchestrator

        method = getattr(Orchestrator, "generate_scene_greeting")
        assert asyncio.iscoroutinefunction(method)


class TestSceneGreetingContent:
    """AC1: The generated prompt includes location, atmosphere, and notes."""

    @pytest.fixture
    def state(self):
        return _make_state()

    @pytest.fixture
    def mock_orchestrator(self, state):
        """Create a minimal Orchestrator mock with a narrator session."""
        orch = MagicMock()
        orch.state = state
        orch.sessions = {
            "narrator": MagicMock(
                send=AsyncMock(return_value="The fire crackles as you settle in...")
            ),
        }
        # Bind the real method to our mock
        from sidequest.orchestrator import Orchestrator

        orch.generate_scene_greeting = (
            Orchestrator.generate_scene_greeting.__get__(orch, Orchestrator)
        )
        orch.get_session_opener_text = MagicMock(return_value=None)
        return orch

    @pytest.mark.asyncio
    async def test_prompt_includes_location(self, mock_orchestrator, state):
        """The narrator prompt should reference the current location."""
        result = await mock_orchestrator.generate_scene_greeting(state)
        # The narrator was called — check the prompt it received
        call_args = mock_orchestrator.sessions["narrator"].send.call_args
        prompt = call_args[0][0] if call_args[0] else call_args[1].get("prompt", "")
        assert "the crossroads inn" in prompt.lower()

    @pytest.mark.asyncio
    async def test_prompt_includes_atmosphere(self, mock_orchestrator, state):
        """The narrator prompt should include the atmosphere description."""
        result = await mock_orchestrator.generate_scene_greeting(state)
        call_args = mock_orchestrator.sessions["narrator"].send.call_args
        prompt = call_args[0][0] if call_args[0] else call_args[1].get("prompt", "")
        assert "warm firelight" in prompt.lower()

    @pytest.mark.asyncio
    async def test_prompt_includes_notes(self, mock_orchestrator, state):
        """The narrator prompt should include state notes for context."""
        result = await mock_orchestrator.generate_scene_greeting(state)
        call_args = mock_orchestrator.sessions["narrator"].send.call_args
        prompt = call_args[0][0] if call_args[0] else call_args[1].get("prompt", "")
        assert "strange lights" in prompt.lower()

    @pytest.mark.asyncio
    async def test_returns_narrator_response(self, mock_orchestrator, state):
        """generate_scene_greeting should return the narrator's response text."""
        result = await mock_orchestrator.generate_scene_greeting(state)
        assert result == "The fire crackles as you settle in..."


# ---------------------------------------------------------------------------
# AC2: Greeting includes last N narrative_log entries
# ---------------------------------------------------------------------------


class TestNarrativeLogContext:
    """AC2: The prompt feeds recent log entries as 'Previously...' context."""

    @pytest.fixture
    def state_with_long_log(self):
        """State with 30 narrative log entries — should be trimmed to 20."""
        return _make_state(
            narrative_log=[
                {"speaker": "narrator", "description": f"Event {i} happened"}
                for i in range(30)
            ],
        )

    @pytest.fixture
    def mock_orchestrator(self, state_with_long_log):
        orch = MagicMock()
        orch.state = state_with_long_log
        orch.sessions = {
            "narrator": MagicMock(
                send=AsyncMock(return_value="Welcome back, traveler...")
            ),
        }
        from sidequest.orchestrator import Orchestrator

        orch.generate_scene_greeting = (
            Orchestrator.generate_scene_greeting.__get__(orch, Orchestrator)
        )
        orch.get_session_opener_text = MagicMock(return_value=None)
        return orch

    @pytest.mark.asyncio
    async def test_includes_recent_log_entries(self, mock_orchestrator, state_with_long_log):
        """Prompt should include the last 20 log entries."""
        await mock_orchestrator.generate_scene_greeting(state_with_long_log)
        call_args = mock_orchestrator.sessions["narrator"].send.call_args
        prompt = call_args[0][0] if call_args[0] else call_args[1].get("prompt", "")
        # Last entry (index 29) should be present
        assert "Event 29 happened" in prompt
        # Entry at index 10 (within last 20) should be present
        assert "Event 10 happened" in prompt

    @pytest.mark.asyncio
    async def test_excludes_old_log_entries(self, mock_orchestrator, state_with_long_log):
        """Entries older than the last 20 should NOT be in the prompt."""
        await mock_orchestrator.generate_scene_greeting(state_with_long_log)
        call_args = mock_orchestrator.sessions["narrator"].send.call_args
        prompt = call_args[0][0] if call_args[0] else call_args[1].get("prompt", "")
        # Entry at index 9 is outside last 20 (indices 10-29)
        assert "Event 9 happened" not in prompt

    @pytest.mark.asyncio
    async def test_prompt_contains_previously_marker(self, mock_orchestrator, state_with_long_log):
        """The prompt should have a 'Previously' section marker."""
        await mock_orchestrator.generate_scene_greeting(state_with_long_log)
        call_args = mock_orchestrator.sessions["narrator"].send.call_args
        prompt = call_args[0][0] if call_args[0] else call_args[1].get("prompt", "")
        assert "previously" in prompt.lower()

    @pytest.mark.asyncio
    async def test_custom_log_limit(self):
        """Should accept an optional max_log_entries parameter."""
        state = _make_state(
            narrative_log=[
                {"speaker": "narrator", "description": f"Entry {i}"}
                for i in range(10)
            ],
        )
        orch = MagicMock()
        orch.state = state
        orch.sessions = {
            "narrator": MagicMock(
                send=AsyncMock(return_value="The story continues...")
            ),
        }
        from sidequest.orchestrator import Orchestrator

        orch.generate_scene_greeting = (
            Orchestrator.generate_scene_greeting.__get__(orch, Orchestrator)
        )
        orch.get_session_opener_text = MagicMock(return_value=None)

        await orch.generate_scene_greeting(state, max_log_entries=5)
        call_args = orch.sessions["narrator"].send.call_args
        prompt = call_args[0][0] if call_args[0] else call_args[1].get("prompt", "")
        # Entry 4 is outside last 5 (indices 5-9)
        assert "Entry 4" not in prompt
        # Entry 5 should be present
        assert "Entry 5" in prompt


# ---------------------------------------------------------------------------
# AC3: Fresh start (no location) falls back to generic opening
# ---------------------------------------------------------------------------


class TestFreshStartFallback:
    """AC3: When there's no saved location, return a generic opening."""

    @pytest.fixture
    def empty_state(self):
        return _make_empty_state()

    @pytest.fixture
    def mock_orchestrator(self, empty_state):
        orch = MagicMock()
        orch.state = empty_state
        orch.sessions = {
            "narrator": MagicMock(
                send=AsyncMock(return_value="Should not be called")
            ),
        }
        from sidequest.orchestrator import Orchestrator

        orch.generate_scene_greeting = (
            Orchestrator.generate_scene_greeting.__get__(orch, Orchestrator)
        )
        orch.get_session_opener_text = MagicMock(return_value=None)
        return orch

    @pytest.mark.asyncio
    async def test_no_location_returns_generic(self, mock_orchestrator, empty_state):
        """With no location, should return a generic opening string."""
        result = await mock_orchestrator.generate_scene_greeting(empty_state)
        # Should NOT call the narrator agent for fresh starts
        mock_orchestrator.sessions["narrator"].send.assert_not_called()
        # Should return a non-empty string
        assert isinstance(result, str)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_no_location_does_not_call_narrator(self, mock_orchestrator, empty_state):
        """The narrator session should not be invoked for fresh starts."""
        await mock_orchestrator.generate_scene_greeting(empty_state)
        mock_orchestrator.sessions["narrator"].send.assert_not_called()


# ---------------------------------------------------------------------------
# AC4: Server calls generate_scene_greeting on player connect
# ---------------------------------------------------------------------------


class TestServerUsesSceneGreeting:
    """AC4: The server replaces the canned message with generate_scene_greeting."""

    @pytest.mark.asyncio
    async def test_server_calls_generate_scene_greeting(self):
        """On player connect, the server should call orchestrator.generate_scene_greeting."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        server.orchestrator = MagicMock()
        # Use player_name that matches what the test sends
        server.orchestrator.state = _make_state(
            characters=[
                Character(
                    name="Kael",
                    player_name="TestPlayer",
                    char_class="ranger",
                    description="A quiet tracker from the northern woods.",
                )
            ],
        )
        server.orchestrator.generate_scene_greeting = AsyncMock(
            return_value="The crossroads inn is warm and inviting..."
        )
        server._genre_pack = MagicMock()
        server._genre_pack.rules.default_location = "the town square"

        ws = AsyncMock()
        ws.closed = False

        from sidequest.server.protocol import GameMessage, MessageType

        msg = GameMessage(
            type=MessageType.SESSION_EVENT,
            payload={"event": "connect", "player_name": "TestPlayer"},
        )

        # Patch _init_orchestrator to be a no-op (already initialized)
        server._init_orchestrator = AsyncMock()

        await server._handle_session_event("player1", msg, ws)

        # The orchestrator's generate_scene_greeting should have been called
        server.orchestrator.generate_scene_greeting.assert_called_once()

    @pytest.mark.asyncio
    async def test_server_sends_narrator_greeting_not_canned(self):
        """The 'ready' event should contain the narrator's text, not the canned message."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        server.orchestrator = MagicMock()
        server.orchestrator.state = _make_state(
            characters=[
                Character(
                    name="Kael",
                    player_name="TestPlayer",
                    char_class="ranger",
                    description="A quiet tracker from the northern woods.",
                )
            ],
        )
        server.orchestrator.generate_scene_greeting = AsyncMock(
            return_value="The crossroads inn is warm and inviting..."
        )
        server._genre_pack = MagicMock()
        server._genre_pack.rules.default_location = "the town square"

        ws = AsyncMock()
        ws.closed = False

        from sidequest.server.protocol import GameMessage, MessageType

        msg = GameMessage(
            type=MessageType.SESSION_EVENT,
            payload={"event": "connect", "player_name": "TestPlayer"},
        )

        server._init_orchestrator = AsyncMock()

        await server._handle_session_event("player1", msg, ws)

        # Check ws.send_json calls for the "ready" event
        ready_calls = [
            call for call in ws.send_json.call_args_list
            if "ready" in str(call)
        ]
        # The canned message should NOT appear anywhere
        all_messages = " ".join(str(c) for c in ws.send_json.call_args_list)
        assert "You may begin your adventure" not in all_messages
        assert "crossroads inn" in all_messages.lower() or "warm and inviting" in all_messages.lower()
