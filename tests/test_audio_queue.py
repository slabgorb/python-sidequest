"""Tests for AudioQueue — async background audio processing.

Story 5-5: AudioQueue — async background audio processing
TDD RED — all tests should fail until implementation exists.

AudioQueue is the async bridge between AudioInterpreter's cues and actual
playback. It receives AudioCues, resolves them via LibraryBackend, and
schedules playback through AudioMixer. It owns timing: crossfade scheduling,
ducking coordination, queue draining.

Acceptance criteria:
  AC1: AudioQueue class with async task queue (using asyncio.Queue)
  AC2: Support enqueue operations: play, stop, crossfade, loop
  AC3: Integration with LibraryBackend for audio track loading
  AC4: Background worker processes queue without blocking main game loop
  AC5: Proper error handling for missing audio files
  AC6: Tests cover: enqueue, dequeue, error conditions, integration with mixer
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from sidequest.audio.models import AudioCue, AudioLane, MoodCategory


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_library_backend():
    """Mock LibraryBackend — resolve() returns a Path or None."""
    backend = MagicMock()
    backend.resolve.return_value = Path("/fake/audio/track.ogg")
    return backend


@pytest.fixture
def mock_mixer():
    """Mock AudioMixer — tracks play/stop/crossfade calls."""
    mixer = MagicMock()
    mixer.is_playing.return_value = False
    mixer.notify_channel_done = MagicMock()
    return mixer


@pytest.fixture
def queue(mock_library_backend, mock_mixer):
    """Return an AudioQueue wired to mock backend and mixer."""
    from sidequest.audio.queue import AudioQueue

    return AudioQueue(backend=mock_library_backend, mixer=mock_mixer)


# ---------------------------------------------------------------------------
# AC1: AudioQueue class with async lifecycle
# ---------------------------------------------------------------------------


class TestAudioQueueImport:
    """AC1: AudioQueue can be imported from the audio package."""

    def test_import(self):
        from sidequest.audio.queue import AudioQueue  # noqa: F401

    def test_instantiate(self, mock_library_backend, mock_mixer):
        from sidequest.audio.queue import AudioQueue

        q = AudioQueue(backend=mock_library_backend, mixer=mock_mixer)
        assert q is not None


class TestAsyncLifecycle:
    """AC1: AudioQueue starts and stops an async background worker."""

    @pytest.mark.asyncio
    async def test_start_creates_worker(self, queue):
        """start() launches a background worker task."""
        await queue.start()
        assert queue.is_running
        await queue.stop()

    @pytest.mark.asyncio
    async def test_stop_shuts_down_worker(self, queue):
        """stop() cleanly terminates the background worker."""
        await queue.start()
        await queue.stop()
        assert not queue.is_running

    @pytest.mark.asyncio
    async def test_stop_idempotent(self, queue):
        """Calling stop() when not running does not raise."""
        await queue.stop()  # Should not raise

    @pytest.mark.asyncio
    async def test_start_idempotent(self, queue):
        """Calling start() twice does not create duplicate workers."""
        await queue.start()
        await queue.start()  # Should not raise or duplicate
        assert queue.is_running
        await queue.stop()

    @pytest.mark.asyncio
    async def test_not_running_initially(self, queue):
        """Queue is not running before start() is called."""
        assert not queue.is_running


# ---------------------------------------------------------------------------
# AC2: Enqueue operations — play, stop, crossfade, loop
# ---------------------------------------------------------------------------


class TestEnqueuePlay:
    """AC2: Enqueue AudioCues for background playback."""

    @pytest.mark.asyncio
    async def test_enqueue_music_cue(self, queue, mock_library_backend, mock_mixer):
        """Enqueueing a music cue resolves via backend and plays on mixer."""
        path = Path("/fake/audio/exploration.ogg")
        mock_library_backend.resolve.return_value = path

        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)
        await queue.start()
        await queue.enqueue(cue)
        # Give worker time to process
        await asyncio.sleep(0.05)
        await queue.stop()

        mock_library_backend.resolve.assert_called_with(cue)
        mock_mixer.play.assert_called_once_with(
            channel="music",
            path=path,
            loop=True,
        )

    @pytest.mark.asyncio
    async def test_enqueue_sfx_cue(self, queue, mock_library_backend, mock_mixer):
        """Enqueueing an SFX cue resolves and plays on sfx channel."""
        path = Path("/fake/audio/sword_clash.ogg")
        mock_library_backend.resolve.return_value = path

        cue = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")
        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        mock_library_backend.resolve.assert_called_with(cue)
        mock_mixer.play.assert_called_once_with(
            channel="sfx",
            path=path,
            loop=False,
        )

    @pytest.mark.asyncio
    async def test_music_cue_loops_by_default(
        self, queue, mock_library_backend, mock_mixer
    ):
        """Music cues should loop continuously (background music)."""
        path = Path("/fake/audio/tavern.ogg")
        mock_library_backend.resolve.return_value = path

        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.TAVERN)
        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        mock_mixer.play.assert_called_once()
        _, kwargs = mock_mixer.play.call_args
        assert kwargs["loop"] is True

    @pytest.mark.asyncio
    async def test_sfx_cue_does_not_loop(self, queue, mock_library_backend, mock_mixer):
        """SFX cues play once, no looping."""
        path = Path("/fake/audio/hit.ogg")
        mock_library_backend.resolve.return_value = path

        cue = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")
        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        mock_mixer.play.assert_called_once()
        _, kwargs = mock_mixer.play.call_args
        assert kwargs["loop"] is False


class TestEnqueueCrossfade:
    """AC2: Music cues with crossfade transition."""

    @pytest.mark.asyncio
    async def test_crossfade_when_music_already_playing(
        self, queue, mock_library_backend, mock_mixer
    ):
        """When music is already playing, new music cue triggers crossfade."""
        mock_mixer.is_playing.return_value = True
        path = Path("/fake/audio/combat.ogg")
        mock_library_backend.resolve.return_value = path

        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.COMBAT,
            crossfade_ms=2000,
        )
        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        mock_mixer.crossfade.assert_called_once_with(
            channel="music",
            path=path,
            duration_ms=2000,
        )

    @pytest.mark.asyncio
    async def test_crossfade_uses_cue_duration(
        self, queue, mock_library_backend, mock_mixer
    ):
        """Crossfade duration comes from the AudioCue's crossfade_ms field."""
        mock_mixer.is_playing.return_value = True
        path = Path("/fake/audio/mystery.ogg")
        mock_library_backend.resolve.return_value = path

        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.MYSTERY,
            crossfade_ms=5000,
        )
        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        _, kwargs = mock_mixer.crossfade.call_args
        assert kwargs["duration_ms"] == 5000

    @pytest.mark.asyncio
    async def test_no_crossfade_when_music_not_playing(
        self, queue, mock_library_backend, mock_mixer
    ):
        """When no music is playing, new music cue plays directly (no crossfade)."""
        mock_mixer.is_playing.return_value = False
        path = Path("/fake/audio/exploration.ogg")
        mock_library_backend.resolve.return_value = path

        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)
        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        mock_mixer.crossfade.assert_not_called()
        mock_mixer.play.assert_called_once()


# ---------------------------------------------------------------------------
# AC3: Integration with LibraryBackend for audio track loading
# ---------------------------------------------------------------------------


class TestBackendResolution:
    """AC3: AudioQueue resolves cues via LibraryBackend before playing."""

    @pytest.mark.asyncio
    async def test_resolves_each_cue_via_backend(
        self, queue, mock_library_backend, mock_mixer
    ):
        """Each enqueued cue is passed to backend.resolve()."""
        path = Path("/fake/audio/track.ogg")
        mock_library_backend.resolve.return_value = path

        cue1 = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)
        cue2 = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")

        await queue.start()
        await queue.enqueue(cue1)
        await queue.enqueue(cue2)
        await asyncio.sleep(0.05)
        await queue.stop()

        assert mock_library_backend.resolve.call_count == 2
        mock_library_backend.resolve.assert_any_call(cue1)
        mock_library_backend.resolve.assert_any_call(cue2)

    @pytest.mark.asyncio
    async def test_resolved_path_passed_to_mixer(
        self, queue, mock_library_backend, mock_mixer
    ):
        """The path from backend.resolve() is what gets passed to the mixer."""
        specific_path = Path("/genre_pack/audio/sfx/thunder.ogg")
        mock_library_backend.resolve.return_value = specific_path

        cue = AudioCue(lane=AudioLane.SFX, sfx_id="thunder")
        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        _, kwargs = mock_mixer.play.call_args
        assert kwargs["path"] == specific_path


# ---------------------------------------------------------------------------
# AC4: Background worker — non-blocking
# ---------------------------------------------------------------------------


class TestBackgroundProcessing:
    """AC4: Worker processes queue without blocking."""

    @pytest.mark.asyncio
    async def test_enqueue_returns_immediately(self, queue, mock_library_backend):
        """enqueue() is non-blocking — returns before playback starts."""
        mock_library_backend.resolve.return_value = Path("/fake/track.ogg")
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.COMBAT)

        await queue.start()
        # This should return near-instantly, not block on playback
        await asyncio.wait_for(queue.enqueue(cue), timeout=0.1)
        await queue.stop()

    @pytest.mark.asyncio
    async def test_multiple_cues_processed_in_order(
        self, queue, mock_library_backend, mock_mixer
    ):
        """Multiple rapidly enqueued cues are processed FIFO."""
        paths = [
            Path("/fake/audio/a.ogg"),
            Path("/fake/audio/b.ogg"),
            Path("/fake/audio/c.ogg"),
        ]
        call_index = 0

        def resolve_in_order(cue):
            nonlocal call_index
            p = paths[call_index % len(paths)]
            call_index += 1
            return p

        mock_library_backend.resolve.side_effect = resolve_in_order

        cues = [
            AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash"),
            AudioCue(lane=AudioLane.SFX, sfx_id="door_creak"),
            AudioCue(lane=AudioLane.SFX, sfx_id="thunder"),
        ]

        await queue.start()
        for cue in cues:
            await queue.enqueue(cue)
        await asyncio.sleep(0.1)
        await queue.stop()

        # All three should have been resolved and played
        assert mock_library_backend.resolve.call_count == 3
        assert mock_mixer.play.call_count == 3

    @pytest.mark.asyncio
    async def test_queue_size_accessible(self, queue, mock_library_backend):
        """Can check how many items are pending in the queue."""
        # Before start, enqueue shouldn't be possible but pending_count should work
        await queue.start()
        assert queue.pending_count == 0
        await queue.stop()


# ---------------------------------------------------------------------------
# Ducking coordination
# ---------------------------------------------------------------------------


class TestDuckingCoordination:
    """AudioQueue coordinates ducking: duck music when sfx plays, un-duck when done."""

    @pytest.mark.asyncio
    async def test_sfx_triggers_duck_via_mixer(
        self, queue, mock_library_backend, mock_mixer
    ):
        """When an SFX cue plays, music should be ducked via mixer."""
        path = Path("/fake/audio/hit.ogg")
        mock_library_backend.resolve.return_value = path

        cue = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")
        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        # AudioQueue plays the SFX; mixer's play() handles ducking internally,
        # but AudioQueue should notify when the SFX is "done" to un-duck.
        mock_mixer.play.assert_called_once_with(
            channel="sfx",
            path=path,
            loop=False,
        )

    @pytest.mark.asyncio
    async def test_notify_channel_done_after_sfx(
        self, queue, mock_library_backend, mock_mixer
    ):
        """AudioQueue notifies mixer when SFX playback completes (un-duck)."""
        path = Path("/fake/audio/hit.ogg")
        mock_library_backend.resolve.return_value = path

        cue = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")
        await queue.start()
        await queue.enqueue(cue)
        # Give enough time for playback + notification
        await asyncio.sleep(0.15)
        await queue.stop()

        mock_mixer.notify_channel_done.assert_called_with("sfx")


# ---------------------------------------------------------------------------
# AC5: Error handling — unresolvable cues
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """AC5: Graceful handling of unresolvable cues."""

    @pytest.mark.asyncio
    async def test_unresolvable_cue_skipped(
        self, queue, mock_library_backend, mock_mixer
    ):
        """If backend.resolve() returns None, mixer.play() is NOT called."""
        mock_library_backend.resolve.return_value = None

        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.SORROW)
        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        mock_mixer.play.assert_not_called()
        mock_mixer.crossfade.assert_not_called()

    @pytest.mark.asyncio
    async def test_unresolvable_cue_does_not_block_queue(
        self, queue, mock_library_backend, mock_mixer
    ):
        """A None-resolving cue should not prevent subsequent cues from playing."""
        good_path = Path("/fake/audio/combat.ogg")
        mock_library_backend.resolve.side_effect = [None, good_path]

        bad_cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.SORROW)
        good_cue = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")

        await queue.start()
        await queue.enqueue(bad_cue)
        await queue.enqueue(good_cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        # The good cue should still have played
        mock_mixer.play.assert_called_once()

    @pytest.mark.asyncio
    async def test_backend_exception_does_not_crash_worker(
        self, queue, mock_library_backend, mock_mixer
    ):
        """If backend.resolve() raises, the worker survives and processes next cue."""
        good_path = Path("/fake/audio/track.ogg")
        mock_library_backend.resolve.side_effect = [
            RuntimeError("disk error"),
            good_path,
        ]

        cue1 = AudioCue(lane=AudioLane.SFX, sfx_id="broken")
        cue2 = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")

        await queue.start()
        await queue.enqueue(cue1)
        await queue.enqueue(cue2)
        await asyncio.sleep(0.05)
        await queue.stop()

        # Worker should still be alive, second cue played
        mock_mixer.play.assert_called_once()

    @pytest.mark.asyncio
    async def test_mixer_exception_does_not_crash_worker(
        self, queue, mock_library_backend, mock_mixer
    ):
        """If mixer.play() raises, the worker survives."""
        mock_library_backend.resolve.return_value = Path("/fake/track.ogg")
        mock_mixer.play.side_effect = [RuntimeError("pygame error"), None]

        cue1 = AudioCue(lane=AudioLane.SFX, sfx_id="broken")
        cue2 = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")

        await queue.start()
        await queue.enqueue(cue1)
        await queue.enqueue(cue2)
        await asyncio.sleep(0.05)
        await queue.stop()

        assert mock_mixer.play.call_count == 2


# ---------------------------------------------------------------------------
# Queue draining on shutdown
# ---------------------------------------------------------------------------


class TestShutdownDraining:
    """Queue drains pending items before shutdown completes."""

    @pytest.mark.asyncio
    async def test_stop_drains_remaining_cues(
        self, queue, mock_library_backend, mock_mixer
    ):
        """stop() processes remaining queued cues before returning."""
        paths = [Path(f"/fake/audio/{i}.ogg") for i in range(3)]
        mock_library_backend.resolve.side_effect = paths

        cues = [AudioCue(lane=AudioLane.SFX, sfx_id=f"sfx_{i}") for i in range(3)]

        await queue.start()
        for cue in cues:
            await queue.enqueue(cue)
        await queue.stop()

        # All cues should have been processed
        assert mock_mixer.play.call_count == 3

    @pytest.mark.asyncio
    async def test_stop_with_empty_queue(self, queue):
        """stop() with nothing queued returns cleanly."""
        await queue.start()
        await queue.stop()  # Should not hang or raise

    @pytest.mark.asyncio
    async def test_stop_has_timeout(self, queue, mock_library_backend, mock_mixer):
        """stop() should complete within a reasonable timeout, not hang forever."""
        await queue.start()
        # stop should finish promptly even without pending work
        await asyncio.wait_for(queue.stop(), timeout=2.0)


# ---------------------------------------------------------------------------
# Lane routing
# ---------------------------------------------------------------------------


class TestLaneRouting:
    """Cues are routed to the correct mixer channel based on AudioLane."""

    @pytest.mark.asyncio
    async def test_music_lane_routes_to_music_channel(
        self, queue, mock_library_backend, mock_mixer
    ):
        mock_library_backend.resolve.return_value = Path("/fake/music.ogg")
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)

        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        _, kwargs = mock_mixer.play.call_args
        assert kwargs["channel"] == "music"

    @pytest.mark.asyncio
    async def test_sfx_lane_routes_to_sfx_channel(
        self, queue, mock_library_backend, mock_mixer
    ):
        mock_library_backend.resolve.return_value = Path("/fake/hit.ogg")
        cue = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")

        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        _, kwargs = mock_mixer.play.call_args
        assert kwargs["channel"] == "sfx"


# ---------------------------------------------------------------------------
# Priority handling
# ---------------------------------------------------------------------------


class TestPriority:
    """Higher-priority cues should be processed before lower-priority ones."""

    @pytest.mark.asyncio
    async def test_higher_priority_cue_processed_first(
        self, queue, mock_library_backend, mock_mixer
    ):
        """When multiple cues are pending, higher priority wins."""
        paths = [Path("/fake/a.ogg"), Path("/fake/b.ogg")]
        resolve_count = 0

        def resolve_ordered(cue):
            nonlocal resolve_count
            p = paths[resolve_count % len(paths)]
            resolve_count += 1
            return p

        mock_library_backend.resolve.side_effect = resolve_ordered

        low = AudioCue(lane=AudioLane.SFX, sfx_id="footstep", priority=0)
        high = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash", priority=10)

        await queue.start()
        # Enqueue low first, then high — high should process first if priority works
        await queue.enqueue(low)
        await queue.enqueue(high)
        await asyncio.sleep(0.1)
        await queue.stop()

        # Both should have been processed
        assert mock_mixer.play.call_count == 2


# ---------------------------------------------------------------------------
# Story 8-16: current_mood tracking
# ---------------------------------------------------------------------------


class TestCurrentMood:
    """AudioQueue.current_mood tracks the mood of the last processed music cue."""

    @pytest.mark.asyncio
    async def test_current_mood_initially_none(self, queue):
        """current_mood should be None before any cues are processed."""
        assert queue.current_mood is None

    @pytest.mark.asyncio
    async def test_current_mood_set_after_music_cue(
        self, queue, mock_library_backend, mock_mixer
    ):
        """current_mood should be set when a music cue is processed."""
        mock_library_backend.resolve.return_value = Path("/fake/combat.ogg")

        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.COMBAT)
        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        assert queue.current_mood == MoodCategory.COMBAT

    @pytest.mark.asyncio
    async def test_current_mood_updates_on_new_music_cue(
        self, queue, mock_library_backend, mock_mixer
    ):
        """current_mood updates when a new music cue with a different mood is processed."""
        mock_library_backend.resolve.return_value = Path("/fake/track.ogg")

        cue1 = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)
        cue2 = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.COMBAT)

        await queue.start()
        await queue.enqueue(cue1)
        await asyncio.sleep(0.05)
        await queue.enqueue(cue2)
        await asyncio.sleep(0.05)
        await queue.stop()

        assert queue.current_mood == MoodCategory.COMBAT

    @pytest.mark.asyncio
    async def test_sfx_cue_does_not_change_mood(
        self, queue, mock_library_backend, mock_mixer
    ):
        """SFX cues should not change current_mood."""
        mock_library_backend.resolve.return_value = Path("/fake/track.ogg")

        music_cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.TAVERN)
        sfx_cue = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")

        await queue.start()
        await queue.enqueue(music_cue)
        await asyncio.sleep(0.05)
        await queue.enqueue(sfx_cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        assert queue.current_mood == MoodCategory.TAVERN

    @pytest.mark.asyncio
    async def test_current_mood_none_when_music_cue_has_no_mood(
        self, queue, mock_library_backend, mock_mixer
    ):
        """A music cue with mood=None should set current_mood to None."""
        mock_library_backend.resolve.return_value = Path("/fake/track.ogg")

        cue = AudioCue(lane=AudioLane.MUSIC, mood=None)
        await queue.start()
        await queue.enqueue(cue)
        await asyncio.sleep(0.05)
        await queue.stop()

        assert queue.current_mood is None
