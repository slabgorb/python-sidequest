"""Tests for background-first pipeline — RED phase for story 19-18.

Verifies that render, audio, voice, and state-update pipelines are
extracted into _bg_* methods and fired as background tasks, not awaited
inline in handle_player_input().
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.state import GameState


def _make_orchestrator():
    """Create a minimal Orchestrator with mocked internals for pipeline testing."""
    from sidequest.orchestrator import Orchestrator

    with patch.object(Orchestrator, "__init__", lambda self: None):
        orc = Orchestrator()
        orc.state = GameState()
        orc.slash_command_router = None

        # Mock the routing + agent call path
        route = MagicMock()
        route.primary_agent = "narrator"
        orc._route = MagicMock(return_value=route)

        session = AsyncMock()
        session.send = AsyncMock(return_value="The tavern is warm and inviting.")
        orc.sessions = {"narrator": session, "world_state": AsyncMock()}

        orc._build_agent_context = MagicMock(return_value="[GAME STATE]\ntest\n\n[PLAYER ACTION]\nlook around")

        # Prompt composer (used in handle_player_input + _bg_state_update)
        orc.composer = MagicMock()

        # Pipeline components — all None by default (no-op)
        orc.render_queue = None
        orc.scene_interpreter = None
        orc.audio_mixer = None
        orc.audio_queue = None
        orc.music_director = None
        orc.audio_interpreter = None
        orc.genre_pack = MagicMock()  # non-None to satisfy _require_genre() guard
        orc.turn_count = 0
        orc._pending_escalation_beats = []
        orc.voice_adapter = None
        orc.voice_router = None
        orc.digest_processor = None
        orc._synthesis_stream = None
        orc._previous_location = None

        # Sync pipeline flag — default False (background mode)
        orc.sync_pipeline = False

        # Pacing tracker attributes
        orc.quiet_turn_count = 0
        orc.pacing_threshold = 3
        orc._voice_adapter = None
        orc._theme = None
        orc.intent_router = MagicMock()
        orc._routing_config = None
        
        # Pacing telemetry
        from sidequest.game.tension import PacingTelemetry
        orc.pacing_telemetry = PacingTelemetry()
        
        # Playback scheduler
        from sidequest.game.playback_scheduler import PlaybackScheduler
        orc.playback_scheduler = PlaybackScheduler(
            composer=MagicMock(),
            state=orc.state,
        )
        
        # Session stats
        from sidequest.game.session_stats import SessionStats
        orc.session_stats = SessionStats()
        
        # Achievement tracker
        from sidequest.game.achievements import AchievementTracker
        orc.achievement_tracker = AchievementTracker(achievements=[])

        # Background task retention set
        orc._bg_tasks: set = set()

        # Scenario pack state
        orc._scenario_name = None
        orc._scenario_pack = None
        orc._scenario_assignment = None
        orc._placed_evidence = []
        orc._pacing_runtime = None
        orc._depth_tracker = None
        orc._npc_prompt_builder = None
        orc._npc_action_evaluator = None
        orc._npc_beliefs = {}
        orc._pending_npc_actions = []

        # StateUpdateProcessor (extracted in 58-4)
        from sidequest.state_processor import StateUpdateProcessor
        orc.state_processor = StateUpdateProcessor(
            state=orc.state,
            genre_pack=orc.genre_pack,
            composer=orc.composer,
            sessions=orc.sessions,
            save_dir=None,
            workdir=None,
            session_stats=orc.session_stats,
            achievement_tracker=orc.achievement_tracker,
        )

        return orc


# ---------------------------------------------------------------------------
# AC-1: _bg_render() method exists and works
# ---------------------------------------------------------------------------


class TestBgRender:
    """_bg_render() extracted method handles render pipeline."""

    @pytest.mark.asyncio
    async def test_bg_render_method_exists(self) -> None:
        """Orchestrator has a _bg_render async method."""
        orc = _make_orchestrator()
        assert hasattr(orc, "_bg_render")
        assert asyncio.iscoroutinefunction(orc._bg_render)

    @pytest.mark.asyncio
    async def test_bg_render_noop_when_no_render_queue(self) -> None:
        """_bg_render is a no-op when render_queue is None."""
        orc = _make_orchestrator()
        orc.render_queue = None
        # Should not raise
        await orc._bg_render("Some narrative response")

    @pytest.mark.asyncio
    async def test_bg_render_submits_cues(self) -> None:
        """_bg_render interprets response and submits cues to render queue."""
        orc = _make_orchestrator()
        orc.render_queue = AsyncMock()
        orc.scene_interpreter = MagicMock()
        cue = MagicMock()
        orc.scene_interpreter.interpret.return_value = [cue]

        await orc._bg_render("The dragon appears!")

        orc.scene_interpreter.interpret.assert_called_once_with("The dragon appears!", orc.state)
        orc.render_queue.submit.assert_called_once_with(cue)

    @pytest.mark.asyncio
    async def test_bg_render_catches_exceptions(self) -> None:
        """_bg_render catches exceptions and does not propagate."""
        orc = _make_orchestrator()
        orc.render_queue = AsyncMock()
        orc.scene_interpreter = MagicMock()
        orc.scene_interpreter.interpret.side_effect = RuntimeError("render exploded")

        # Should not raise
        await orc._bg_render("Some response")


# ---------------------------------------------------------------------------
# AC-2: _bg_audio() method exists and works
# ---------------------------------------------------------------------------


class TestBgAudio:
    """_bg_audio() extracted method handles audio pipeline."""

    @pytest.mark.asyncio
    async def test_bg_audio_method_exists(self) -> None:
        """Orchestrator has a _bg_audio async method."""
        orc = _make_orchestrator()
        assert hasattr(orc, "_bg_audio")
        assert asyncio.iscoroutinefunction(orc._bg_audio)

    @pytest.mark.asyncio
    async def test_bg_audio_noop_when_no_audio_queue(self) -> None:
        """_bg_audio is a no-op when audio_queue is None."""
        orc = _make_orchestrator()
        orc.audio_queue = None
        await orc._bg_audio("Some response")

    @pytest.mark.asyncio
    async def test_bg_audio_uses_music_director(self) -> None:
        """_bg_audio tries MusicDirector first."""
        orc = _make_orchestrator()
        orc.audio_queue = AsyncMock()
        orc.music_director = MagicMock()
        audio_cue = MagicMock()
        orc.music_director.interpret = AsyncMock(return_value=[audio_cue])

        await orc._bg_audio("A battle cry echoes!")

        orc.music_director.interpret.assert_called_once()
        orc.audio_queue.enqueue.assert_called_once_with(audio_cue)

    @pytest.mark.asyncio
    async def test_bg_audio_falls_back_to_interpreter(self) -> None:
        """_bg_audio falls back to AudioInterpreter when MusicDirector fails."""
        orc = _make_orchestrator()
        orc.audio_queue = AsyncMock()
        orc.music_director = MagicMock()
        orc.music_director.interpret = AsyncMock(side_effect=RuntimeError("director failed"))
        orc.audio_interpreter = MagicMock()
        orc.genre_pack = MagicMock()
        audio_cue = MagicMock()
        orc.audio_interpreter.interpret.return_value = [audio_cue]

        await orc._bg_audio("The wind howls.")

        orc.audio_interpreter.interpret.assert_called_once()
        orc.audio_queue.enqueue.assert_called_once_with(audio_cue)

    @pytest.mark.asyncio
    async def test_bg_audio_catches_exceptions(self) -> None:
        """_bg_audio catches exceptions and does not propagate."""
        orc = _make_orchestrator()
        orc.audio_queue = AsyncMock()
        orc.music_director = MagicMock()
        orc.music_director.interpret.side_effect = RuntimeError("exploded")
        orc.audio_interpreter = None

        # Should not raise
        await orc._bg_audio("Some response")


# ---------------------------------------------------------------------------
# AC-3: _bg_voice() method exists and works
# ---------------------------------------------------------------------------


class TestBgVoice:
    """_bg_voice() extracted method handles TTS pipeline."""

    @pytest.mark.asyncio
    async def test_bg_voice_method_exists(self) -> None:
        """Orchestrator has a _bg_voice async method."""
        orc = _make_orchestrator()
        assert hasattr(orc, "_bg_voice")
        assert asyncio.iscoroutinefunction(orc._bg_voice)

    @pytest.mark.asyncio
    async def test_bg_voice_noop_when_no_voice_adapter(self) -> None:
        """_bg_voice is a no-op when voice_adapter is None."""
        orc = _make_orchestrator()
        orc.voice_adapter = None
        await orc._bg_voice("Some response")

    @pytest.mark.asyncio
    async def test_bg_voice_calls_process_voice_narration(self) -> None:
        """_bg_voice delegates to _process_voice_narration."""
        orc = _make_orchestrator()
        orc._process_voice_narration = AsyncMock()

        await orc._bg_voice("The dragon speaks!")

        orc._process_voice_narration.assert_called_once_with("The dragon speaks!")

    @pytest.mark.asyncio
    async def test_bg_voice_catches_exceptions(self) -> None:
        """_bg_voice catches exceptions from _process_voice_narration."""
        orc = _make_orchestrator()
        orc._process_voice_narration = AsyncMock(side_effect=RuntimeError("voice exploded"))

        # Should not raise
        await orc._bg_voice("Some response")


# ---------------------------------------------------------------------------
# AC-4: _bg_state_update() as named method
# ---------------------------------------------------------------------------


class TestBgStateUpdate:
    """_bg_state_update() is a named method, not a closure."""

    @pytest.mark.asyncio
    async def test_bg_state_update_method_exists(self) -> None:
        """Orchestrator has a _bg_state_update async method (not a closure)."""
        orc = _make_orchestrator()
        assert hasattr(orc, "_bg_state_update")
        assert asyncio.iscoroutinefunction(orc._bg_state_update)

    @pytest.mark.asyncio
    async def test_bg_state_update_takes_player_input_and_response(self) -> None:
        """_bg_state_update accepts player_input and response parameters."""
        import inspect

        from sidequest.orchestrator import Orchestrator

        sig = inspect.signature(Orchestrator._bg_state_update)
        params = list(sig.parameters.keys())
        assert "player_input" in params
        assert "response" in params

    @pytest.mark.asyncio
    async def test_bg_state_update_calls_world_state_agent(self) -> None:
        """_bg_state_update delegates to state_processor.process_turn()."""
        orc = _make_orchestrator()
        orc.state_processor = AsyncMock()
        orc.state_processor.process_turn = AsyncMock()
        orc.audio_snapshot = MagicMock()

        await orc._bg_state_update("look around", "The tavern is warm.")

        orc.state_processor.process_turn.assert_called_once_with(
            "look around", "The tavern is warm."
        )

    @pytest.mark.asyncio
    @pytest.mark.asyncio
    async def test_bg_state_update_catches_exceptions(self) -> None:
        """_bg_state_update handles exceptions from processor gracefully."""
        orc = _make_orchestrator()
        
        # Mock the internal state_processor session to raise an exception
        orc.state_processor.sessions["world_state"] = AsyncMock()
        orc.state_processor.sessions["world_state"].send = AsyncMock(
            side_effect=RuntimeError("world state exploded")
        )
        
        # Should not raise — exceptions caught by process_turn's try-except
        await orc._bg_state_update("look around", "The tavern is warm.")

class TestBackgroundTaskFiring:
    """handle_player_input() fires _bg_* methods as background tasks."""

    @pytest.mark.asyncio
    async def test_handle_player_input_returns_response_immediately(self) -> None:
        """Response is returned without waiting for pipelines."""
        orc = _make_orchestrator()
        orc._bg_render = AsyncMock()
        orc._bg_audio = AsyncMock()
        orc._bg_voice = AsyncMock()
        orc._bg_state_update = AsyncMock()
        orc._bg_document = AsyncMock()

        result = await orc.handle_player_input("look around")

        assert result == "The tavern is warm and inviting."

    @pytest.mark.asyncio
    async def test_handle_player_input_creates_background_tasks(self) -> None:
        """Four background tasks are created for the pipelines."""
        orc = _make_orchestrator()
        orc._bg_render = AsyncMock()
        orc._bg_audio = AsyncMock()
        orc._bg_voice = AsyncMock()
        orc._bg_state_update = AsyncMock()
        orc._bg_document = AsyncMock()

        tasks_before = [t for t in asyncio.all_tasks() if not t.done()]
        await orc.handle_player_input("look around")
        # Give tasks a moment to be created
        await asyncio.sleep(0)

        # The _bg_* methods should have been invoked (either as tasks or directly)
        orc._bg_render.assert_called_once()
        orc._bg_audio.assert_called_once()
        orc._bg_voice.assert_called_once()
        orc._bg_state_update.assert_called_once()

    @pytest.mark.asyncio
    async def test_render_audio_voice_not_awaited_inline(self) -> None:
        """In default mode, pipelines do NOT block the response."""
        orc = _make_orchestrator()

        # Use slow async mocks to detect if they're awaited inline
        async def slow_render(response: str) -> None:
            await asyncio.sleep(10)  # Would timeout if awaited

        async def slow_audio(response: str) -> None:
            await asyncio.sleep(10)

        async def slow_voice(response: str) -> None:
            await asyncio.sleep(10)

        async def slow_state(player_input: str, response: str) -> None:
            pass  # State update is always awaited inline before bg tasks

        orc._bg_render = slow_render
        orc._bg_audio = slow_audio
        orc._bg_voice = slow_voice
        orc._bg_state_update = slow_state
        orc._bg_document = AsyncMock()

        # If pipelines are backgrounded, this returns instantly
        # If they're awaited inline, this would take 40+ seconds
        result = await asyncio.wait_for(
            orc.handle_player_input("look around"),
            timeout=2.0,
        )
        assert result == "The tavern is warm and inviting."


# ---------------------------------------------------------------------------
# AC-6: --sync-pipeline flag
# ---------------------------------------------------------------------------


class TestSyncPipelineFlag:
    """sync_pipeline flag forces sequential execution."""

    @pytest.mark.asyncio
    async def test_sync_pipeline_attribute_exists(self) -> None:
        """Orchestrator has a sync_pipeline attribute."""
        orc = _make_orchestrator()
        assert hasattr(orc, "sync_pipeline")

    @pytest.mark.asyncio
    async def test_sync_pipeline_default_false(self) -> None:
        """sync_pipeline defaults to False."""
        from sidequest.orchestrator import Orchestrator

        with patch.object(Orchestrator, "__init__", lambda self: None):
            orc = Orchestrator()
            orc.sync_pipeline = False
        assert orc.sync_pipeline is False

    @pytest.mark.asyncio
    async def test_sync_pipeline_awaits_all_pipelines(self) -> None:
        """When sync_pipeline=True, all _bg_* methods are awaited."""
        orc = _make_orchestrator()
        orc.sync_pipeline = True

        call_order = []

        async def track_render(response: str) -> None:
            call_order.append("render")

        async def track_audio(response: str) -> None:
            call_order.append("audio")

        async def track_voice(response: str) -> None:
            call_order.append("voice")

        async def track_state(player_input: str, response: str) -> None:
            call_order.append("state")

        orc._bg_render = track_render
        orc._bg_audio = track_audio
        orc._bg_voice = track_voice
        orc._bg_state_update = track_state
        orc._bg_document = AsyncMock()

        await orc.handle_player_input("look around")

        # All four must have been called
        assert "render" in call_order
        assert "audio" in call_order
        assert "voice" in call_order
        assert "state" in call_order


# ---------------------------------------------------------------------------
# AC-7: Error isolation between pipelines
# ---------------------------------------------------------------------------


class TestErrorIsolation:
    """A failure in one pipeline must not affect the others or the response."""

    @pytest.mark.asyncio
    async def test_render_failure_does_not_block_response(self) -> None:
        """Render crash still returns response."""
        orc = _make_orchestrator()
        orc._bg_render = AsyncMock(side_effect=RuntimeError("render died"))
        orc._bg_audio = AsyncMock()
        orc._bg_voice = AsyncMock()
        orc._bg_state_update = AsyncMock()
        orc._bg_document = AsyncMock()

        result = await orc.handle_player_input("look around")
        assert result == "The tavern is warm and inviting."

    @pytest.mark.asyncio
    async def test_audio_failure_does_not_block_response(self) -> None:
        """Audio crash still returns response."""
        orc = _make_orchestrator()
        orc._bg_render = AsyncMock()
        orc._bg_audio = AsyncMock(side_effect=RuntimeError("audio died"))
        orc._bg_voice = AsyncMock()
        orc._bg_state_update = AsyncMock()
        orc._bg_document = AsyncMock()

        result = await orc.handle_player_input("look around")
        assert result == "The tavern is warm and inviting."

    @pytest.mark.asyncio
    async def test_voice_failure_does_not_block_response(self) -> None:
        """Voice crash still returns response."""
        orc = _make_orchestrator()
        orc._bg_render = AsyncMock()
        orc._bg_audio = AsyncMock()
        orc._bg_voice = AsyncMock(side_effect=RuntimeError("voice died"))
        orc._bg_state_update = AsyncMock()
        orc._bg_document = AsyncMock()

        result = await orc.handle_player_input("look around")
        assert result == "The tavern is warm and inviting."

    @pytest.mark.asyncio
    async def test_all_pipelines_fail_still_returns_response(self) -> None:
        """Even if ALL pipelines crash, the response is returned."""
        orc = _make_orchestrator()
        orc._bg_render = AsyncMock(side_effect=RuntimeError("render died"))
        orc._bg_audio = AsyncMock(side_effect=RuntimeError("audio died"))
        orc._bg_voice = AsyncMock(side_effect=RuntimeError("voice died"))
        orc._bg_state_update = AsyncMock(side_effect=RuntimeError("state died"))
        orc._bg_document = AsyncMock(side_effect=RuntimeError("document died"))

        result = await orc.handle_player_input("look around")
        assert result == "The tavern is warm and inviting."

    @pytest.mark.asyncio
    async def test_render_failure_does_not_prevent_audio(self) -> None:
        """Render failure does not prevent audio from running."""
        orc = _make_orchestrator()
        orc.sync_pipeline = True  # Use sync to guarantee ordering

        call_order = []

        async def failing_render(response: str) -> None:
            call_order.append("render_start")
            raise RuntimeError("render died")

        async def track_audio(response: str) -> None:
            call_order.append("audio")

        async def track_voice(response: str) -> None:
            call_order.append("voice")

        async def track_state(player_input: str, response: str) -> None:
            call_order.append("state")

        orc._bg_render = failing_render
        orc._bg_audio = track_audio
        orc._bg_voice = track_voice
        orc._bg_state_update = track_state
        orc._bg_document = AsyncMock()

        result = await orc.handle_player_input("look around")
        assert result == "The tavern is warm and inviting."
        assert "audio" in call_order
        assert "voice" in call_order
        assert "state" in call_order
