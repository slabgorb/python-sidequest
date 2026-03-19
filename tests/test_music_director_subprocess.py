"""Tests for MusicDirector — claude -p subprocess migration (story 20-8).

RED phase — these tests verify that MusicDirector._call_claude() uses the
``claude -p`` subprocess pattern (asyncio.create_subprocess_exec) instead of
the ``anthropic.Anthropic()`` SDK.

Acceptance criteria covered:
  AC1: _call_claude() uses asyncio.create_subprocess_exec with claude -p
  AC2: Behavior identical — response format, error handling, interpret() unchanged
  AC3: No new dependencies (anthropic SDK removed from _call_claude)
  AC4: Error handling gracefully falls back to empty cues on subprocess failure
  AC5: Session ID persisted across calls (first call --session-id, subsequent --resume)
"""

from __future__ import annotations

import asyncio
import inspect
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.agents.music_director import MusicDirector
from sidequest.audio.models import AudioCue, AudioLane, MoodCategory
from sidequest.game.state import GameState
from sidequest.genre.models import AudioConfig, MoodTrack


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def audio_config() -> AudioConfig:
    return AudioConfig(
        mood_tracks={
            "exploration": [MoodTrack(path="music/explore.ogg", title="Wander")],
            "combat": [MoodTrack(path="music/combat.ogg", title="Steel")],
            "tavern": [MoodTrack(path="music/tavern.ogg", title="Hearth")],
        },
        sfx_library={
            "sword_clash": ["sfx/sword.ogg"],
            "thunder": ["sfx/thunder.ogg"],
        },
    )


@pytest.fixture
def game_state() -> GameState:
    return GameState(location="A dark forest", time_of_day="night")


@pytest.fixture
def director(audio_config: AudioConfig) -> MusicDirector:
    return MusicDirector(audio_config=audio_config)


def _subprocess_json_response(
    mood: str | None = "exploration",
    intensity: float = 0.5,
    crossfade_ms: int = 3000,
    sfx: list[dict] | None = None,
) -> bytes:
    """Build a JSON response as bytes, mimicking claude -p --output-format json."""
    inner = json.dumps(
        {
            "mood": mood,
            "intensity": intensity,
            "crossfade_ms": crossfade_ms,
            "sfx": sfx or [],
        }
    )
    # claude -p --output-format json wraps the text in a JSON envelope
    envelope = json.dumps({"type": "result", "result": inner})
    return envelope.encode()


def _make_completed_process(
    stdout: bytes = b"", stderr: bytes = b"", returncode: int = 0
) -> AsyncMock:
    """Create a mock asyncio subprocess with a completed communicate()."""
    proc = AsyncMock()
    proc.communicate = AsyncMock(return_value=(stdout, stderr))
    proc.returncode = returncode
    return proc


# ---------------------------------------------------------------------------
# AC1: _call_claude() uses asyncio.create_subprocess_exec with claude -p
# ---------------------------------------------------------------------------


class TestSubprocessPattern:
    """MusicDirector._call_claude() must use asyncio.create_subprocess_exec."""

    def test_no_anthropic_import_in_call_claude(self, director: MusicDirector):
        """_call_claude must NOT import or use the anthropic SDK."""
        source = inspect.getsource(director._call_claude)
        assert "anthropic" not in source, (
            "_call_claude still imports/uses the anthropic SDK — "
            "should use claude -p subprocess instead"
        )

    def test_call_claude_is_async(self, director: MusicDirector):
        """_call_claude must be an async method (uses subprocess)."""
        assert asyncio.iscoroutinefunction(director._call_claude), (
            "_call_claude must be async to use asyncio.create_subprocess_exec"
        )

    def test_interpret_is_async(self, director: MusicDirector):
        """interpret() must be async since it awaits _call_claude."""
        assert asyncio.iscoroutinefunction(director.interpret), (
            "interpret() must be async to await _call_claude"
        )

    @pytest.mark.asyncio
    async def test_calls_create_subprocess_exec(
        self, director: MusicDirector, game_state: GameState
    ):
        """_call_claude must invoke asyncio.create_subprocess_exec."""
        proc = _make_completed_process(
            stdout=_subprocess_json_response("combat", 0.8)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await director._call_claude("Battle erupts!", game_state)
            mock_exec.assert_called_once()

    @pytest.mark.asyncio
    async def test_command_starts_with_claude_p(
        self, director: MusicDirector, game_state: GameState
    ):
        """The subprocess command must start with ['claude', '-p', ...]."""
        proc = _make_completed_process(
            stdout=_subprocess_json_response("combat", 0.8)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await director._call_claude("Battle!", game_state)
            args = mock_exec.call_args[0]
            assert args[0] == "claude", f"Expected 'claude', got {args[0]}"
            assert "-p" in args, "Expected '-p' flag in subprocess command"

    @pytest.mark.asyncio
    async def test_uses_output_format_json(
        self, director: MusicDirector, game_state: GameState
    ):
        """Command must include --output-format json for structured parsing."""
        proc = _make_completed_process(
            stdout=_subprocess_json_response("combat", 0.8)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await director._call_claude("Battle!", game_state)
            args = mock_exec.call_args[0]
            assert "--output-format" in args
            fmt_idx = args.index("--output-format")
            assert args[fmt_idx + 1] == "json"


# ---------------------------------------------------------------------------
# AC5: Session ID persisted across calls
# ---------------------------------------------------------------------------


class TestSessionPersistence:
    """MusicDirector must maintain a session ID across calls."""

    def test_has_session_id(self, director: MusicDirector):
        """MusicDirector must have a session_id attribute."""
        assert hasattr(director, "session_id"), (
            "MusicDirector must track session_id for claude -p session persistence"
        )
        assert isinstance(director.session_id, str)
        assert len(director.session_id) > 0

    @pytest.mark.asyncio
    async def test_first_call_uses_session_id_flag(
        self, director: MusicDirector, game_state: GameState
    ):
        """First call must use --session-id with system prompt."""
        proc = _make_completed_process(
            stdout=_subprocess_json_response("exploration", 0.3)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await director._call_claude("Walking through the forest.", game_state)
            args = mock_exec.call_args[0]
            assert "--session-id" in args, (
                "First call must use --session-id flag"
            )
            assert "--system-prompt" in args, (
                "First call must include --system-prompt"
            )

    @pytest.mark.asyncio
    async def test_subsequent_call_uses_resume_flag(
        self, director: MusicDirector, game_state: GameState
    ):
        """Second+ calls must use --resume with the same session ID."""
        proc = _make_completed_process(
            stdout=_subprocess_json_response("exploration", 0.3)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            # First call
            await director._call_claude("Walking through the forest.", game_state)
            # Second call
            await director._call_claude("You reach a clearing.", game_state)
            second_call_args = mock_exec.call_args_list[1][0]
            assert "--resume" in second_call_args, (
                "Subsequent calls must use --resume flag"
            )
            assert "--session-id" not in second_call_args, (
                "Subsequent calls must NOT use --session-id (use --resume instead)"
            )

    @pytest.mark.asyncio
    async def test_session_id_consistent_across_calls(
        self, director: MusicDirector, game_state: GameState
    ):
        """The same session ID must be used for both first and subsequent calls."""
        proc = _make_completed_process(
            stdout=_subprocess_json_response("exploration", 0.3)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await director._call_claude("First message.", game_state)
            first_args = mock_exec.call_args_list[0][0]
            sid_idx = first_args.index("--session-id")
            first_sid = first_args[sid_idx + 1]

            await director._call_claude("Second message.", game_state)
            second_args = mock_exec.call_args_list[1][0]
            resume_idx = second_args.index("--resume")
            second_sid = second_args[resume_idx + 1]

            assert first_sid == second_sid, (
                "Session ID must be consistent across calls"
            )
            assert first_sid == director.session_id


# ---------------------------------------------------------------------------
# Timeout handling (30s)
# ---------------------------------------------------------------------------


class TestSubprocessTimeout:
    """MusicDirector must enforce a 30s timeout on subprocess calls."""

    @pytest.mark.asyncio
    async def test_timeout_returns_empty_cues(
        self, director: MusicDirector, game_state: GameState
    ):
        """Subprocess timeout should result in empty cue list from interpret()."""
        proc = _make_completed_process()
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            with patch("asyncio.wait_for", side_effect=asyncio.TimeoutError):
                cues = await director.interpret("The dragon attacks!", game_state)
                assert cues == [], (
                    "Timeout should gracefully return empty cue list"
                )

    @pytest.mark.asyncio
    async def test_timeout_value_is_30_seconds(
        self, director: MusicDirector, game_state: GameState
    ):
        """The timeout for subprocess communication must be 30 seconds."""
        proc = _make_completed_process(
            stdout=_subprocess_json_response("combat", 0.8)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            with patch("asyncio.wait_for", wraps=asyncio.wait_for) as mock_wait:
                await director._call_claude("Battle!", game_state)
                _, kwargs = mock_wait.call_args
                assert kwargs.get("timeout") == 30, (
                    f"Expected 30s timeout, got {kwargs.get('timeout')}"
                )


# ---------------------------------------------------------------------------
# Subprocess not found error handling
# ---------------------------------------------------------------------------


class TestSubprocessNotFound:
    """MusicDirector must handle missing claude CLI gracefully."""

    @pytest.mark.asyncio
    async def test_file_not_found_returns_empty_cues(
        self, director: MusicDirector, game_state: GameState
    ):
        """If claude CLI is not installed, interpret() returns empty list."""
        with patch(
            "asyncio.create_subprocess_exec",
            side_effect=FileNotFoundError("claude not found"),
        ):
            cues = await director.interpret("The dragon attacks!", game_state)
            assert cues == [], (
                "Missing claude CLI should gracefully return empty cue list"
            )

    @pytest.mark.asyncio
    async def test_nonzero_exit_returns_empty_cues(
        self, director: MusicDirector, game_state: GameState
    ):
        """If claude subprocess exits non-zero, interpret() returns empty list."""
        proc = _make_completed_process(
            stdout=b"", stderr=b"Error: something went wrong", returncode=1
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret("The dragon attacks!", game_state)
            assert cues == [], (
                "Non-zero exit code should gracefully return empty cue list"
            )


# ---------------------------------------------------------------------------
# Malformed JSON response handling
# ---------------------------------------------------------------------------


class TestMalformedSubprocessResponse:
    """MusicDirector must handle malformed subprocess output gracefully."""

    @pytest.mark.asyncio
    async def test_non_json_stdout_returns_empty_cues(
        self, director: MusicDirector, game_state: GameState
    ):
        """Non-JSON stdout from subprocess should return empty cues."""
        proc = _make_completed_process(stdout=b"not json at all")
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret("Something happens.", game_state)
            assert cues == []

    @pytest.mark.asyncio
    async def test_empty_stdout_returns_empty_cues(
        self, director: MusicDirector, game_state: GameState
    ):
        """Empty stdout from subprocess should return empty cues."""
        proc = _make_completed_process(stdout=b"")
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret("Something happens.", game_state)
            assert cues == []

    @pytest.mark.asyncio
    async def test_json_envelope_missing_result_field(
        self, director: MusicDirector, game_state: GameState
    ):
        """JSON envelope without 'result' field should return empty cues."""
        bad_envelope = json.dumps({"type": "error", "message": "oops"}).encode()
        proc = _make_completed_process(stdout=bad_envelope)
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret("Something happens.", game_state)
            assert cues == []


# ---------------------------------------------------------------------------
# Empty narrative still short-circuits
# ---------------------------------------------------------------------------


class TestEmptyNarrative:
    """Empty narrative must return empty cues without spawning a subprocess."""

    @pytest.mark.asyncio
    async def test_empty_string_returns_empty(
        self, director: MusicDirector, game_state: GameState
    ):
        cues = await director.interpret("", game_state)
        assert cues == []

    @pytest.mark.asyncio
    async def test_whitespace_returns_empty(
        self, director: MusicDirector, game_state: GameState
    ):
        cues = await director.interpret("   \n\t  ", game_state)
        assert cues == []

    @pytest.mark.asyncio
    async def test_empty_narrative_does_not_call_subprocess(
        self, director: MusicDirector, game_state: GameState
    ):
        """Empty narrative should NOT spawn a subprocess at all."""
        with patch("asyncio.create_subprocess_exec") as mock_exec:
            await director.interpret("", game_state)
            mock_exec.assert_not_called()


# ---------------------------------------------------------------------------
# Integration: interpret() async end-to-end
# ---------------------------------------------------------------------------


class TestInterpretAsync:
    """interpret() must be async and produce valid AudioCues from subprocess."""

    @pytest.mark.asyncio
    async def test_interpret_returns_audio_cues(
        self, director: MusicDirector, game_state: GameState
    ):
        """Full async path: subprocess -> JSON parse -> AudioCues."""
        proc = _make_completed_process(
            stdout=_subprocess_json_response(
                "combat", 0.8, sfx=[{"sfx_id": "sword_clash"}]
            )
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret("Swords clash!", game_state)
            assert len(cues) >= 1
            music = [c for c in cues if c.lane == AudioLane.MUSIC]
            assert len(music) == 1
            assert music[0].mood == MoodCategory.COMBAT
            sfx = [c for c in cues if c.lane == AudioLane.SFX]
            assert len(sfx) == 1
            assert sfx[0].sfx_id == "sword_clash"

    @pytest.mark.asyncio
    async def test_interpret_updates_mood_history(
        self, director: MusicDirector, game_state: GameState
    ):
        """interpret() must still track mood history after migration."""
        proc = _make_completed_process(
            stdout=_subprocess_json_response("combat", 0.8)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            await director.interpret("Battle!", game_state)
            assert len(director.mood_history) == 1
            assert director.mood_history[-1] == MoodCategory.COMBAT
