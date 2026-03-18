"""Tests for AudioMixer — pygame.mixer, 3 channels, crossfade, ducking.

Story 5-3: AudioMixer — pygame.mixer, 3 channels, crossfade, ducking
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Three named channels — music, sfx, ambience via pygame.mixer
  AC2: Crossfade — smooth transition between tracks on a channel
  AC3: Ducking — lower music volume during sfx/narration, restore after
  AC4: Per-channel volume control
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_pygame():
    """Mock pygame.mixer so tests run without audio hardware."""
    with patch.dict(
        "sys.modules", {"pygame": MagicMock(), "pygame.mixer": MagicMock()}
    ):
        import pygame.mixer as mixer_mod

        # Make pygame.mixer.Channel return distinct mocks per index
        channels: dict[int, MagicMock] = {}

        def _get_channel(index: int) -> MagicMock:
            if index not in channels:
                ch = MagicMock(name=f"Channel({index})")
                ch.get_busy.return_value = False
                ch.get_volume.return_value = 1.0
                channels[index] = ch
            return channels[index]

        mixer_mod.Channel.side_effect = _get_channel
        mixer_mod.Sound.return_value = MagicMock(get_length=MagicMock(return_value=5.0))
        mixer_mod.get_init.return_value = (44100, -16, 2)
        mixer_mod.get_num_channels.return_value = 8

        yield mixer_mod, channels


@pytest.fixture
def mixer(mock_pygame):
    """Return an AudioMixer instance with mocked pygame."""
    from sidequest.audio.mixer import AudioMixer

    return AudioMixer()


# ---------------------------------------------------------------------------
# AC1: Three named channels — music, sfx, ambience
# ---------------------------------------------------------------------------


class TestAudioMixerImport:
    """AC1: AudioMixer can be imported from the audio package."""

    def test_import(self):
        from sidequest.audio.mixer import AudioMixer  # noqa: F401

    def test_instantiate(self, mock_pygame):
        from sidequest.audio.mixer import AudioMixer

        m = AudioMixer()
        assert m is not None


class TestChannelSetup:
    """AC1: Mixer initializes three named channels."""

    def test_has_music_channel(self, mixer):
        assert "music" in mixer.channels

    def test_has_sfx_channel(self, mixer):
        assert "sfx" in mixer.channels

    def test_has_ambience_channel(self, mixer):
        assert "ambience" in mixer.channels

    def test_exactly_three_channels(self, mixer):
        assert len(mixer.channels) == 3

    def test_channel_names(self, mixer):
        assert set(mixer.channels) == {"music", "sfx", "ambience"}


class TestPygameMixerInit:
    """AC1: AudioMixer initializes pygame.mixer on creation."""

    def test_mixer_init_called(self, mock_pygame):
        pygame_mixer, _ = mock_pygame
        from sidequest.audio.mixer import AudioMixer

        AudioMixer()
        pygame_mixer.init.assert_called_once()

    def test_mixer_sets_num_channels(self, mock_pygame):
        pygame_mixer, _ = mock_pygame
        from sidequest.audio.mixer import AudioMixer

        AudioMixer()
        pygame_mixer.set_num_channels.assert_called()
        # Should reserve at least 3 channels
        args = pygame_mixer.set_num_channels.call_args[0]
        assert args[0] >= 3


# ---------------------------------------------------------------------------
# AC2: Crossfade between tracks on a channel
# ---------------------------------------------------------------------------


class TestCrossfade:
    """AC2: Smooth crossfade transition between tracks on a channel."""

    def test_play_track_on_music_channel(self, mixer, tmp_path):
        """Can play an audio file on the music channel."""
        audio_file = tmp_path / "track.ogg"
        audio_file.write_bytes(b"\x00" * 100)
        mixer.play(channel="music", path=audio_file)
        assert mixer.is_playing("music")

    def test_crossfade_replaces_track(self, mixer, tmp_path):
        """Crossfading on a channel transitions to the new track."""
        track_a = tmp_path / "a.ogg"
        track_b = tmp_path / "b.ogg"
        track_a.write_bytes(b"\x00" * 100)
        track_b.write_bytes(b"\x00" * 100)

        mixer.play(channel="music", path=track_a)
        mixer.crossfade(channel="music", path=track_b, duration_ms=2000)

        # After crossfade, the new track should be the active one
        assert mixer.current_track("music") == track_b

    def test_crossfade_default_duration(self, mixer, tmp_path):
        """Default crossfade duration is 3000ms (matching AudioCue default)."""
        track_a = tmp_path / "a.ogg"
        track_b = tmp_path / "b.ogg"
        track_a.write_bytes(b"\x00" * 100)
        track_b.write_bytes(b"\x00" * 100)

        mixer.play(channel="music", path=track_a)
        mixer.crossfade(channel="music", path=track_b)

        assert mixer.crossfade_duration_ms == 3000

    def test_crossfade_custom_duration(self, mixer, tmp_path):
        """Crossfade respects custom duration."""
        track_a = tmp_path / "a.ogg"
        track_b = tmp_path / "b.ogg"
        track_a.write_bytes(b"\x00" * 100)
        track_b.write_bytes(b"\x00" * 100)

        mixer.play(channel="music", path=track_a)
        mixer.crossfade(channel="music", path=track_b, duration_ms=1500)

        assert mixer.crossfade_duration_ms == 1500

    def test_crossfade_on_empty_channel_just_plays(self, mixer, tmp_path):
        """Crossfade with no prior track just starts the new track."""
        track = tmp_path / "track.ogg"
        track.write_bytes(b"\x00" * 100)

        mixer.crossfade(channel="music", path=track, duration_ms=1000)
        assert mixer.is_playing("music")

    def test_crossfade_invalid_channel_raises(self, mixer, tmp_path):
        """Crossfade on a nonexistent channel raises KeyError."""
        track = tmp_path / "track.ogg"
        track.write_bytes(b"\x00" * 100)
        with pytest.raises(KeyError):
            mixer.crossfade(channel="nonexistent", path=track)

    def test_crossfade_ambience_channel(self, mixer, tmp_path):
        """Crossfade works on the ambience channel too."""
        forest = tmp_path / "forest.ogg"
        cave = tmp_path / "cave.ogg"
        forest.write_bytes(b"\x00" * 100)
        cave.write_bytes(b"\x00" * 100)

        mixer.play(channel="ambience", path=forest, loop=True)
        mixer.crossfade(channel="ambience", path=cave, duration_ms=2000)

        assert mixer.current_track("ambience") == cave


# ---------------------------------------------------------------------------
# AC3: Ducking — lower music when sfx/narration plays
# ---------------------------------------------------------------------------


class TestDuckingConfig:
    """AC3: Ducking configuration."""

    def test_ducking_enabled_by_default(self, mixer):
        assert mixer.ducking_enabled is True

    def test_ducking_can_be_disabled(self, mock_pygame):
        from sidequest.audio.mixer import AudioMixer

        m = AudioMixer(ducking_enabled=False)
        assert m.ducking_enabled is False

    def test_default_duck_level(self, mixer):
        """Music ducks to 30% by default."""
        assert mixer.duck_level == pytest.approx(0.3)

    def test_custom_duck_level(self, mock_pygame):
        from sidequest.audio.mixer import AudioMixer

        m = AudioMixer(duck_level=0.2)
        assert m.duck_level == pytest.approx(0.2)

    def test_default_duck_attack_ms(self, mixer):
        """Duck attack (ramp-down) defaults to 200ms."""
        assert mixer.duck_attack_ms == 200

    def test_default_duck_release_ms(self, mixer):
        """Duck release (ramp-up) defaults to 500ms."""
        assert mixer.duck_release_ms == 500

    def test_custom_duck_timing(self, mock_pygame):
        from sidequest.audio.mixer import AudioMixer

        m = AudioMixer(duck_attack_ms=100, duck_release_ms=300)
        assert m.duck_attack_ms == 100
        assert m.duck_release_ms == 300


class TestDuckingBehavior:
    """AC3: Ducking triggers when sfx plays over music."""

    def test_music_ducks_on_sfx_play(self, mixer, tmp_path):
        """Music volume lowers when an SFX starts."""
        music_file = tmp_path / "music.ogg"
        sfx_file = tmp_path / "sword.ogg"
        music_file.write_bytes(b"\x00" * 100)
        sfx_file.write_bytes(b"\x00" * 100)

        mixer.play(channel="music", path=music_file, loop=True)
        mixer.play(channel="sfx", path=sfx_file)

        assert mixer.get_effective_volume("music") < 1.0

    def test_music_ducks_to_configured_level(self, mock_pygame, tmp_path):
        """Music ducks to exactly the configured duck_level."""
        from sidequest.audio.mixer import AudioMixer

        m = AudioMixer(duck_level=0.25)
        music_file = tmp_path / "music.ogg"
        sfx_file = tmp_path / "hit.ogg"
        music_file.write_bytes(b"\x00" * 100)
        sfx_file.write_bytes(b"\x00" * 100)

        m.play(channel="music", path=music_file, loop=True)
        m.play(channel="sfx", path=sfx_file)

        assert m.get_effective_volume("music") == pytest.approx(0.25)

    def test_music_restores_after_sfx_ends(self, mixer, tmp_path):
        """Music volume restores after SFX finishes."""
        music_file = tmp_path / "music.ogg"
        sfx_file = tmp_path / "hit.ogg"
        music_file.write_bytes(b"\x00" * 100)
        sfx_file.write_bytes(b"\x00" * 100)

        mixer.play(channel="music", path=music_file, loop=True)
        mixer.play(channel="sfx", path=sfx_file)

        # Simulate sfx finishing
        mixer.notify_channel_done("sfx")

        assert mixer.get_effective_volume("music") == pytest.approx(1.0)

    def test_ambience_also_ducks(self, mixer, tmp_path):
        """Ambience channel also ducks when sfx plays."""
        ambience_file = tmp_path / "forest.ogg"
        sfx_file = tmp_path / "explosion.ogg"
        ambience_file.write_bytes(b"\x00" * 100)
        sfx_file.write_bytes(b"\x00" * 100)

        mixer.play(channel="ambience", path=ambience_file, loop=True)
        mixer.play(channel="sfx", path=sfx_file)

        assert mixer.get_effective_volume("ambience") < 1.0

    def test_no_duck_when_disabled(self, mock_pygame, tmp_path):
        """No ducking when ducking_enabled=False."""
        from sidequest.audio.mixer import AudioMixer

        m = AudioMixer(ducking_enabled=False)
        music_file = tmp_path / "music.ogg"
        sfx_file = tmp_path / "hit.ogg"
        music_file.write_bytes(b"\x00" * 100)
        sfx_file.write_bytes(b"\x00" * 100)

        m.play(channel="music", path=music_file, loop=True)
        m.play(channel="sfx", path=sfx_file)

        assert m.get_effective_volume("music") == pytest.approx(1.0)

    def test_sfx_does_not_duck_itself(self, mixer, tmp_path):
        """SFX channel is not affected by its own ducking trigger."""
        sfx_file = tmp_path / "hit.ogg"
        sfx_file.write_bytes(b"\x00" * 100)

        mixer.play(channel="sfx", path=sfx_file)

        assert mixer.get_effective_volume("sfx") == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# AC4: Per-channel volume control
# ---------------------------------------------------------------------------


class TestChannelVolume:
    """AC4: Per-channel volume control."""

    def test_default_volume_is_one(self, mixer):
        assert mixer.get_volume("music") == pytest.approx(1.0)
        assert mixer.get_volume("sfx") == pytest.approx(1.0)
        assert mixer.get_volume("ambience") == pytest.approx(1.0)

    def test_set_volume(self, mixer):
        mixer.set_volume("music", 0.7)
        assert mixer.get_volume("music") == pytest.approx(0.7)

    def test_volume_clamped_high(self, mixer):
        mixer.set_volume("music", 1.5)
        assert mixer.get_volume("music") == pytest.approx(1.0)

    def test_volume_clamped_low(self, mixer):
        mixer.set_volume("music", -0.5)
        assert mixer.get_volume("music") == pytest.approx(0.0)

    def test_set_volume_invalid_channel(self, mixer):
        with pytest.raises(KeyError):
            mixer.set_volume("nonexistent", 0.5)

    def test_get_volume_invalid_channel(self, mixer):
        with pytest.raises(KeyError):
            mixer.get_volume("nonexistent")

    def test_volume_applies_to_pygame_channel(self, mixer, mock_pygame):
        """Setting volume actually calls set_volume on the pygame channel."""
        mixer.set_volume("music", 0.6)
        # The underlying pygame channel should have had set_volume called
        _, channels = mock_pygame
        # At least one pygame channel should have set_volume called
        assert any(ch.set_volume.called for ch in channels.values())


class TestMasterVolume:
    """AC4: Master volume scales all channels."""

    def test_default_master_volume(self, mixer):
        assert mixer.master_volume == pytest.approx(1.0)

    def test_set_master_volume(self, mixer):
        mixer.master_volume = 0.5
        assert mixer.master_volume == pytest.approx(0.5)

    def test_master_volume_clamped(self, mixer):
        mixer.master_volume = 2.0
        assert mixer.master_volume == pytest.approx(1.0)
        mixer.master_volume = -1.0
        assert mixer.master_volume == pytest.approx(0.0)

    def test_master_affects_effective_volume(self, mixer):
        """Effective volume = channel_volume * master_volume."""
        mixer.set_volume("music", 0.8)
        mixer.master_volume = 0.5
        assert mixer.get_effective_volume("music") == pytest.approx(0.4)


class TestMuteUnmute:
    """AC4: Mute/unmute channels."""

    def test_not_muted_by_default(self, mixer):
        assert mixer.is_muted("music") is False

    def test_mute_channel(self, mixer):
        mixer.mute("music")
        assert mixer.is_muted("music") is True
        assert mixer.get_effective_volume("music") == pytest.approx(0.0)

    def test_unmute_restores_volume(self, mixer):
        mixer.set_volume("music", 0.8)
        mixer.mute("music")
        mixer.unmute("music")
        assert mixer.is_muted("music") is False
        assert mixer.get_volume("music") == pytest.approx(0.8)

    def test_mute_invalid_channel(self, mixer):
        with pytest.raises(KeyError):
            mixer.mute("nonexistent")

    def test_unmute_invalid_channel(self, mixer):
        with pytest.raises(KeyError):
            mixer.unmute("nonexistent")


# ---------------------------------------------------------------------------
# Playback control
# ---------------------------------------------------------------------------


class TestPlaybackControl:
    """Basic playback operations."""

    def test_play_on_channel(self, mixer, tmp_path):
        track = tmp_path / "track.ogg"
        track.write_bytes(b"\x00" * 100)
        mixer.play(channel="music", path=track)
        assert mixer.is_playing("music")

    def test_play_with_loop(self, mixer, tmp_path):
        """Can play a track in a loop (e.g., background music)."""
        track = tmp_path / "loop.ogg"
        track.write_bytes(b"\x00" * 100)
        mixer.play(channel="music", path=track, loop=True)
        assert mixer.is_playing("music")

    def test_stop_channel(self, mixer, tmp_path):
        track = tmp_path / "track.ogg"
        track.write_bytes(b"\x00" * 100)
        mixer.play(channel="music", path=track)
        mixer.stop("music")
        assert not mixer.is_playing("music")

    def test_stop_all(self, mixer, tmp_path):
        """stop_all halts all channels."""
        music = tmp_path / "music.ogg"
        sfx = tmp_path / "hit.ogg"
        music.write_bytes(b"\x00" * 100)
        sfx.write_bytes(b"\x00" * 100)

        mixer.play(channel="music", path=music, loop=True)
        mixer.play(channel="sfx", path=sfx)
        mixer.stop_all()

        assert not mixer.is_playing("music")
        assert not mixer.is_playing("sfx")

    def test_play_invalid_channel_raises(self, mixer, tmp_path):
        track = tmp_path / "track.ogg"
        track.write_bytes(b"\x00" * 100)
        with pytest.raises(KeyError):
            mixer.play(channel="nonexistent", path=track)

    def test_stop_invalid_channel_raises(self, mixer):
        with pytest.raises(KeyError):
            mixer.stop("nonexistent")


# ---------------------------------------------------------------------------
# Shutdown / cleanup
# ---------------------------------------------------------------------------


class TestShutdown:
    """Mixer cleanup."""

    def test_shutdown_stops_all(self, mixer, mock_pygame):
        """shutdown() stops all channels and quits pygame.mixer."""
        pygame_mixer, _ = mock_pygame
        mixer.shutdown()
        pygame_mixer.quit.assert_called_once()

    def test_shutdown_idempotent(self, mixer, mock_pygame):
        """Calling shutdown() twice doesn't raise."""
        mixer.shutdown()
        mixer.shutdown()  # Should not raise


# ---------------------------------------------------------------------------
# Story 8-16: snapshot() → MixerSnapshot
# ---------------------------------------------------------------------------


class TestSnapshot:
    """AudioMixer.snapshot() returns a MixerSnapshot with current state."""

    def test_snapshot_returns_mixer_snapshot(self, mixer):
        """snapshot() should return a MixerSnapshot dataclass instance."""
        from sidequest.ui.audio_status import MixerSnapshot

        snap = mixer.snapshot()
        assert isinstance(snap, MixerSnapshot)

    def test_snapshot_channel_volumes_default(self, mixer):
        """Default snapshot has all channel volumes at 1.0."""
        snap = mixer.snapshot()
        assert snap.channel_volumes == {"music": 1.0, "sfx": 1.0, "ambience": 1.0}

    def test_snapshot_channel_volumes_after_set(self, mixer):
        """snapshot reflects volume changes."""
        mixer.set_volume("music", 0.5)
        mixer.set_volume("sfx", 0.8)
        snap = mixer.snapshot()
        assert snap.channel_volumes["music"] == pytest.approx(0.5)
        assert snap.channel_volumes["sfx"] == pytest.approx(0.8)
        assert snap.channel_volumes["ambience"] == pytest.approx(1.0)

    def test_snapshot_channel_tracks_default(self, mixer):
        """Default snapshot has no tracks playing."""
        snap = mixer.snapshot()
        assert snap.channel_tracks == {"music": None, "sfx": None, "ambience": None}

    def test_snapshot_channel_tracks_after_play(self, mixer, tmp_path):
        """snapshot reflects currently playing tracks."""
        track = tmp_path / "battle.ogg"
        track.write_bytes(b"\x00" * 100)
        mixer.play(channel="music", path=track)
        snap = mixer.snapshot()
        assert snap.channel_tracks["music"] == track
        assert snap.channel_tracks["sfx"] is None

    def test_snapshot_channel_playing_default(self, mixer):
        """Default snapshot has no channels playing."""
        snap = mixer.snapshot()
        assert snap.channel_playing == {"music": False, "sfx": False, "ambience": False}

    def test_snapshot_channel_playing_after_play(self, mixer, tmp_path):
        """snapshot reflects playing state."""
        track = tmp_path / "track.ogg"
        track.write_bytes(b"\x00" * 100)
        mixer.play(channel="music", path=track)
        snap = mixer.snapshot()
        assert snap.channel_playing["music"] is True
        assert snap.channel_playing["sfx"] is False

    def test_snapshot_channel_muted_default(self, mixer):
        """Default snapshot has no channels muted."""
        snap = mixer.snapshot()
        assert snap.channel_muted == {"music": False, "sfx": False, "ambience": False}

    def test_snapshot_channel_muted_after_mute(self, mixer):
        """snapshot reflects mute state."""
        mixer.mute("ambience")
        snap = mixer.snapshot()
        assert snap.channel_muted["ambience"] is True
        assert snap.channel_muted["music"] is False

    def test_snapshot_master_volume_default(self, mixer):
        """Default master volume is 1.0."""
        snap = mixer.snapshot()
        assert snap.master_volume == pytest.approx(1.0)

    def test_snapshot_master_volume_after_set(self, mixer):
        """snapshot reflects master volume changes."""
        mixer.master_volume = 0.6
        snap = mixer.snapshot()
        assert snap.master_volume == pytest.approx(0.6)

    def test_snapshot_ducked_default(self, mixer):
        """Default ducked state is False."""
        snap = mixer.snapshot()
        assert snap.ducked is False

    def test_snapshot_ducked_after_sfx(self, mixer, tmp_path):
        """snapshot reflects ducked state after SFX plays."""
        sfx = tmp_path / "hit.ogg"
        sfx.write_bytes(b"\x00" * 100)
        mixer.play(channel="sfx", path=sfx)
        snap = mixer.snapshot()
        assert snap.ducked is True

    def test_snapshot_mood_default(self, mixer):
        """Default snapshot mood is None."""
        snap = mixer.snapshot()
        assert snap.mood is None

    def test_snapshot_mood_passthrough(self, mixer):
        """snapshot() accepts and passes through a mood parameter."""
        from sidequest.audio.models import MoodCategory

        snap = mixer.snapshot(mood=MoodCategory.COMBAT)
        assert snap.mood == MoodCategory.COMBAT

    def test_snapshot_is_frozen_copy(self, mixer, tmp_path):
        """Snapshot is a point-in-time copy, not a live reference."""
        snap_before = mixer.snapshot()
        track = tmp_path / "track.ogg"
        track.write_bytes(b"\x00" * 100)
        mixer.play(channel="music", path=track)
        # Original snapshot should still show no playing
        assert snap_before.channel_playing["music"] is False
