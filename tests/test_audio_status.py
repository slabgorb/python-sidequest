"""Tests for Audio Status Indicator — Now Playing / Voice Active.

Story 4-12: Audio Status Indicator — Now Playing / Voice Active
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Audio status widget displays current state: playing, paused, stopped
  AC2: Shows track information (title, duration, elapsed time) when playing
  AC3: Widget integrates cleanly into existing layout (info bar area)
  AC4: Widget exposes simple interface for voice synthesis to update state
  AC5: All state changes covered by tests
  AC6: Widget renders correctly with no terminal artifacts
"""

import pytest

from sidequest.ui.app import SidequestApp

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# AC1: AudioStatus widget exists and shows play state
# ---------------------------------------------------------------------------


class TestAudioStatusWidget:
    """A dedicated AudioStatus widget must exist and display play state."""

    def test_audio_status_importable(self):
        """AudioStatus should be importable from sidequest.ui."""
        from sidequest.ui.audio_status import AudioStatus

        assert AudioStatus is not None

    def test_audio_status_is_textual_widget(self):
        """AudioStatus must be a Textual Widget subclass."""
        from textual.widget import Widget

        from sidequest.ui.audio_status import AudioStatus

        assert issubclass(AudioStatus, Widget)

    def test_audio_state_enum_importable(self):
        """AudioState enum should be importable."""
        from sidequest.ui.audio_status import AudioState

        assert hasattr(AudioState, "PLAYING")
        assert hasattr(AudioState, "PAUSED")
        assert hasattr(AudioState, "STOPPED")

    def test_default_state_is_stopped(self):
        """AudioStatus widget should default to STOPPED state."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        widget = AudioStatus()
        assert widget.state == AudioState.STOPPED

    async def test_stopped_state_renders_indicator(self):
        """STOPPED state should render a stopped indicator."""
        from sidequest.ui.audio_status import AudioStatus

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)
            await pilot.pause()
            rendered = str(widget.render())
            assert len(rendered.strip()) > 0, "Stopped state should render content"

    async def test_playing_state_renders_indicator(self):
        """PLAYING state should render a playing indicator."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)
            widget.state = AudioState.PLAYING
            await pilot.pause()
            rendered = str(widget.render())
            assert len(rendered.strip()) > 0, "Playing state should render content"

    async def test_paused_state_renders_indicator(self):
        """PAUSED state should render a paused indicator."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)
            widget.state = AudioState.PAUSED
            await pilot.pause()
            rendered = str(widget.render())
            assert len(rendered.strip()) > 0, "Paused state should render content"

    async def test_each_state_renders_distinctly(self):
        """Each state should produce a visually distinct rendering."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)

            renders = {}
            for state in AudioState:
                widget.state = state
                await pilot.pause()
                renders[state] = str(widget.render())

            assert renders[AudioState.PLAYING] != renders[AudioState.STOPPED], (
                "Playing and stopped should look different"
            )
            assert renders[AudioState.PAUSED] != renders[AudioState.STOPPED], (
                "Paused and stopped should look different"
            )


# ---------------------------------------------------------------------------
# AC2: Track information display
# ---------------------------------------------------------------------------


class TestTrackInfoDisplay:
    """Widget shows track title, duration, and elapsed time when playing."""

    def test_track_info_importable(self):
        """TrackInfo dataclass should be importable."""
        from sidequest.ui.audio_status import TrackInfo

        assert TrackInfo is not None

    def test_track_info_has_required_fields(self):
        """TrackInfo should have title, duration_seconds, and elapsed_seconds."""
        from sidequest.ui.audio_status import TrackInfo

        info = TrackInfo(title="Narration", duration_seconds=120, elapsed_seconds=30)
        assert info.title == "Narration"
        assert info.duration_seconds == 120
        assert info.elapsed_seconds == 30

    async def test_track_title_shown_when_playing(self):
        """Track title should appear in rendered output when playing."""
        from sidequest.ui.audio_status import AudioState, AudioStatus, TrackInfo

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)
            widget.update_track(
                TrackInfo(
                    title="The Dark Forest", duration_seconds=60, elapsed_seconds=10
                )
            )
            widget.state = AudioState.PLAYING
            await pilot.pause()
            rendered = str(widget.render())
            assert "The Dark Forest" in rendered, (
                "Track title should appear in rendered output"
            )

    async def test_elapsed_time_shown_when_playing(self):
        """Elapsed time should appear formatted in output."""
        from sidequest.ui.audio_status import AudioState, AudioStatus, TrackInfo

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)
            widget.update_track(
                TrackInfo(title="Narration", duration_seconds=120, elapsed_seconds=45)
            )
            widget.state = AudioState.PLAYING
            await pilot.pause()
            rendered = str(widget.render())
            # Should show something like "0:45" or "0:45/2:00"
            assert "0:45" in rendered, "Elapsed time should appear formatted"

    async def test_duration_shown_when_playing(self):
        """Total duration should appear formatted in output."""
        from sidequest.ui.audio_status import AudioState, AudioStatus, TrackInfo

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)
            widget.update_track(
                TrackInfo(title="Narration", duration_seconds=120, elapsed_seconds=45)
            )
            widget.state = AudioState.PLAYING
            await pilot.pause()
            rendered = str(widget.render())
            assert "2:00" in rendered, "Duration should appear formatted"

    async def test_no_track_info_when_stopped(self):
        """Track info should not be displayed when stopped."""
        from sidequest.ui.audio_status import AudioState, AudioStatus, TrackInfo

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)
            widget.update_track(
                TrackInfo(title="Some Track", duration_seconds=60, elapsed_seconds=10)
            )
            widget.state = AudioState.STOPPED
            await pilot.pause()
            rendered = str(widget.render())
            assert "Some Track" not in rendered, (
                "Track info should not show when stopped"
            )

    def test_format_time_seconds(self):
        """Time formatting helper should convert seconds to m:ss."""
        from sidequest.ui.audio_status import format_time

        assert format_time(0) == "0:00"
        assert format_time(45) == "0:45"
        assert format_time(120) == "2:00"
        assert format_time(90) == "1:30"
        assert format_time(605) == "10:05"


# ---------------------------------------------------------------------------
# AC3: Layout integration
# ---------------------------------------------------------------------------


class TestLayoutIntegration:
    """AudioStatus must integrate into SidequestApp's info bar area."""

    async def test_app_has_audio_status_widget(self):
        """SidequestApp should include an AudioStatus widget."""
        from sidequest.ui.audio_status import AudioStatus

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#audio-status")
            assert isinstance(widget, AudioStatus), (
                f"Expected AudioStatus, got {type(widget).__name__}"
            )

    async def test_audio_status_in_info_bar_area(self):
        """AudioStatus should be positioned in the info-bar dock area."""
        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            audio = pilot.app.query_one("#audio-status")
            info_bar = pilot.app.query_one("#info-bar")
            # Audio status should be near the info bar (both bottom-docked)
            assert audio.region.y >= info_bar.region.y - 2, (
                "Audio status should be near the info bar area"
            )


# ---------------------------------------------------------------------------
# AC4: Simple interface for voice synthesis updates
# ---------------------------------------------------------------------------


class TestVoiceSynthesisInterface:
    """Widget exposes a simple API for external systems to update state."""

    def test_update_track_method_exists(self):
        """AudioStatus should have an update_track method."""
        from sidequest.ui.audio_status import AudioStatus

        widget = AudioStatus()
        assert hasattr(widget, "update_track")
        assert callable(widget.update_track)

    def test_set_state_updates_state(self):
        """Setting state property should update internal state."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        widget = AudioStatus()
        widget.state = AudioState.PLAYING
        assert widget.state == AudioState.PLAYING

        widget.state = AudioState.PAUSED
        assert widget.state == AudioState.PAUSED

        widget.state = AudioState.STOPPED
        assert widget.state == AudioState.STOPPED

    def test_update_track_stores_info(self):
        """update_track should store the TrackInfo on the widget."""
        from sidequest.ui.audio_status import AudioStatus, TrackInfo

        widget = AudioStatus()
        info = TrackInfo(title="Test", duration_seconds=30, elapsed_seconds=0)
        widget.update_track(info)
        assert widget.track_info == info

    def test_update_track_with_none_clears(self):
        """update_track(None) should clear track info."""
        from sidequest.ui.audio_status import AudioStatus, TrackInfo

        widget = AudioStatus()
        widget.update_track(
            TrackInfo(title="Test", duration_seconds=30, elapsed_seconds=0)
        )
        widget.update_track(None)
        assert widget.track_info is None

    async def test_state_change_triggers_refresh(self):
        """Changing state should trigger a widget refresh."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)
            await pilot.pause()

            initial_render = str(widget.render())
            widget.state = AudioState.PLAYING
            await pilot.pause()
            updated_render = str(widget.render())

            assert initial_render != updated_render, (
                "Render output should change when state changes"
            )


# ---------------------------------------------------------------------------
# AC5: All state transitions covered
# ---------------------------------------------------------------------------


class TestStateTransitions:
    """Every valid state transition should be handled."""

    def test_stopped_to_playing(self):
        """Transition from STOPPED → PLAYING."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        widget = AudioStatus()
        assert widget.state == AudioState.STOPPED
        widget.state = AudioState.PLAYING
        assert widget.state == AudioState.PLAYING

    def test_playing_to_paused(self):
        """Transition from PLAYING → PAUSED."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        widget = AudioStatus()
        widget.state = AudioState.PLAYING
        widget.state = AudioState.PAUSED
        assert widget.state == AudioState.PAUSED

    def test_paused_to_playing(self):
        """Transition from PAUSED → PLAYING (resume)."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        widget = AudioStatus()
        widget.state = AudioState.PAUSED
        widget.state = AudioState.PLAYING
        assert widget.state == AudioState.PLAYING

    def test_playing_to_stopped(self):
        """Transition from PLAYING → STOPPED."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        widget = AudioStatus()
        widget.state = AudioState.PLAYING
        widget.state = AudioState.STOPPED
        assert widget.state == AudioState.STOPPED

    def test_paused_to_stopped(self):
        """Transition from PAUSED → STOPPED."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        widget = AudioStatus()
        widget.state = AudioState.PAUSED
        widget.state = AudioState.STOPPED
        assert widget.state == AudioState.STOPPED

    async def test_rapid_state_changes(self):
        """Widget should handle rapid state changes without errors."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)
            await pilot.pause()

            for state in [
                AudioState.PLAYING,
                AudioState.PAUSED,
                AudioState.PLAYING,
                AudioState.STOPPED,
                AudioState.PLAYING,
            ]:
                widget.state = state

            await pilot.pause()
            assert widget.state == AudioState.PLAYING

    async def test_track_info_cleared_on_stop(self):
        """When transitioning to STOPPED, track title should not render."""
        from sidequest.ui.audio_status import AudioState, AudioStatus, TrackInfo

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)

            widget.update_track(
                TrackInfo(title="Epic Battle", duration_seconds=180, elapsed_seconds=60)
            )
            widget.state = AudioState.PLAYING
            await pilot.pause()
            assert "Epic Battle" in str(widget.render())

            widget.state = AudioState.STOPPED
            await pilot.pause()
            assert "Epic Battle" not in str(widget.render()), (
                "Track info should not render after stopping"
            )


# ---------------------------------------------------------------------------
# AC6: Rendering correctness
# ---------------------------------------------------------------------------


class TestRenderingCorrectness:
    """Widget renders cleanly without terminal artifacts."""

    async def test_widget_has_default_css(self):
        """AudioStatus should define DEFAULT_CSS for proper sizing."""
        from sidequest.ui.audio_status import AudioStatus

        assert hasattr(AudioStatus, "DEFAULT_CSS") or hasattr(
            AudioStatus, "COMPONENT_CLASSES"
        ), "Widget should define DEFAULT_CSS or COMPONENT_CLASSES"

    async def test_render_returns_string(self):
        """render() should return a string (or Rich renderable)."""
        from sidequest.ui.audio_status import AudioStatus

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)
            await pilot.pause()
            rendered = widget.render()
            assert rendered is not None

    async def test_paused_track_still_shows_info(self):
        """Paused state should still show track info (unlike stopped)."""
        from sidequest.ui.audio_status import AudioState, AudioStatus, TrackInfo

        app = SidequestApp()
        async with app.run_test() as pilot:
            widget = AudioStatus()
            await app.mount(widget)
            widget.update_track(
                TrackInfo(title="Tavern Scene", duration_seconds=90, elapsed_seconds=30)
            )
            widget.state = AudioState.PAUSED
            await pilot.pause()
            rendered = str(widget.render())
            assert "Tavern Scene" in rendered, (
                "Paused state should still display track info"
            )

    async def test_full_app_renders_with_audio_status(self):
        """Full app with audio status should render without errors."""
        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            assert pilot.app.query_one("#audio-status") is not None
            assert pilot.app.query_one("#narrative") is not None
            assert pilot.app.query_one("#input-widget") is not None
