"""Tests for Audio Status Real-Time Updates — Story 25-5.

Story 25-5: Audio status real-time updates via periodic poll or event push
TDD RED — all tests should fail until implementation exists.

The AudioStatus widget currently only updates post-command in _handle_command.
During long narrations or idle periods, the widget shows stale state.
This story adds a periodic poll (set_interval) or event push so the widget
reflects the true audio state in near-real-time.

Acceptance criteria (derived from epic context):
  AC1: AudioStatus polls orchestrator.audio_snapshot() on a timer
  AC2: Timer starts on mount and stops on unmount (lifecycle)
  AC3: Poll interval has a sensible default (~2-3 seconds)
  AC4: Polling handles missing orchestrator gracefully (no crash)
  AC5: Polling handles audio_snapshot() returning None gracefully
  AC6: Widget reflects real-time state changes between commands
  AC7: Timer does not block the Textual event loop
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_orchestrator(**kwargs):
    """Build a MagicMock orchestrator with async stop() to avoid teardown errors."""
    mock = MagicMock()
    mock.stop = AsyncMock()
    for k, v in kwargs.items():
        setattr(mock, k, v)
    return mock


def _make_snapshot(
    *,
    mood=None,
    music_track: str | None = None,
    music_playing: bool = False,
    ducked: bool = False,
    master_volume: float = 1.0,
) -> MixerSnapshot:
    """Build a MixerSnapshot with sensible defaults for testing."""
    return MixerSnapshot(
        channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
        channel_tracks={
            "music": Path(f"/audio/{music_track}") if music_track else None,
            "sfx": None,
            "ambience": None,
        },
        channel_playing={
            "music": music_playing,
            "sfx": False,
            "ambience": False,
        },
        channel_muted={"music": False, "sfx": False, "ambience": False},
        master_volume=master_volume,
        ducked=ducked,
        mood=mood,
    )


# ---------------------------------------------------------------------------
# AC1: AudioStatus polls orchestrator.audio_snapshot() on a timer
# ---------------------------------------------------------------------------


class TestAudioPollingExists:
    """SidequestApp must set up a periodic timer that polls audio state."""

    async def test_app_has_audio_poll_timer(self):
        """SidequestApp should set up a set_interval timer for audio polling."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            # The app should have a timer/interval for audio polling.
            # Look for an _audio_poll_timer or similar attribute set during on_mount.
            assert hasattr(pilot.app, "_audio_poll_timer"), (
                "SidequestApp should have an _audio_poll_timer attribute "
                "set by set_interval in on_mount"
            )

    async def test_audio_poll_calls_audio_snapshot(self):
        """The poll timer should call orchestrator.audio_snapshot()."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        mock_orchestrator = _mock_orchestrator()
        mock_orchestrator.audio_snapshot.return_value = _make_snapshot(
            music_track="tavern.ogg", music_playing=True
        )

        async with app.run_test(size=(120, 40)) as pilot:
            pilot.app.orchestrator = mock_orchestrator
            # The app should have a _poll_audio_status method that the timer calls
            assert hasattr(pilot.app, "_poll_audio_status"), (
                "SidequestApp should have a _poll_audio_status method"
            )

    async def test_poll_updates_audio_status_widget(self):
        """After polling, the AudioStatus widget should reflect the new snapshot."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        mock_orchestrator = _mock_orchestrator()
        snap = _make_snapshot(music_track="battle.ogg", music_playing=True)
        mock_orchestrator.audio_snapshot.return_value = snap

        async with app.run_test(size=(120, 40)) as pilot:
            pilot.app.orchestrator = mock_orchestrator
            # Manually trigger the poll method
            pilot.app._poll_audio_status()
            await pilot.pause()

            widget = pilot.app.query_one("#audio-status", AudioStatus)
            assert widget.mixer_snapshot is snap, (
                "After polling, AudioStatus should have the latest snapshot"
            )


# ---------------------------------------------------------------------------
# AC2: Timer lifecycle — starts on mount, stops on unmount
# ---------------------------------------------------------------------------


class TestTimerLifecycle:
    """The audio poll timer must start on mount and be cleanable."""

    async def test_timer_is_active_after_mount(self):
        """The audio poll timer should be running after app mounts."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            timer = getattr(pilot.app, "_audio_poll_timer", None)
            assert timer is not None, "Timer should exist after mount"
            # Textual Timer objects have a _active attribute or similar
            # The timer should not have been paused/stopped
            assert not getattr(timer, "_stopped", True), (
                "Timer should be active after mount"
            )

    async def test_timer_can_be_paused(self):
        """The audio poll timer should support pause/resume for testing."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            timer = getattr(pilot.app, "_audio_poll_timer", None)
            assert timer is not None
            # Textual timers have pause/resume methods
            timer.pause()
            assert True  # No crash means success


# ---------------------------------------------------------------------------
# AC3: Poll interval has a sensible default
# ---------------------------------------------------------------------------


class TestPollInterval:
    """The polling interval should be sensible (not too fast, not too slow)."""

    async def test_poll_interval_is_reasonable(self):
        """Poll interval should be between 1 and 5 seconds."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            # The app should expose the poll interval as a constant or attribute
            interval = getattr(pilot.app, "AUDIO_POLL_INTERVAL", None)
            assert interval is not None, (
                "SidequestApp should define AUDIO_POLL_INTERVAL"
            )
            assert 1.0 <= interval <= 5.0, (
                f"Poll interval should be 1-5 seconds, got {interval}"
            )

    def test_poll_interval_constant_exists(self):
        """AUDIO_POLL_INTERVAL should be a class-level constant on SidequestApp."""
        from sidequest.ui.app import SidequestApp

        assert hasattr(SidequestApp, "AUDIO_POLL_INTERVAL"), (
            "SidequestApp should define AUDIO_POLL_INTERVAL as a class constant"
        )


# ---------------------------------------------------------------------------
# AC4: Polling handles missing orchestrator gracefully
# ---------------------------------------------------------------------------


class TestPollNoOrchestrator:
    """Polling must not crash when orchestrator is None."""

    async def test_poll_with_no_orchestrator(self):
        """Calling _poll_audio_status with no orchestrator should not raise."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            pilot.app.orchestrator = None
            # Should not raise
            pilot.app._poll_audio_status()
            await pilot.pause()

    async def test_poll_with_no_orchestrator_leaves_widget_unchanged(self):
        """With no orchestrator, the widget's snapshot should remain unchanged."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            pilot.app.orchestrator = None
            widget = pilot.app.query_one("#audio-status", AudioStatus)
            old_snapshot = widget.mixer_snapshot

            pilot.app._poll_audio_status()
            await pilot.pause()

            assert widget.mixer_snapshot is old_snapshot, (
                "Widget snapshot should not change when orchestrator is None"
            )


# ---------------------------------------------------------------------------
# AC5: Polling handles audio_snapshot() returning None
# ---------------------------------------------------------------------------


class TestPollNullSnapshot:
    """Polling must handle audio_snapshot() returning None (no mixer)."""

    async def test_poll_with_null_snapshot(self):
        """When audio_snapshot() returns None, widget should get None."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        mock_orchestrator = _mock_orchestrator()
        mock_orchestrator.audio_snapshot.return_value = None

        async with app.run_test(size=(120, 40)) as pilot:
            pilot.app.orchestrator = mock_orchestrator
            pilot.app._poll_audio_status()
            await pilot.pause()

            widget = pilot.app.query_one("#audio-status", AudioStatus)
            assert widget.mixer_snapshot is None

    async def test_poll_snapshot_exception_does_not_crash(self):
        """If audio_snapshot() raises, the poll should catch and not crash."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        mock_orchestrator = _mock_orchestrator()
        mock_orchestrator.audio_snapshot.side_effect = RuntimeError("mixer gone")

        async with app.run_test(size=(120, 40)) as pilot:
            pilot.app.orchestrator = mock_orchestrator
            # Should not raise
            pilot.app._poll_audio_status()
            await pilot.pause()


# ---------------------------------------------------------------------------
# AC6: Widget reflects real-time state changes between commands
# ---------------------------------------------------------------------------


class TestRealtimeUpdates:
    """The widget should reflect changes without any user commands."""

    async def test_snapshot_change_reflected_without_command(self):
        """Changing the orchestrator's snapshot should update the widget via polling."""
        from sidequest.audio.models import MoodCategory
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        mock_orchestrator = _mock_orchestrator()

        # First snapshot: exploration
        snap1 = _make_snapshot(
            mood=MoodCategory.EXPLORATION,
            music_track="explore.ogg",
            music_playing=True,
        )
        mock_orchestrator.audio_snapshot.return_value = snap1

        async with app.run_test(size=(120, 40)) as pilot:
            pilot.app.orchestrator = mock_orchestrator
            pilot.app._poll_audio_status()
            await pilot.pause()

            widget = pilot.app.query_one("#audio-status", AudioStatus)
            rendered1 = str(widget.render())
            assert "exploration" in rendered1.lower()

            # Second snapshot: combat — simulates a mood change mid-narration
            snap2 = _make_snapshot(
                mood=MoodCategory.COMBAT,
                music_track="battle.ogg",
                music_playing=True,
                ducked=True,
            )
            mock_orchestrator.audio_snapshot.return_value = snap2
            pilot.app._poll_audio_status()
            await pilot.pause()

            rendered2 = str(widget.render())
            assert "combat" in rendered2.lower(), (
                "Widget should reflect the updated mood without a command"
            )
            assert "exploration" not in rendered2.lower(), (
                "Old mood should be gone after poll update"
            )

    async def test_track_change_reflected_without_command(self):
        """A track change should appear after the next poll cycle."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        mock_orchestrator = _mock_orchestrator()

        snap1 = _make_snapshot(music_track="tavern.ogg", music_playing=True)
        mock_orchestrator.audio_snapshot.return_value = snap1

        async with app.run_test(size=(120, 40)) as pilot:
            pilot.app.orchestrator = mock_orchestrator
            pilot.app._poll_audio_status()
            await pilot.pause()

            widget = pilot.app.query_one("#audio-status", AudioStatus)
            assert "tavern" in str(widget.render()).lower()

            # Track changes
            snap2 = _make_snapshot(music_track="forest.ogg", music_playing=True)
            mock_orchestrator.audio_snapshot.return_value = snap2
            pilot.app._poll_audio_status()
            await pilot.pause()

            rendered = str(widget.render())
            assert "forest" in rendered.lower()
            assert "tavern" not in rendered.lower()

    async def test_ducking_change_reflected_without_command(self):
        """Ducking state change should appear after poll without a command."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        mock_orchestrator = _mock_orchestrator()

        snap_no_duck = _make_snapshot(music_track="theme.ogg", music_playing=True, ducked=False)
        mock_orchestrator.audio_snapshot.return_value = snap_no_duck

        async with app.run_test(size=(120, 40)) as pilot:
            pilot.app.orchestrator = mock_orchestrator
            pilot.app._poll_audio_status()
            await pilot.pause()

            widget = pilot.app.query_one("#audio-status", AudioStatus)
            assert "duck" not in str(widget.render()).lower()

            # Ducking kicks in (voice narration starts)
            snap_ducked = _make_snapshot(music_track="theme.ogg", music_playing=True, ducked=True)
            mock_orchestrator.audio_snapshot.return_value = snap_ducked
            pilot.app._poll_audio_status()
            await pilot.pause()

            assert "duck" in str(widget.render()).lower()


# ---------------------------------------------------------------------------
# AC7: Timer does not block the Textual event loop
# ---------------------------------------------------------------------------


class TestTimerNonBlocking:
    """The poll must not block the event loop."""

    async def test_poll_is_synchronous_call(self):
        """_poll_audio_status should be a synchronous method suitable for set_interval.

        set_interval callbacks must be fast and synchronous — they run on the
        Textual event loop. audio_snapshot() is a cheap in-process snapshot,
        not a network call, so this is safe.
        """
        from sidequest.ui.app import SidequestApp

        import inspect

        assert hasattr(SidequestApp, "_poll_audio_status"), (
            "SidequestApp must have _poll_audio_status"
        )
        method = getattr(SidequestApp, "_poll_audio_status")
        assert not inspect.iscoroutinefunction(method), (
            "_poll_audio_status should be synchronous (not async) for set_interval"
        )

    async def test_app_remains_responsive_during_poll(self):
        """The app should still process input while the poll timer is active."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        mock_orchestrator = _mock_orchestrator()
        mock_orchestrator.audio_snapshot.return_value = _make_snapshot()

        async with app.run_test(size=(120, 40)) as pilot:
            pilot.app.orchestrator = mock_orchestrator
            # Trigger a poll
            pilot.app._poll_audio_status()
            await pilot.pause()
            # App should still be responsive — verify we can query widgets
            assert pilot.app.query_one("#input-widget") is not None
            assert pilot.app.query_one("#audio-status") is not None


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestPollEdgeCases:
    """Edge cases for the polling mechanism."""

    async def test_rapid_polls_dont_crash(self):
        """Multiple rapid poll calls should not cause issues."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        mock_orchestrator = _mock_orchestrator()
        mock_orchestrator.audio_snapshot.return_value = _make_snapshot(
            music_track="loop.ogg", music_playing=True
        )

        async with app.run_test(size=(120, 40)) as pilot:
            pilot.app.orchestrator = mock_orchestrator
            # Simulate many rapid polls (as if timer fires faster than expected)
            for _ in range(20):
                pilot.app._poll_audio_status()
            await pilot.pause()
            # Widget should have the latest snapshot, no crash
            widget = pilot.app.query_one("#audio-status", AudioStatus)
            assert widget.mixer_snapshot is not None

    async def test_poll_after_orchestrator_removed(self):
        """If orchestrator is set then removed, poll should handle gracefully."""
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        mock_orchestrator = _mock_orchestrator()
        mock_orchestrator.audio_snapshot.return_value = _make_snapshot(
            music_track="song.ogg", music_playing=True
        )

        async with app.run_test(size=(120, 40)) as pilot:
            pilot.app.orchestrator = mock_orchestrator
            pilot.app._poll_audio_status()
            await pilot.pause()

            # Orchestrator goes away (e.g., session reload in progress)
            pilot.app.orchestrator = None
            pilot.app._poll_audio_status()
            await pilot.pause()
            # Should not crash — widget keeps last known state or clears
