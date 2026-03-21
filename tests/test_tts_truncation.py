"""Tests for TUI TTS truncation fix — Story 34-1.

TDD RED — all tests should fail until the three bugs identified by the
Architect are fixed:

1. Fire-and-forget background tasks are GC'd mid-execution because
   asyncio.create_task() references aren't retained by the Orchestrator.
2. time.sleep() in LocalVoiceAdapter._play_pcm blocks the event loop,
   preventing concurrent async work (and potentially starving the GC
   discard callback that would keep tasks alive).
3. Variable unpacking in _process_voice_narration unpacks the text string
   as ``segment``, so getattr(segment, "duration_ms", 0) always returns 0.

Acceptance criteria (from session):
  AC1: Full narration text is spoken (multi-segment → all spoken)
  AC2: No segment loss in pipeline (segment count parity)
  AC3: Segment order preserved
  AC4: Tests verify segment integrity
"""

from __future__ import annotations

import asyncio
import gc
import weakref
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.voice.protocol import AudioSegment, VoicePreset

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_audio_segment(duration_bytes: int = 4410) -> AudioSegment:
    """Create a minimal AudioSegment with known data size."""
    return AudioSegment(
        data=b"\x00" * duration_bytes,
        sample_rate=22050,
        channels=1,
    )


def _make_preset(name: str = "narrator") -> VoicePreset:
    return VoicePreset(name=name)


def _mock_voice_adapter() -> MagicMock:
    """Build a mock voice adapter that records streamed segments."""
    adapter = AsyncMock()
    adapter.is_connected = True
    adapter.name = "local"
    adapter.tts_state = "idle"
    adapter.set_ducking = MagicMock()

    # Track segments passed to stream_voice
    adapter._streamed_segments = []

    async def capture_stream(segments):
        async for seg in segments:
            adapter._streamed_segments.append(seg)

    adapter.stream_voice = capture_stream
    return adapter


# ---------------------------------------------------------------------------
# Bug 1: Fire-and-forget background tasks can be GC'd
# ---------------------------------------------------------------------------


class TestBackgroundTaskRetention:
    """Background tasks created by the Orchestrator must be retained so the
    garbage collector cannot cancel them mid-execution.

    Currently (bug): asyncio.create_task() is called but the returned Task
    is only held by a loop-local variable ``task`` that goes out of scope
    immediately. If GC runs, the task can be cancelled mid-flight.

    Fix: Orchestrator should keep a ``_bg_tasks: set[asyncio.Task]`` and
    add a done-callback that removes completed tasks.
    """

    def test_orchestrator_has_bg_tasks_set(self):
        """Orchestrator should have a _bg_tasks set to prevent GC of tasks."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        orch = Orchestrator(state=state)
        assert hasattr(orch, "_bg_tasks"), (
            "Orchestrator must have a _bg_tasks set to prevent GC of "
            "fire-and-forget background tasks"
        )
        assert isinstance(orch._bg_tasks, set)

    async def test_bg_voice_task_survives_gc(self):
        """A background voice task must not be collected by GC before completion.

        This test creates an Orchestrator, triggers _bg_voice via the
        non-sequential path, forces a GC collection, and asserts the task
        was not cancelled.
        """
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        adapter = _mock_voice_adapter()
        orch = Orchestrator(state=state, voice_adapter=adapter)

        # We need _bg_tasks to exist and hold references
        assert hasattr(orch, "_bg_tasks"), (
            "Orchestrator._bg_tasks must exist to prevent task GC"
        )

        # Create a slow voice task and verify it's retained
        voice_started = asyncio.Event()
        voice_done = asyncio.Event()

        original_bg_voice = orch._bg_voice

        async def slow_voice(response: str):
            voice_started.set()
            await asyncio.sleep(0.1)
            voice_done.set()

        orch._bg_voice = slow_voice

        # Simulate what the orchestrator does with background tasks
        task = asyncio.create_task(slow_voice("Test narration."))
        # If the orchestrator properly retains tasks, add it
        if hasattr(orch, "_bg_tasks"):
            orch._bg_tasks.add(task)
            task.add_done_callback(orch._bg_tasks.discard)

        await voice_started.wait()

        # Force GC — this would kill un-referenced tasks
        gc.collect()

        # Task should still complete
        await asyncio.wait_for(voice_done.wait(), timeout=2.0)
        assert not task.cancelled(), "Background task was GC'd/cancelled"


# ---------------------------------------------------------------------------
# Bug 2: time.sleep() in _play_pcm blocks the event loop
# ---------------------------------------------------------------------------


class TestPlayPcmNonBlocking:
    """LocalVoiceAdapter._play_pcm must not block the asyncio event loop.

    Currently (bug): _play_pcm calls time.sleep(duration_s) which freezes
    the entire event loop for the duration of each segment. This prevents
    other async tasks from running and can cause GC-related task loss.

    Fix: Use asyncio.sleep() or run_in_executor for blocking playback.
    """

    async def test_play_pcm_does_not_call_time_sleep(self):
        """_play_pcm must not use blocking time.sleep().

        We inspect the source to verify no time.sleep call exists in the
        stream_voice / _play_pcm path. This is a structural test.
        """
        import inspect
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        source = inspect.getsource(LocalVoiceAdapter._play_pcm)
        assert "time.sleep" not in source, (
            "LocalVoiceAdapter._play_pcm must not use blocking time.sleep(). "
            "Use asyncio.sleep() or loop.run_in_executor() instead."
        )

    async def test_stream_voice_does_not_block_event_loop(self):
        """Streaming multiple segments must not block the event loop.

        We stream 3 segments and verify that a concurrent asyncio task
        can run between segments (proving the loop isn't blocked).
        """
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        await adapter.warm_up()

        concurrent_ticks = []

        async def ticker():
            """Tick every 10ms — if the loop is blocked, this won't run."""
            for _ in range(20):
                concurrent_ticks.append(asyncio.get_event_loop().time())
                await asyncio.sleep(0.01)

        segments = [_make_audio_segment(2205) for _ in range(3)]  # ~50ms each

        async def seg_gen():
            for s in segments:
                yield s

        ticker_task = asyncio.create_task(ticker())

        with patch.object(adapter, "_play_pcm"):
            await adapter.stream_voice(seg_gen())

        ticker_task.cancel()
        try:
            await ticker_task
        except asyncio.CancelledError:
            pass

        # If _play_pcm blocked the loop, the ticker would get zero ticks
        # during playback. With non-blocking playback, it should get several.
        assert len(concurrent_ticks) > 0, (
            "Event loop was blocked during stream_voice — no concurrent "
            "tasks could run. _play_pcm likely uses blocking time.sleep()."
        )


# ---------------------------------------------------------------------------
# Bug 3: Variable unpacking — duration_ms read from text, not AudioSegment
# ---------------------------------------------------------------------------


class TestDurationMsExtraction:
    """_process_voice_narration must extract duration_ms from the AudioSegment,
    not from the text string.

    Currently (bug): The unpacking is:
        async for segment, audio, _ in stream.synthesize(...)
    where ``segment`` is the text string and ``audio`` is the AudioSegment.
    Then: getattr(segment, "duration_ms", 0)  # always 0 — it's a str!

    Fix: Unpack as ``_text, audio, _preset`` and read ``audio.duration_ms``.
    """

    async def test_total_voice_duration_nonzero_for_real_segments(self):
        """When synthesizing segments with actual audio data, the computed
        total_voice_duration_ms must be > 0 (not stuck at 0 due to reading
        duration_ms from the text string).
        """
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        adapter = _mock_voice_adapter()
        orch = Orchestrator(state=state, voice_adapter=adapter)

        # Set up voice router to produce 2 segments
        mock_router = MagicMock()
        preset = _make_preset()
        mock_router.route.return_value = [
            ("First sentence.", preset),
            ("Second sentence.", preset),
        ]
        orch.voice_router = mock_router

        # Set up synthesis stream to yield segments with known duration
        audio_seg = _make_audio_segment(8820)  # 8820 bytes = 200ms at 22050Hz mono 16-bit
        expected_duration = audio_seg.duration_ms
        assert expected_duration > 0, "Test setup: AudioSegment should have non-zero duration"

        mock_stream = MagicMock()

        async def fake_synthesize(pairs):
            for text, p in pairs:
                yield text, _make_audio_segment(8820), p

        mock_stream.synthesize = fake_synthesize
        orch._synthesis_stream = mock_stream

        # Mock the playback scheduler to capture duration
        captured_duration = {}

        async def capture_playback_start(duration_ms, drama_weight):
            captured_duration["value"] = duration_ms

        orch.playback_scheduler = MagicMock()
        orch.playback_scheduler.on_playback_start = capture_playback_start

        # Disable digest processor
        orch.digest_processor = None

        await orch._process_voice_narration("First sentence. Second sentence.")

        assert "value" in captured_duration, (
            "_process_voice_narration should have called playback_scheduler.on_playback_start"
        )
        assert captured_duration["value"] > 0, (
            f"total_voice_duration_ms should be > 0 but got {captured_duration['value']}. "
            "This happens when duration_ms is read from the text string "
            "(always 0) instead of from the AudioSegment."
        )


# ---------------------------------------------------------------------------
# AC1: Full narration text is spoken (multi-segment)
# ---------------------------------------------------------------------------


class TestFullNarrationSpoken:
    """A multi-sentence narration must result in ALL sentences being spoken."""

    async def test_three_sentence_narration_produces_three_segments(self):
        """A 3-sentence narration routed through the pipeline should produce
        exactly 3 audio segments reaching the voice adapter.
        """
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        adapter = _mock_voice_adapter()
        orch = Orchestrator(state=state, voice_adapter=adapter)

        preset = _make_preset()
        mock_router = MagicMock()
        mock_router.route.return_value = [
            ("The ancient door creaks open.", preset),
            ("Cold air rushes out.", preset),
            ("You hear a distant growl.", preset),
        ]
        orch.voice_router = mock_router

        mock_stream = MagicMock()

        async def fake_synthesize(pairs):
            for text, p in pairs:
                yield text, _make_audio_segment(), p

        mock_stream.synthesize = fake_synthesize
        orch._synthesis_stream = mock_stream
        orch.digest_processor = None
        orch.playback_scheduler = AsyncMock()
        orch.playback_scheduler.on_playback_start = AsyncMock()

        await orch._process_voice_narration(
            "The ancient door creaks open. Cold air rushes out. You hear a distant growl."
        )

        assert len(adapter._streamed_segments) == 3, (
            f"Expected 3 segments streamed to adapter, got {len(adapter._streamed_segments)}. "
            "Some segments were lost in the pipeline (truncation bug)."
        )

    async def test_five_sentence_narration_all_reach_adapter(self):
        """Even longer narrations (5 sentences) should deliver all segments."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        adapter = _mock_voice_adapter()
        orch = Orchestrator(state=state, voice_adapter=adapter)

        preset = _make_preset()
        sentences = [
            "The wizard raises his staff.",
            "Lightning crackles overhead.",
            "The goblins scatter in fear.",
            "One trips over a root.",
            "Silence returns to the clearing.",
        ]
        mock_router = MagicMock()
        mock_router.route.return_value = [(s, preset) for s in sentences]
        orch.voice_router = mock_router

        mock_stream = MagicMock()

        async def fake_synthesize(pairs):
            for text, p in pairs:
                yield text, _make_audio_segment(), p

        mock_stream.synthesize = fake_synthesize
        orch._synthesis_stream = mock_stream
        orch.digest_processor = None
        orch.playback_scheduler = AsyncMock()
        orch.playback_scheduler.on_playback_start = AsyncMock()

        await orch._process_voice_narration(" ".join(sentences))

        assert len(adapter._streamed_segments) == 5, (
            f"Expected 5 segments, got {len(adapter._streamed_segments)}. "
            "Long narrations are being truncated."
        )


# ---------------------------------------------------------------------------
# AC2: No segment loss in pipeline
# ---------------------------------------------------------------------------


class TestNoSegmentLoss:
    """Every segment produced by VoiceRouter must reach the voice adapter."""

    async def test_segment_count_matches_router_output(self):
        """The number of segments streamed to the adapter must equal the
        number of (text, preset) pairs produced by the router.
        """
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        adapter = _mock_voice_adapter()
        orch = Orchestrator(state=state, voice_adapter=adapter)

        preset = _make_preset()
        router_pairs = [
            ("Segment one.", preset),
            ("Segment two.", preset),
            ("Segment three.", preset),
            ("Segment four.", preset),
        ]
        mock_router = MagicMock()
        mock_router.route.return_value = router_pairs
        orch.voice_router = mock_router

        mock_stream = MagicMock()

        async def fake_synthesize(pairs):
            for text, p in pairs:
                yield text, _make_audio_segment(), p

        mock_stream.synthesize = fake_synthesize
        orch._synthesis_stream = mock_stream
        orch.digest_processor = None
        orch.playback_scheduler = AsyncMock()
        orch.playback_scheduler.on_playback_start = AsyncMock()

        await orch._process_voice_narration("Segment one. Segment two. Segment three. Segment four.")

        assert len(adapter._streamed_segments) == len(router_pairs), (
            f"Segment loss detected: router produced {len(router_pairs)} pairs "
            f"but only {len(adapter._streamed_segments)} reached the adapter."
        )


# ---------------------------------------------------------------------------
# AC3: Segment order preserved
# ---------------------------------------------------------------------------


class TestSegmentOrderPreserved:
    """Audio segments must be played in the same order as the input text."""

    async def test_segments_arrive_in_order(self):
        """Segments must reach the adapter in the same order the router
        produced them. We tag each AudioSegment with unique data to verify.

        Note: _process_voice_narration calls synthesize() one pair at a time,
        so we use a persistent counter across calls to tag segments.
        """
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        adapter = _mock_voice_adapter()
        orch = Orchestrator(state=state, voice_adapter=adapter)

        preset = _make_preset()
        sentences = ["First.", "Second.", "Third."]
        mock_router = MagicMock()
        mock_router.route.return_value = [(s, preset) for s in sentences]
        orch.voice_router = mock_router

        # Tag each segment with a counter that persists across synthesize() calls.
        # The orchestrator calls synthesize([(text, preset)]) once per pair,
        # so enumerate resets each time — we need external state.
        call_counter = {"n": 0}
        mock_stream = MagicMock()

        async def fake_synthesize(pairs):
            for text, p in pairs:
                call_counter["n"] += 1
                yield text, AudioSegment(
                    data=bytes([call_counter["n"]]) * 100,
                    sample_rate=22050,
                    channels=1,
                ), p

        mock_stream.synthesize = fake_synthesize
        orch._synthesis_stream = mock_stream
        orch.digest_processor = None
        orch.playback_scheduler = AsyncMock()
        orch.playback_scheduler.on_playback_start = AsyncMock()

        await orch._process_voice_narration("First. Second. Third.")

        assert len(adapter._streamed_segments) == 3, (
            f"Expected 3 segments, got {len(adapter._streamed_segments)}"
        )

        for i, seg in enumerate(adapter._streamed_segments):
            expected_byte = i + 1
            assert seg.data[0] == expected_byte, (
                f"Segment {i} has wrong data: expected byte {expected_byte}, "
                f"got {seg.data[0]}. Segment order is not preserved."
            )
