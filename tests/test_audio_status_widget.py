"""Tests for AudioStatus widget enhancements — mood + track display.

Story 5-12: AudioStatus widget enhancement — mood + track display
TDD RED — all tests should fail until implementation exists.

This extends the existing AudioStatus widget (story 4-12) with:
  - MixerSnapshot: frozen snapshot of AudioMixer state for the widget
  - update_state(snapshot): refresh widget from mixer state
  - Mood display (MoodCategory from audio.models)
  - Per-channel track name display
  - Per-channel volume level display
  - Ducking indicator
  - Mute indicator per channel
  - Graceful no-audio / empty state
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# MixerSnapshot — data transfer object for mixer → widget
# ---------------------------------------------------------------------------


class TestMixerSnapshotExists:
    """MixerSnapshot must be importable and hold mixer state."""

    def test_mixer_snapshot_importable(self):
        """MixerSnapshot should be importable from audio_status module."""
        from sidequest.ui.audio_status import MixerSnapshot

        assert MixerSnapshot is not None

    def test_mixer_snapshot_has_channel_volumes(self):
        """MixerSnapshot must carry per-channel volume levels."""
        from sidequest.ui.audio_status import MixerSnapshot

        snap = MixerSnapshot(
            channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
            channel_tracks={"music": None, "sfx": None, "ambience": None},
            channel_playing={"music": False, "sfx": False, "ambience": False},
            channel_muted={"music": False, "sfx": False, "ambience": False},
            master_volume=1.0,
            ducked=False,
            mood=None,
        )
        assert snap.channel_volumes["music"] == 0.8
        assert snap.channel_volumes["ambience"] == 0.5

    def test_mixer_snapshot_has_channel_tracks(self):
        """MixerSnapshot must carry per-channel current track paths."""
        from sidequest.ui.audio_status import MixerSnapshot

        snap = MixerSnapshot(
            channel_volumes={"music": 1.0, "sfx": 1.0, "ambience": 1.0},
            channel_tracks={
                "music": Path("/audio/tavern_theme.ogg"),
                "sfx": None,
                "ambience": Path("/audio/rain.ogg"),
            },
            channel_playing={"music": True, "sfx": False, "ambience": True},
            channel_muted={"music": False, "sfx": False, "ambience": False},
            master_volume=1.0,
            ducked=False,
            mood=None,
        )
        assert snap.channel_tracks["music"] == Path("/audio/tavern_theme.ogg")
        assert snap.channel_tracks["sfx"] is None

    def test_mixer_snapshot_has_ducked_flag(self):
        """MixerSnapshot must carry the ducking state."""
        from sidequest.ui.audio_status import MixerSnapshot

        snap = MixerSnapshot(
            channel_volumes={"music": 1.0, "sfx": 1.0, "ambience": 1.0},
            channel_tracks={"music": None, "sfx": None, "ambience": None},
            channel_playing={"music": False, "sfx": False, "ambience": False},
            channel_muted={"music": False, "sfx": False, "ambience": False},
            master_volume=1.0,
            ducked=True,
            mood=None,
        )
        assert snap.ducked is True

    def test_mixer_snapshot_has_mood(self):
        """MixerSnapshot must carry the current mood category."""
        from sidequest.audio.models import MoodCategory
        from sidequest.ui.audio_status import MixerSnapshot

        snap = MixerSnapshot(
            channel_volumes={"music": 1.0, "sfx": 1.0, "ambience": 1.0},
            channel_tracks={"music": None, "sfx": None, "ambience": None},
            channel_playing={"music": False, "sfx": False, "ambience": False},
            channel_muted={"music": False, "sfx": False, "ambience": False},
            master_volume=1.0,
            ducked=False,
            mood=MoodCategory.COMBAT,
        )
        assert snap.mood == MoodCategory.COMBAT

    def test_mixer_snapshot_has_muted_channels(self):
        """MixerSnapshot must carry per-channel mute state."""
        from sidequest.ui.audio_status import MixerSnapshot

        snap = MixerSnapshot(
            channel_volumes={"music": 1.0, "sfx": 1.0, "ambience": 1.0},
            channel_tracks={"music": None, "sfx": None, "ambience": None},
            channel_playing={"music": False, "sfx": False, "ambience": False},
            channel_muted={"music": True, "sfx": False, "ambience": False},
            master_volume=1.0,
            ducked=False,
            mood=None,
        )
        assert snap.channel_muted["music"] is True
        assert snap.channel_muted["sfx"] is False

    def test_mixer_snapshot_has_master_volume(self):
        """MixerSnapshot must carry master volume."""
        from sidequest.ui.audio_status import MixerSnapshot

        snap = MixerSnapshot(
            channel_volumes={"music": 1.0, "sfx": 1.0, "ambience": 1.0},
            channel_tracks={"music": None, "sfx": None, "ambience": None},
            channel_playing={"music": False, "sfx": False, "ambience": False},
            channel_muted={"music": False, "sfx": False, "ambience": False},
            master_volume=0.7,
            ducked=False,
            mood=None,
        )
        assert snap.master_volume == 0.7

    def test_mixer_snapshot_has_playing_state(self):
        """MixerSnapshot must carry per-channel playing state."""
        from sidequest.ui.audio_status import MixerSnapshot

        snap = MixerSnapshot(
            channel_volumes={"music": 1.0, "sfx": 1.0, "ambience": 1.0},
            channel_tracks={"music": None, "sfx": None, "ambience": None},
            channel_playing={"music": True, "sfx": False, "ambience": True},
            channel_muted={"music": False, "sfx": False, "ambience": False},
            master_volume=1.0,
            ducked=False,
            mood=None,
        )
        assert snap.channel_playing["music"] is True
        assert snap.channel_playing["sfx"] is False


# ---------------------------------------------------------------------------
# update_state() method
# ---------------------------------------------------------------------------


class TestUpdateStateMethod:
    """AudioStatus must expose update_state(snapshot) to refresh from mixer."""

    def test_update_state_method_exists(self):
        """AudioStatus should have an update_state method."""
        from sidequest.ui.audio_status import AudioStatus

        widget = AudioStatus()
        assert hasattr(widget, "update_state")
        assert callable(widget.update_state)

    def test_update_state_stores_snapshot(self):
        """update_state should store the MixerSnapshot on the widget."""
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        snap = MixerSnapshot(
            channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
            channel_tracks={"music": None, "sfx": None, "ambience": None},
            channel_playing={"music": False, "sfx": False, "ambience": False},
            channel_muted={"music": False, "sfx": False, "ambience": False},
            master_volume=1.0,
            ducked=False,
            mood=None,
        )
        widget.update_state(snap)
        assert widget.mixer_snapshot is snap

    def test_update_state_with_none_clears_snapshot(self):
        """update_state(None) should clear the mixer snapshot."""
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        snap = MixerSnapshot(
            channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
            channel_tracks={"music": None, "sfx": None, "ambience": None},
            channel_playing={"music": False, "sfx": False, "ambience": False},
            channel_muted={"music": False, "sfx": False, "ambience": False},
            master_volume=1.0,
            ducked=False,
            mood=None,
        )
        widget.update_state(snap)
        widget.update_state(None)
        assert widget.mixer_snapshot is None


# ---------------------------------------------------------------------------
# Mood display
# ---------------------------------------------------------------------------


class TestMoodDisplay:
    """Widget must display the current mood from the mixer snapshot."""

    def test_mood_shown_in_render(self):
        """Current mood name should appear in rendered output."""
        from sidequest.audio.models import MoodCategory
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
                channel_tracks={
                    "music": Path("/audio/combat.ogg"),
                    "sfx": None,
                    "ambience": None,
                },
                channel_playing={"music": True, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=MoodCategory.COMBAT,
            )
        )
        rendered = str(widget.render())
        assert "combat" in rendered.lower(), (
            f"Mood 'combat' should appear in rendered output, got: {rendered}"
        )

    def test_tavern_mood_shown(self):
        """Tavern mood should render distinctly."""
        from sidequest.audio.models import MoodCategory
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.6, "sfx": 1.0, "ambience": 0.5},
                channel_tracks={
                    "music": Path("/audio/tavern.ogg"),
                    "sfx": None,
                    "ambience": None,
                },
                channel_playing={"music": True, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=MoodCategory.TAVERN,
            )
        )
        rendered = str(widget.render())
        assert "tavern" in rendered.lower(), (
            f"Mood 'tavern' should appear in rendered output, got: {rendered}"
        )

    def test_exploration_mood_shown(self):
        """Exploration mood should render distinctly."""
        from sidequest.audio.models import MoodCategory
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.5, "sfx": 1.0, "ambience": 0.5},
                channel_tracks={
                    "music": Path("/audio/explore.ogg"),
                    "sfx": None,
                    "ambience": None,
                },
                channel_playing={"music": True, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=MoodCategory.EXPLORATION,
            )
        )
        rendered = str(widget.render())
        assert "exploration" in rendered.lower(), (
            f"Mood 'exploration' should appear in rendered output, got: {rendered}"
        )

    def test_no_mood_shows_no_mood_label(self):
        """When mood is None, the widget should not show a mood label."""
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.5, "sfx": 1.0, "ambience": 0.5},
                channel_tracks={"music": None, "sfx": None, "ambience": None},
                channel_playing={"music": False, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=None,
            )
        )
        rendered = str(widget.render())
        # Should not contain any mood category name when mood is None
        for mood_name in ("combat", "tavern", "exploration", "tension", "triumph"):
            assert mood_name not in rendered.lower(), (
                f"No mood should be shown when mood is None, but found '{mood_name}'"
            )


# ---------------------------------------------------------------------------
# Track name display
# ---------------------------------------------------------------------------


class TestTrackDisplay:
    """Widget must display current track name/path per channel."""

    def test_music_track_name_shown(self):
        """Music channel track name should appear in rendered output."""
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
                channel_tracks={
                    "music": Path("/audio/tavern_theme.ogg"),
                    "sfx": None,
                    "ambience": None,
                },
                channel_playing={"music": True, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=None,
            )
        )
        rendered = str(widget.render())
        assert "tavern_theme" in rendered.lower(), (
            f"Track name should appear in output, got: {rendered}"
        )

    def test_ambience_track_name_shown(self):
        """Ambience channel track name should appear when playing."""
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
                channel_tracks={
                    "music": None,
                    "sfx": None,
                    "ambience": Path("/audio/rain_loop.ogg"),
                },
                channel_playing={"music": False, "sfx": False, "ambience": True},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=None,
            )
        )
        rendered = str(widget.render())
        assert "rain_loop" in rendered.lower(), (
            f"Ambience track name should appear, got: {rendered}"
        )

    def test_no_track_when_not_playing(self):
        """Channels with no track should not show a track name."""
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 1.0, "sfx": 1.0, "ambience": 1.0},
                channel_tracks={"music": None, "sfx": None, "ambience": None},
                channel_playing={"music": False, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=None,
            )
        )
        rendered = str(widget.render())
        assert ".ogg" not in rendered.lower(), (
            f"No track names should appear when nothing is playing, got: {rendered}"
        )


# ---------------------------------------------------------------------------
# Volume level display
# ---------------------------------------------------------------------------


class TestVolumeDisplay:
    """Widget must display volume levels per channel."""

    def test_volume_levels_shown(self):
        """Per-channel volume levels should appear in output."""
        from sidequest.audio.models import MoodCategory
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
                channel_tracks={
                    "music": Path("/audio/combat.ogg"),
                    "sfx": None,
                    "ambience": None,
                },
                channel_playing={"music": True, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=MoodCategory.COMBAT,
            )
        )
        rendered = str(widget.render())
        # Volume should be shown as percentage or decimal
        assert "80" in rendered or "0.8" in rendered, (
            f"Music volume 0.8 should appear as 80% or 0.8, got: {rendered}"
        )

    def test_master_volume_shown(self):
        """Master volume should appear in the rendered output."""
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 1.0, "sfx": 1.0, "ambience": 1.0},
                channel_tracks={"music": None, "sfx": None, "ambience": None},
                channel_playing={"music": False, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=0.6,
                ducked=False,
                mood=None,
            )
        )
        rendered = str(widget.render())
        assert "60" in rendered or "0.6" in rendered, (
            f"Master volume 0.6 should appear as 60% or 0.6, got: {rendered}"
        )


# ---------------------------------------------------------------------------
# Ducking indicator
# ---------------------------------------------------------------------------


class TestDuckingIndicator:
    """Widget must show a ducking indicator when music is ducked."""

    def test_ducking_indicator_shown_when_ducked(self):
        """A ducking indicator should be visible when ducked=True."""
        from sidequest.audio.models import MoodCategory
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.3, "sfx": 1.0, "ambience": 0.3},
                channel_tracks={
                    "music": Path("/audio/combat.ogg"),
                    "sfx": Path("/audio/sword.ogg"),
                    "ambience": None,
                },
                channel_playing={"music": True, "sfx": True, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=True,
                mood=MoodCategory.COMBAT,
            )
        )
        rendered = str(widget.render())
        # Should contain some ducking indicator — duck emoji, text, or icon
        duck_indicators = ("duck", "🔉", "ducked", "⇣")
        assert any(ind in rendered.lower() for ind in duck_indicators), (
            f"Ducking indicator should appear when ducked, got: {rendered}"
        )

    def test_no_ducking_indicator_when_not_ducked(self):
        """No ducking indicator should appear when ducked=False."""
        from sidequest.audio.models import MoodCategory
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
                channel_tracks={
                    "music": Path("/audio/combat.ogg"),
                    "sfx": None,
                    "ambience": None,
                },
                channel_playing={"music": True, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=MoodCategory.COMBAT,
            )
        )
        rendered = str(widget.render())
        assert "duck" not in rendered.lower(), (
            f"No ducking indicator when not ducked, got: {rendered}"
        )


# ---------------------------------------------------------------------------
# Mute indicator
# ---------------------------------------------------------------------------


class TestMuteIndicator:
    """Widget must show mute indicator when a channel is muted."""

    def test_muted_channel_shows_indicator(self):
        """A muted channel should display a mute indicator."""
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
                channel_tracks={
                    "music": Path("/audio/theme.ogg"),
                    "sfx": None,
                    "ambience": None,
                },
                channel_playing={"music": True, "sfx": False, "ambience": False},
                channel_muted={"music": True, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=None,
            )
        )
        rendered = str(widget.render())
        mute_indicators = ("mute", "🔇", "🔈", "✕")
        assert any(ind in rendered.lower() for ind in mute_indicators), (
            f"Mute indicator should appear for muted channel, got: {rendered}"
        )

    def test_unmuted_channel_no_mute_indicator(self):
        """Unmuted channels should not show mute indicators."""
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
                channel_tracks={
                    "music": Path("/audio/theme.ogg"),
                    "sfx": None,
                    "ambience": None,
                },
                channel_playing={"music": True, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=None,
            )
        )
        rendered = str(widget.render())
        assert "mute" not in rendered.lower(), (
            f"No mute indicator when no channels muted, got: {rendered}"
        )


# ---------------------------------------------------------------------------
# No-audio / empty state
# ---------------------------------------------------------------------------


class TestNoAudioState:
    """Widget must handle no-audio state gracefully."""

    def test_no_snapshot_shows_no_audio(self):
        """Without a mixer snapshot, widget should show a 'no audio' state."""
        from sidequest.ui.audio_status import AudioStatus

        widget = AudioStatus()
        # Don't call update_state — no mixer connected
        rendered = str(widget.render())
        no_audio_indicators = ("no audio", "stopped", "silent", "—", "no mixer")
        assert any(ind in rendered.lower() for ind in no_audio_indicators), (
            f"Should show no-audio state without snapshot, got: {rendered}"
        )

    def test_all_channels_stopped_shows_idle(self):
        """When all channels are stopped, should show an idle/silent state."""
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 1.0, "sfx": 1.0, "ambience": 1.0},
                channel_tracks={"music": None, "sfx": None, "ambience": None},
                channel_playing={"music": False, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=None,
            )
        )
        rendered = str(widget.render())
        # Should indicate nothing is playing
        idle_indicators = ("silent", "idle", "stopped", "no audio", "—")
        assert any(ind in rendered.lower() for ind in idle_indicators), (
            f"Should show idle state when nothing playing, got: {rendered}"
        )

    def test_update_state_none_returns_to_no_audio(self):
        """Clearing snapshot with None should return to no-audio state."""
        from sidequest.audio.models import MoodCategory
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
                channel_tracks={
                    "music": Path("/audio/combat.ogg"),
                    "sfx": None,
                    "ambience": None,
                },
                channel_playing={"music": True, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=MoodCategory.COMBAT,
            )
        )
        widget.update_state(None)
        rendered = str(widget.render())
        assert "combat" not in rendered.lower(), (
            f"After clearing snapshot, mood should not appear, got: {rendered}"
        )


# ---------------------------------------------------------------------------
# Render with mixer snapshot integration (full rendering)
# ---------------------------------------------------------------------------


class TestFullMixerRender:
    """Full integration: render output with a realistic mixer snapshot."""

    def test_full_combat_snapshot_render(self):
        """A combat snapshot should render mood, track, and volume."""
        from sidequest.audio.models import MoodCategory
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.7, "sfx": 1.0, "ambience": 0.4},
                channel_tracks={
                    "music": Path("/audio/battle_hymn.ogg"),
                    "sfx": Path("/audio/sword_clash.ogg"),
                    "ambience": None,
                },
                channel_playing={"music": True, "sfx": True, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=0.9,
                ducked=True,
                mood=MoodCategory.COMBAT,
            )
        )
        rendered = str(widget.render())
        # Should contain mood
        assert "combat" in rendered.lower()
        # Should contain track name
        assert "battle_hymn" in rendered.lower()

    def test_snapshot_replaces_previous_state(self):
        """A new snapshot should fully replace the previous one."""
        from sidequest.audio.models import MoodCategory
        from sidequest.ui.audio_status import AudioStatus, MixerSnapshot

        widget = AudioStatus()

        # First snapshot: combat
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.8, "sfx": 1.0, "ambience": 0.5},
                channel_tracks={
                    "music": Path("/audio/combat.ogg"),
                    "sfx": None,
                    "ambience": None,
                },
                channel_playing={"music": True, "sfx": False, "ambience": False},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=MoodCategory.COMBAT,
            )
        )

        # Second snapshot: tavern
        widget.update_state(
            MixerSnapshot(
                channel_volumes={"music": 0.6, "sfx": 1.0, "ambience": 0.7},
                channel_tracks={
                    "music": Path("/audio/tavern_jig.ogg"),
                    "sfx": None,
                    "ambience": Path("/audio/crowd_murmur.ogg"),
                },
                channel_playing={"music": True, "sfx": False, "ambience": True},
                channel_muted={"music": False, "sfx": False, "ambience": False},
                master_volume=1.0,
                ducked=False,
                mood=MoodCategory.TAVERN,
            )
        )
        rendered = str(widget.render())
        assert "tavern" in rendered.lower(), "Should show new mood"
        assert "combat" not in rendered.lower(), "Old mood should be gone"
        assert "tavern_jig" in rendered.lower(), "Should show new track"
