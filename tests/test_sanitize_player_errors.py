"""Tests for Story 19-20: Sanitize all player-facing error messages.

No Python internals — tracebacks, module names, file paths, exception
class names, connection strings, or API keys — should ever reach a
Discord player.  The orchestrator must catch all unhandled exceptions
in handle_player_input(), return a generic player-friendly message,
and log the full exception server-side for debugging.

TDD RED — all tests should fail until implementation wires
sanitize_error_for_player() into every error path.
"""

from __future__ import annotations

import logging
import re
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.orchestrator import Orchestrator, sanitize_error_for_player


pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Internal-detail patterns that must NEVER appear in player-facing messages
# ---------------------------------------------------------------------------

_LEAK_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"Traceback \(most recent call last\)", re.IGNORECASE),
    re.compile(r'File ".*?\.py"'),
    re.compile(r"line \d+, in \w+"),
    re.compile(r"\w+Error:"),
    re.compile(r"\w+Exception:"),
    re.compile(r"sidequest\.\w+"),
    re.compile(r"\.py\b"),
    re.compile(r"localhost:\d+"),
    re.compile(r"\w+://\w+:\w*@"),          # connection strings
    re.compile(r"sk-ant-\w+"),              # API keys
    re.compile(r"api\d+[-\w]*"),            # API identifiers
    re.compile(r"__\w+__"),                 # dunder names
]


def _assert_no_leaks(message: str) -> None:
    """Assert that *message* contains no internal implementation details."""
    for pat in _LEAK_PATTERNS:
        assert not pat.search(message), (
            f"Player message leaks internals — matched {pat.pattern!r}: {message!r}"
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_game_state() -> GameState:
    return GameState(
        characters=[
            Character(
                name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12
            ),
        ],
        location="Test Tavern",
        time_of_day="noon",
    )


def _make_orchestrator(
    *,
    agent_send_side_effect: Exception | None = None,
) -> Orchestrator:
    """Build a minimal Orchestrator with mocked agents.

    If *agent_send_side_effect* is given, the primary agent's send()
    will raise that exception instead of returning a response.
    """
    state = _make_game_state()

    with patch.object(Orchestrator, "__init__", lambda self, *a, **kw: None):
        orch = Orchestrator.__new__(Orchestrator)

    # Minimal attributes that handle_player_input touches
    orch.state = state
    orch.genre_pack = MagicMock()  # non-None to satisfy _require_genre() guard
    orch.slash_command_router = None
    orch.sync_pipeline = True  # avoid asyncio.create_task in tests
    orch.render_queue = None
    orch.audio_queue = None
    orch.voice_adapter = None
    orch.voice_router = None
    orch._synthesis_stream = None
    orch.digest_processor = None
    orch.renderer = None
    orch._theme = None
    orch._routing_config = None
    orch._pending_escalation_beats = []
    orch.turn_count = 0

    # Prompt composer, wish engine, lore retriever
    orch.composer = MagicMock()
    orch._wish_engine = MagicMock()
    orch._wish_engine.evaluate = MagicMock(return_value=None)
    orch._lore_retriever = None
    orch._continuity_corrections = ""
    orch._scenario_name = None
    orch._scenario_pack = None
    orch._scenario_assignment = None
    orch._placed_evidence = []
    orch._pacing_runtime = None
    orch._depth_tracker = None
    orch._npc_prompt_builder = None
    orch._npc_action_evaluator = None
    orch._npc_beliefs = {}
    orch._pending_npc_actions = []

    # PromptBuilder for context assembly
    from sidequest.prompt_builder import PromptBuilder
    orch.prompt_builder = PromptBuilder(
        genre_pack=orch.genre_pack,
        state=orch.state,
        wish_engine=orch._wish_engine,
        lore_retriever=orch._lore_retriever,
        npc_prompt_builder=None,
        intent_router=None,
    )

    # Mock intent router — always route to narrator
    mock_route = MagicMock()
    mock_route.primary_agent = "narrator"
    mock_route.trigger_art = False
    orch.intent_router = MagicMock()
    orch.intent_router.classify = MagicMock(return_value=mock_route)
    mock_route.confidence = 0.9
    mock_route.intent = MagicMock()
    mock_route.intent.value = "narrate"

    # Mock agent sessions
    narrator_session = MagicMock()
    if agent_send_side_effect is not None:
        narrator_session.send = AsyncMock(side_effect=agent_send_side_effect)
    else:
        narrator_session.send = AsyncMock(return_value="The cave echoes.")
    orch.sessions = {"narrator": narrator_session, "combat": MagicMock(), "npc": MagicMock(), "world_state": MagicMock()}

    # Stub background pipelines
    orch.scene_interpreter = MagicMock()
    orch._on_render_complete = None
    orch.audio_interpreter = None
    orch.music_director = None
    orch.audio_mixer = None
    orch.effects_library = None
    orch.quiet_turn_count = 0
    orch.pacing_threshold = 3
    orch._voice_adapter = None

    # Pacing telemetry
    from sidequest.game.tension import PacingTelemetry
    orch.pacing_telemetry = PacingTelemetry()

    # Playback scheduler
    from sidequest.game.playback_scheduler import PlaybackScheduler
    orch.playback_scheduler = PlaybackScheduler(
        composer=MagicMock(),
        state=orch.state,
    )

    # Session stats
    from sidequest.game.session_stats import SessionStats
    orch.session_stats = SessionStats()

    # Achievement tracker
    from sidequest.game.achievements import AchievementTracker
    orch.achievement_tracker = AchievementTracker(achievements=[])

    return orch


# ===================================================================
# AC1: handle_player_input catches unhandled exceptions
# ===================================================================


class TestHandlePlayerInputCatchesExceptions:
    """handle_player_input must never propagate exceptions to the caller."""

    async def test_key_error_returns_generic_message(self):
        """KeyError in agent send → player gets a friendly message, not a traceback."""
        orch = _make_orchestrator(agent_send_side_effect=KeyError("npc_id"))
        result = await orch.handle_player_input("talk to the blacksmith")
        _assert_no_leaks(result)
        assert isinstance(result, str)
        assert len(result) > 0

    async def test_value_error_returns_generic_message(self):
        """ValueError in agent send → player gets a friendly message."""
        orch = _make_orchestrator(agent_send_side_effect=ValueError("invalid_action"))
        result = await orch.handle_player_input("do the impossible")
        _assert_no_leaks(result)

    async def test_attribute_error_returns_generic_message(self):
        """AttributeError → player gets a friendly message."""
        orch = _make_orchestrator(
            agent_send_side_effect=AttributeError("'NoneType' object has no attribute 'name'")
        )
        result = await orch.handle_player_input("look around")
        _assert_no_leaks(result)

    async def test_runtime_error_returns_generic_message(self):
        """RuntimeError → player gets a friendly message."""
        orch = _make_orchestrator(
            agent_send_side_effect=RuntimeError("render failed")
        )
        result = await orch.handle_player_input("cast fireball")
        _assert_no_leaks(result)

    async def test_generic_exception_returns_generic_message(self):
        """Arbitrary Exception → player gets a friendly message."""
        orch = _make_orchestrator(
            agent_send_side_effect=Exception("something unexpected")
        )
        result = await orch.handle_player_input("jump off the cliff")
        _assert_no_leaks(result)

    async def test_timeout_error_returns_generic_message(self):
        """asyncio.TimeoutError → player gets a friendly message."""
        from sidequest.orchestrator import AgentTimeoutError

        orch = _make_orchestrator(
            agent_send_side_effect=AgentTimeoutError("Agent 'narrator' timed out after 120s")
        )
        result = await orch.handle_player_input("wait patiently")
        _assert_no_leaks(result)


# ===================================================================
# AC2: Error categorization — different exceptions, different messages
# ===================================================================


class TestErrorCategorization:
    """Different exception types should map to specific-but-generic messages."""

    async def test_key_error_mentions_finding(self):
        """KeyError → message about not finding something."""
        orch = _make_orchestrator(agent_send_side_effect=KeyError("npc_id"))
        result = await orch.handle_player_input("talk to ghost")
        assert "find" in result.lower() or "couldn't" in result.lower() or "went wrong" in result.lower()
        _assert_no_leaks(result)

    async def test_value_error_mentions_validity(self):
        """ValueError → message about invalid action."""
        orch = _make_orchestrator(agent_send_side_effect=ValueError("bad input"))
        result = await orch.handle_player_input("do nothing")
        assert "valid" in result.lower() or "action" in result.lower() or "went wrong" in result.lower()
        _assert_no_leaks(result)

    async def test_timeout_mentions_delay(self):
        """Timeout → message about taking too long or trying again."""
        from sidequest.orchestrator import AgentTimeoutError

        orch = _make_orchestrator(
            agent_send_side_effect=AgentTimeoutError("timed out")
        )
        result = await orch.handle_player_input("meditate")
        assert "again" in result.lower() or "moment" in result.lower() or "went wrong" in result.lower()
        _assert_no_leaks(result)


# ===================================================================
# AC3: No internal leakage — comprehensive pattern check
# ===================================================================


class TestNoInternalLeakage:
    """Player messages must be completely free of Python internals."""

    @pytest.mark.parametrize(
        "exc",
        [
            KeyError("npc_id"),
            ValueError("invalid_action"),
            AttributeError("'NoneType' object has no attribute 'hp'"),
            RuntimeError("sidequest.agents.narrator failed at line 42"),
            TypeError("expected str, got int"),
            ConnectionError("localhost:5432 refused"),
            OSError("[Errno 2] No such file or directory: '/tmp/game_state.json'"),
            Exception("sk-ant-abc123-secret-key leaked"),
            Exception('File "sidequest/orchestrator.py", line 145, in handle_player_input'),
        ],
        ids=[
            "KeyError",
            "ValueError",
            "AttributeError",
            "RuntimeError-with-module",
            "TypeError",
            "ConnectionError-with-localhost",
            "OSError-with-filepath",
            "Exception-with-api-key",
            "Exception-with-traceback-fragment",
        ],
    )
    async def test_no_leak_for_exception_type(self, exc: Exception):
        """No internal details leak for any exception type."""
        orch = _make_orchestrator(agent_send_side_effect=exc)
        result = await orch.handle_player_input("test input")
        _assert_no_leaks(result)


# ===================================================================
# AC4: Logging preservation — full exception logged server-side
# ===================================================================


class TestLoggingPreservation:
    """The full exception must be logged for server-side debugging."""

    async def test_exception_logged_at_error_level(self, caplog):
        """When agent raises, the full exception is logged at ERROR or DEBUG."""
        orch = _make_orchestrator(
            agent_send_side_effect=KeyError("npc_id")
        )
        with caplog.at_level(logging.DEBUG, logger="sidequest.orchestrator"):
            await orch.handle_player_input("talk to ghost")

        # The original exception info should appear in logs
        log_text = caplog.text
        assert "npc_id" in log_text or "KeyError" in log_text, (
            f"Full exception not logged. Log output: {log_text!r}"
        )

    async def test_traceback_logged_not_returned(self, caplog):
        """Traceback goes to logs, not to the player."""
        orch = _make_orchestrator(
            agent_send_side_effect=RuntimeError("render pipeline exploded")
        )
        with caplog.at_level(logging.DEBUG, logger="sidequest.orchestrator"):
            result = await orch.handle_player_input("cast spell")

        # Player message is clean
        _assert_no_leaks(result)

        # But logs have the details
        log_text = caplog.text
        assert "render pipeline exploded" in log_text or "RuntimeError" in log_text, (
            f"Exception details missing from logs: {log_text!r}"
        )

    async def test_value_error_details_in_log(self, caplog):
        """ValueError details preserved in logs for debugging."""
        orch = _make_orchestrator(
            agent_send_side_effect=ValueError("action 'fly' not in allowed_actions")
        )
        with caplog.at_level(logging.DEBUG, logger="sidequest.orchestrator"):
            result = await orch.handle_player_input("fly away")

        _assert_no_leaks(result)
        assert "fly" in caplog.text or "ValueError" in caplog.text


# ===================================================================
# AC5: Agent error handling — errors from any agent are sanitized
# ===================================================================


class TestAgentErrorHandling:
    """Exceptions from any agent (narrator, combat, npc, world_state) are sanitized."""

    @pytest.mark.parametrize("agent_name", ["narrator", "combat", "npc", "world_state"])
    async def test_agent_exception_sanitized(self, agent_name: str):
        """Exception from {agent_name} agent is caught and sanitized."""
        orch = _make_orchestrator()

        # Make the specific agent's send raise
        orch.sessions[agent_name].send = AsyncMock(
            side_effect=RuntimeError(f"{agent_name} agent crashed with internal error")
        )
        # Route to this specific agent
        mock_route = MagicMock()
        mock_route.primary_agent = agent_name
        mock_route.trigger_art = False
        mock_route.confidence = 0.9
        mock_route.intent = MagicMock()
        mock_route.intent.value = agent_name
        orch.intent_router.classify = MagicMock(return_value=mock_route)

        result = await orch.handle_player_input("test input")
        _assert_no_leaks(result)
        assert isinstance(result, str)
        assert len(result) > 0

    async def test_intent_router_crash_sanitized(self):
        """If the intent router itself crashes, the error is sanitized."""
        orch = _make_orchestrator()
        orch.intent_router.classify = MagicMock(
            side_effect=RuntimeError("classifier segfault")
        )
        # _route already handles this with fallback, but handle_player_input
        # should also be safe if _route itself raises
        result = await orch.handle_player_input("do something")
        _assert_no_leaks(result)


# ===================================================================
# sanitize_error_for_player unit tests (the function from 19-19)
# ===================================================================


class TestSanitizeErrorForPlayer:
    """Unit tests for the sanitize_error_for_player() function itself."""

    def test_key_error_sanitized(self):
        msg = sanitize_error_for_player(KeyError("npc_id"))
        _assert_no_leaks(msg)

    def test_value_error_sanitized(self):
        msg = sanitize_error_for_player(ValueError("invalid_action"))
        _assert_no_leaks(msg)

    def test_traceback_in_message_sanitized(self):
        exc = RuntimeError(
            'Traceback (most recent call last):\n  File "orchestrator.py", line 145'
        )
        msg = sanitize_error_for_player(exc)
        _assert_no_leaks(msg)

    def test_api_key_in_message_sanitized(self):
        exc = Exception("Auth failed: sk-ant-abc123xyz token expired")
        msg = sanitize_error_for_player(exc)
        assert "sk-ant" not in msg

    def test_file_path_in_message_sanitized(self):
        exc = OSError("Cannot open /home/user/sidequest/game/state.py")
        msg = sanitize_error_for_player(exc)
        assert ".py" not in msg

    def test_connection_string_sanitized(self):
        exc = ConnectionError("Failed to connect to postgres://admin:secret@db.internal:5432")
        msg = sanitize_error_for_player(exc)
        assert "admin" not in msg
        assert "secret" not in msg

    def test_returns_string(self):
        msg = sanitize_error_for_player(RuntimeError("boom"))
        assert isinstance(msg, str)
        assert len(msg) > 0

    def test_message_is_player_friendly(self):
        """The message should read like natural language, not code."""
        msg = sanitize_error_for_player(KeyError("missing_key"))
        # Should not contain code-like patterns
        assert "=" not in msg or "." not in msg  # rough check
        assert msg[0].isupper()  # starts with capital letter
