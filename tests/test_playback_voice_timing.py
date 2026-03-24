"""Tests for PlaybackScheduler voice timing integration.

Story 30-6: PlaybackScheduler voice timing integration
TDD RED — all tests should FAIL until implementation exists.

The PlaybackScheduler currently uses a rough text-length estimate
(len(text) * 60ms) for the voice playback window. This story replaces
that estimate with actual voice duration from the TTS synthesis pipeline,
adds voice interruption cancellation, and wires telemetry for hit-rate
analysis.

Acceptance criteria:
  AC1: Narrator agent can pass voice duration (milliseconds) to PlaybackScheduler
       during voice playback start
  AC2: PlaybackScheduler window uses actual voice duration, not hardcoded estimate
  AC3: Voice interruption triggers cancellation signal through CancellationManager
  AC4: Telemetry tracks voice duration vs speculative work completion
  AC5: All tests pass with voice timing mocked in test harness
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.playback_scheduler import (
    PlaybackScheduler,
    SpeculativeTask,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_composer():
    """Mock GamePromptComposer."""
    return MagicMock()


@pytest.fixture
def mock_state():
    """Mock GameState with combat drama_weight."""
    state = MagicMock()
    state.combat = MagicMock()
    state.combat.drama_weight = 0.5
    state.combat.in_combat = False  # Default: not in combat
    return state


@pytest.fixture
def scheduler(mock_composer, mock_state):
    """PlaybackScheduler with default configuration."""
    return PlaybackScheduler(composer=mock_composer, state=mock_state)


def _make_task(
    priority: int = 1,
    name: str = "test_task",
    estimated_cost_ms: int = 1000,
) -> SpeculativeTask:
    """Helper to create a SpeculativeTask."""
    return SpeculativeTask(
        priority=priority,
        name=name,
        estimated_cost_ms=estimated_cost_ms,
        coroutine_factory=AsyncMock(return_value="result"),
    )


def _make_audio_segment(duration_ms: float = 12_000) -> MagicMock:
    """Create a mock AudioSegment with a known duration_ms."""
    seg = MagicMock()
    seg.duration_ms = duration_ms
    seg.data = b"\x00" * int(duration_ms * 32)  # fake PCM data
    seg.sample_rate = 16000
    seg.channels = 1
    return seg


# ===========================================================================
# AC1: Narrator passes actual voice duration to PlaybackScheduler
# ===========================================================================


class TestNarratorPassesActualDuration:
    """Narrator's _process_voice_narration must pass actual TTS duration,
    not a text-length estimate, to PlaybackScheduler.on_playback_start().
    """

    @pytest.mark.asyncio
    async def test_on_playback_start_receives_actual_voice_duration(self):
        """_process_voice_narration sums audio segment durations and passes
        the total to on_playback_start, not len(text) * 60."""
        with (
            patch("sidequest.orchestrator.ClaudeAgent") as MockAgent,
            patch("sidequest.orchestrator.GamePromptComposer") as MockComposer,
            patch("sidequest.orchestrator.SceneInterpreter"),
            patch("sidequest.orchestrator.SubjectExtractor"),
            patch("sidequest.orchestrator.VoicePresetRegistry", return_value=MagicMock()),
            patch("sidequest.orchestrator.EffectsPresetLibrary", return_value=MagicMock()),
            patch("sidequest.orchestrator.VoiceRouter", return_value=MagicMock()),
            patch("sidequest.orchestrator.IntentRouter", return_value=MagicMock()),
            patch("sidequest.orchestrator.AchievementTracker", return_value=MagicMock()),
            patch("sidequest.orchestrator.SessionStats", return_value=MagicMock()),
        ):
            agent = MagicMock()
            agent.send = AsyncMock(return_value="narration")
            agent.session_id = "test"
            MockAgent.return_value = agent

            composer = MagicMock()
            composer.compose_system_prompt = MagicMock(return_value="prompt")
            MockComposer.return_value = composer

            state = MagicMock()
            state.agent_sessions = {}
            state.characters = []
            state.active_tropes = []
            state.location = MagicMock()
            state.combat = MagicMock()
            state.combat.drama_weight = 0.5
            state.combat.in_combat = False
            state.npcs = MagicMock()
            state.hooks = []
            state.to_json.return_value = "{}"

            from sidequest.orchestrator import Orchestrator

            orch = Orchestrator(
                state=state,
                genre_pack=MagicMock(theme=MagicMock(), pacing_threshold=3, tropes=[], audio=None, intent_routing=None, achievements=[]),
                renderer=None,
                save_dir=None,
                voice_adapter=None,
            )

        # Setup mock voice adapter and synthesis stream with known duration
        mock_adapter = MagicMock()
        mock_adapter.is_connected = True
        mock_adapter.stream_voice = AsyncMock()
        mock_adapter.set_ducking = MagicMock()
        orch._voice_adapter = mock_adapter
        orch.voice_adapter = mock_adapter

        # Voice router returns text-preset pairs
        mock_router = MagicMock()
        mock_router.route.return_value = [("A short sentence.", MagicMock())]
        orch.voice_router = mock_router

        # Synthesis produces segments with known total duration: 8500ms
        segment_1 = _make_audio_segment(duration_ms=5000)
        segment_2 = _make_audio_segment(duration_ms=3500)

        async def _fake_synth(pairs):
            # Yields (text, audio_segment, preset) — audio_segment needs duration_ms
            yield "sentence 1", segment_1, {}
            yield "sentence 2", segment_2, {}

        mock_stream = MagicMock()
        mock_stream.synthesize = _fake_synth
        orch._synthesis_stream = mock_stream

        scheduler = getattr(orch, "playback_scheduler", None)
        assert scheduler is not None, "PlaybackScheduler must exist"

        with patch.object(scheduler, "on_playback_start", new_callable=AsyncMock) as mock_start:
            await orch._process_voice_narration("A short sentence.")

            mock_start.assert_called_once()
            call_args = mock_start.call_args
            # The duration must be the actual sum of audio segments (8500ms),
            # NOT the rough text estimate (len("A short sentence.") * 60 = 1080ms)
            if call_args.kwargs.get("duration_ms") is not None:
                actual_duration = call_args.kwargs["duration_ms"]
            else:
                actual_duration = call_args[0][0] if call_args[0] else call_args.kwargs.get("duration_ms")

            text_estimate = len("A short sentence.") * 60
            assert actual_duration != text_estimate, (
                f"on_playback_start received text-length estimate ({text_estimate}ms) "
                f"instead of actual voice duration. Must use TTS synthesis duration."
            )
            assert actual_duration == 8500, (
                f"Expected actual voice duration 8500ms, got {actual_duration}ms"
            )

    @pytest.mark.asyncio
    async def test_voice_duration_passed_as_milliseconds(self):
        """Voice duration is passed in milliseconds (not seconds) to match
        PlaybackScheduler.on_playback_start() signature."""
        with (
            patch("sidequest.orchestrator.ClaudeAgent") as MockAgent,
            patch("sidequest.orchestrator.GamePromptComposer") as MockComposer,
            patch("sidequest.orchestrator.SceneInterpreter"),
            patch("sidequest.orchestrator.SubjectExtractor"),
            patch("sidequest.orchestrator.VoicePresetRegistry", return_value=MagicMock()),
            patch("sidequest.orchestrator.EffectsPresetLibrary", return_value=MagicMock()),
            patch("sidequest.orchestrator.VoiceRouter", return_value=MagicMock()),
            patch("sidequest.orchestrator.IntentRouter", return_value=MagicMock()),
            patch("sidequest.orchestrator.AchievementTracker", return_value=MagicMock()),
            patch("sidequest.orchestrator.SessionStats", return_value=MagicMock()),
        ):
            agent = MagicMock()
            agent.send = AsyncMock(return_value="text")
            agent.session_id = "test"
            MockAgent.return_value = agent
            composer = MagicMock()
            composer.compose_system_prompt = MagicMock(return_value="p")
            MockComposer.return_value = composer

            state = MagicMock()
            state.agent_sessions = {}
            state.characters = []
            state.active_tropes = []
            state.location = MagicMock()
            state.combat = MagicMock()
            state.combat.drama_weight = 0.5
            state.combat.in_combat = False
            state.npcs = MagicMock()
            state.hooks = []
            state.to_json.return_value = "{}"

            from sidequest.orchestrator import Orchestrator

            orch = Orchestrator(
                state=state,
                genre_pack=MagicMock(theme=MagicMock(), pacing_threshold=3, tropes=[], audio=None, intent_routing=None, achievements=[]),
                renderer=None, save_dir=None, voice_adapter=None,
            )

        mock_adapter = MagicMock()
        mock_adapter.is_connected = True
        mock_adapter.stream_voice = AsyncMock()
        mock_adapter.set_ducking = MagicMock()
        orch._voice_adapter = mock_adapter
        orch.voice_adapter = mock_adapter

        mock_router = MagicMock()
        mock_router.route.return_value = [("Hello world.", MagicMock())]
        orch.voice_router = mock_router

        segment = _make_audio_segment(duration_ms=15_000)

        async def _fake_synth(pairs):
            # Yields (text, audio_segment, preset) — audio_segment needs duration_ms
            yield "text", segment, {}

        mock_stream = MagicMock()
        mock_stream.synthesize = _fake_synth
        orch._synthesis_stream = mock_stream

        scheduler = getattr(orch, "playback_scheduler", None)
        assert scheduler is not None

        with patch.object(scheduler, "on_playback_start", new_callable=AsyncMock) as mock_start:
            await orch._process_voice_narration("Hello world.")

            mock_start.assert_called_once()
            call_args = mock_start.call_args
            duration = call_args.kwargs.get("duration_ms") or call_args[0][0]
            # Must be 15000 (ms), not 15 (seconds)
            assert duration >= 1000, (
                f"Duration {duration} looks like seconds, not milliseconds"
            )
            assert duration == 15_000, (
                f"Expected 15000ms, got {duration}ms"
            )


# ===========================================================================
# AC2: PlaybackScheduler uses actual voice duration, not hardcoded
# ===========================================================================


class TestActualVoiceDurationInWindow:
    """PlaybackScheduler window must reflect actual voice duration."""

    @pytest.mark.asyncio
    async def test_window_voice_ms_matches_actual_duration(self, scheduler):
        """After on_playback_start with actual duration, window.voice_ms matches."""
        await scheduler.on_playback_start(duration_ms=12_345, drama_weight=0.5)
        assert scheduler._current_window is not None
        assert scheduler._current_window.voice_ms == 12_345

    @pytest.mark.asyncio
    async def test_on_playback_start_stores_voice_duration_for_telemetry(self, scheduler):
        """PlaybackScheduler stores the voice_duration_ms for later telemetry reporting."""
        await scheduler.on_playback_start(duration_ms=18_000, drama_weight=0.6)
        # The scheduler must track the original voice duration separately
        # from the window estimate (which includes deliberation buffer)
        assert hasattr(scheduler, "_voice_duration_ms"), (
            "PlaybackScheduler must store _voice_duration_ms for telemetry"
        )
        assert scheduler._voice_duration_ms == 18_000, (
            f"Expected stored voice duration 18000, got {scheduler._voice_duration_ms}"
        )

    @pytest.mark.asyncio
    async def test_deadline_uses_actual_duration(self, scheduler):
        """The internal deadline must be based on actual voice duration,
        not a hardcoded estimate."""
        await scheduler.on_playback_start(duration_ms=20_000, drama_weight=0.5)
        # Deadline should be set (already tested in 30-1)
        assert scheduler._deadline is not None
        # The deadline-based window should correspond to 20 seconds
        # (not some text-length calculation)


# ===========================================================================
# AC3: Voice interruption triggers cancellation
# ===========================================================================


class TestVoiceInterruptionCancellation:
    """Voice interruption (mid-stream) must cancel speculative work."""

    @pytest.mark.asyncio
    async def test_on_voice_interrupted_cancels_speculative_work(self, scheduler):
        """A voice interruption signal cancels all running speculative tasks."""
        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)
        assert scheduler.is_active is True

        # Voice interrupted mid-stream — scheduler must have a method for this
        assert hasattr(scheduler, "on_voice_interrupted"), (
            "PlaybackScheduler must expose on_voice_interrupted() for mid-stream cancellation"
        )
        await scheduler.on_voice_interrupted()
        assert scheduler.is_active is False

    @pytest.mark.asyncio
    async def test_on_voice_interrupted_cancels_running_tasks(self, scheduler):
        """Running async tasks are cancelled when voice is interrupted."""
        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        # Spawn a long-running task
        never_done = asyncio.Future()
        task = SpeculativeTask(
            priority=1,
            name="long_running",
            estimated_cost_ms=10_000,
            coroutine_factory=lambda: never_done,
        )
        scheduler.spawn_task(task)

        # Interrupt voice
        await scheduler.on_voice_interrupted()

        # Task group should be cleared
        assert scheduler._task_group is None, (
            "Task group must be None after voice interruption"
        )

    @pytest.mark.asyncio
    async def test_on_voice_interrupted_records_cancellation_metrics(self, scheduler):
        """Voice interruption cancellation is recorded in telemetry."""
        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        never_done = asyncio.Future()
        task = SpeculativeTask(
            priority=1,
            name="will_be_cancelled",
            estimated_cost_ms=10_000,
            coroutine_factory=lambda: never_done,
        )
        scheduler.spawn_task(task)

        await scheduler.on_voice_interrupted()

        metrics = scheduler.get_metrics()
        assert metrics["tasks_cancelled"] >= 1, (
            "Voice interruption must increment tasks_cancelled metric"
        )

    @pytest.mark.asyncio
    async def test_on_voice_interrupted_vs_on_player_input_are_distinct(self, scheduler):
        """on_voice_interrupted and on_player_input are separate signals.
        Voice interruption happens when playback is cut short (skip/mute).
        Player input happens when the player takes their next action.
        Both cancel speculative work, but they're distinct events for telemetry."""
        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        # Both methods must exist as separate callables
        assert callable(getattr(scheduler, "on_voice_interrupted", None)), (
            "on_voice_interrupted must be callable"
        )
        assert callable(getattr(scheduler, "on_player_input", None)), (
            "on_player_input must be callable"
        )
        # They must not be the same method
        assert scheduler.on_voice_interrupted is not scheduler.on_player_input, (
            "on_voice_interrupted and on_player_input should be distinct methods"
        )

    @pytest.mark.asyncio
    async def test_voice_interruption_safe_when_idle(self, scheduler):
        """Calling on_voice_interrupted when scheduler is idle is a no-op."""
        assert scheduler.is_active is False
        await scheduler.on_voice_interrupted()
        assert scheduler.is_active is False


# ===========================================================================
# AC4: Telemetry tracks voice duration vs speculative work completion
# ===========================================================================


class TestVoiceDurationTelemetry:
    """Telemetry must track voice duration and whether speculative work
    completed before voice playback ended."""

    @pytest.mark.asyncio
    async def test_metrics_include_voice_duration_ms(self, scheduler):
        """get_metrics() must include voice_duration_ms after playback starts."""
        await scheduler.on_playback_start(duration_ms=12_000, drama_weight=0.5)
        metrics = scheduler.get_metrics()
        assert "voice_duration_ms" in metrics, (
            "Metrics must include 'voice_duration_ms' for hit rate analysis"
        )
        assert metrics["voice_duration_ms"] == 12_000

    @pytest.mark.asyncio
    async def test_metrics_include_speculative_ready_count(self, scheduler):
        """Metrics should track how many speculative tasks completed before
        voice playback ended."""
        await scheduler.on_playback_start(duration_ms=12_000, drama_weight=0.5)
        metrics = scheduler.get_metrics()
        assert "tasks_completed_before_voice_end" in metrics, (
            "Metrics must include 'tasks_completed_before_voice_end' "
            "for hit rate correlation (30-5)"
        )

    @pytest.mark.asyncio
    async def test_voice_duration_in_metrics_reset_on_new_playback(self, scheduler):
        """Voice duration metrics reset when a new playback window starts."""
        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.5)
        await scheduler.on_playback_start(duration_ms=25_000, drama_weight=0.8)

        metrics = scheduler.get_metrics()
        assert metrics["voice_duration_ms"] == 25_000, (
            "voice_duration_ms should reflect the latest playback, not accumulate"
        )

    @pytest.mark.asyncio
    async def test_completed_before_voice_end_counted_correctly(self, scheduler):
        """A task that completes while voice is still playing increments
        tasks_completed_before_voice_end."""
        await scheduler.on_playback_start(duration_ms=30_000, drama_weight=0.5)

        # Spawn a task that completes instantly
        instant_task = SpeculativeTask(
            priority=1,
            name="instant",
            estimated_cost_ms=100,
            coroutine_factory=AsyncMock(return_value="done"),
        )
        scheduler.spawn_task(instant_task)

        # Let the event loop run the task
        await asyncio.sleep(0.01)

        metrics = scheduler.get_metrics()
        assert metrics.get("tasks_completed_before_voice_end", 0) >= 1, (
            "Instantly-completed task should count as completed before voice end"
        )


# ===========================================================================
# AC5: Voice timing mocked in test harness
# ===========================================================================


class TestVoiceTimingMockability:
    """The voice timing integration must be mockable for the test harness."""

    @pytest.mark.asyncio
    async def test_scheduler_accepts_zero_voice_duration(self, scheduler):
        """Zero voice duration (no voice) is handled gracefully."""
        await scheduler.on_playback_start(duration_ms=0, drama_weight=0.5)
        assert scheduler.is_active is True
        metrics = scheduler.get_metrics()
        assert metrics.get("voice_duration_ms", -1) == 0

    @pytest.mark.asyncio
    async def test_scheduler_accepts_very_short_voice_duration(self, scheduler):
        """Very short voice (< 1s) still creates a usable window."""
        await scheduler.on_playback_start(duration_ms=500, drama_weight=0.5)
        assert scheduler.is_active is True
        assert scheduler._current_window is not None
        # Minimum window floor should still apply
        assert scheduler._current_window.total_ms >= 8_000

    @pytest.mark.asyncio
    async def test_scheduler_accepts_very_long_voice_duration(self, scheduler):
        """Very long voice (> 35s) is clamped to max window."""
        await scheduler.on_playback_start(duration_ms=60_000, drama_weight=0.5)
        assert scheduler._current_window is not None
        assert scheduler._current_window.total_ms <= 35_000

    @pytest.mark.asyncio
    async def test_voice_duration_field_is_numeric_after_playback(self, scheduler):
        """_voice_duration_ms must be a numeric type after on_playback_start."""
        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.5)
        voice_dur = getattr(scheduler, "_voice_duration_ms", None)
        assert voice_dur is not None, (
            "_voice_duration_ms must be set after on_playback_start"
        )
        assert isinstance(voice_dur, (int, float)), (
            f"_voice_duration_ms must be numeric, got {type(voice_dur)}"
        )


# ===========================================================================
# Edge cases and paranoia
# ===========================================================================


class TestVoiceTimingEdgeCases:
    """Edge cases a paranoid teth engineer would worry about."""

    @pytest.mark.asyncio
    async def test_multiple_interruptions_are_safe(self, scheduler):
        """Multiple rapid voice interruptions don't crash or double-cancel."""
        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)
        await scheduler.on_voice_interrupted()
        await scheduler.on_voice_interrupted()  # Second interruption is no-op
        assert scheduler.is_active is False

    @pytest.mark.asyncio
    async def test_interruption_then_new_playback_resets(self, scheduler):
        """After interruption, a new playback start resets everything cleanly."""
        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.5)
        await scheduler.on_voice_interrupted()
        assert scheduler.is_active is False

        await scheduler.on_playback_start(duration_ms=20_000, drama_weight=0.8)
        assert scheduler.is_active is True
        assert scheduler._current_window.voice_ms == 20_000

    @pytest.mark.asyncio
    async def test_voice_duration_negative_clamped(self, scheduler):
        """Negative voice duration is treated as 0."""
        await scheduler.on_playback_start(duration_ms=-500, drama_weight=0.5)
        metrics = scheduler.get_metrics()
        voice_dur = metrics.get("voice_duration_ms", -1)
        assert voice_dur >= 0, (
            f"Negative voice duration should be clamped to 0, got {voice_dur}"
        )

    @pytest.mark.asyncio
    async def test_concurrent_playback_and_interruption(self, scheduler):
        """Starting new playback while a previous one is active should
        cancel the old tasks before starting fresh."""
        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.3)

        # Spawn a never-completing task
        never_done = asyncio.Future()
        task = SpeculativeTask(
            priority=1,
            name="old_task",
            estimated_cost_ms=9000,
            coroutine_factory=lambda: never_done,
        )
        scheduler.spawn_task(task)

        # New playback starts — old tasks should be cancelled
        await scheduler.on_playback_start(duration_ms=20_000, drama_weight=0.7)
        assert scheduler.is_active is True
        # The new playback should store the new voice duration
        assert hasattr(scheduler, "_voice_duration_ms"), (
            "_voice_duration_ms must exist after on_playback_start"
        )
        assert scheduler._voice_duration_ms == 20_000, (
            f"Expected voice duration 20000 after restart, got {scheduler._voice_duration_ms}"
        )
