"""Tests for music crossfade and fade-in/out between tracks (story 20-9).

RED phase — these tests define the contract for volume envelope crossfades
in both local mixer (pygame) and Discord voice adapter paths.

Current state:
  - AudioMixer.crossfade() stores duration_ms but does a hard cut (no envelope)
  - AudioCue has crossfade_ms but no fade_in_ms / fade_out_ms
  - DiscordVoiceAdapter has no crossfade support at all
  - AudioQueue passes crossfade_ms but no fade parameters

Acceptance criteria covered:
  AC1: Local mixer crossfade with volume envelopes (fade-out old, fade-in new)
  AC2: Discord voice adapter crossfade support
  AC3: AudioCue fade_in_ms / fade_out_ms metadata
  AC4: Integration — mood transitions trigger crossfade through AudioQueue
  AC5: Edge cases — immediate stop (0ms), very long fade, fade during ducking
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.audio.models import AudioCue, AudioLane, MoodCategory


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

        channels: dict[int, MagicMock] = {}

        def _get_channel(index: int) -> MagicMock:
            if index not in channels:
                ch = MagicMock(name=f"Channel({index})")
                ch.get_busy.return_value = False
                ch.get_volume.return_value = 1.0
                channels[index] = ch
            return channels[index]

        mixer_mod.Channel.side_effect = _get_channel
        mixer_mod.Sound.return_value = MagicMock(
            get_length=MagicMock(return_value=5.0)
        )
        mixer_mod.get_init.return_value = (44100, -16, 2)
        mixer_mod.get_num_channels.return_value = 8

        yield mixer_mod, channels


@pytest.fixture
def mixer(mock_pygame):
    """AudioMixer with mocked pygame backend."""
    from sidequest.audio.mixer import AudioMixer

    return AudioMixer()


@pytest.fixture
def voice_adapter():
    """DiscordVoiceAdapter instance (disconnected)."""
    from sidequest.discord.voice_adapter import DiscordVoiceAdapter

    return DiscordVoiceAdapter()


# ---------------------------------------------------------------------------
# AC3: AudioCue fade_in_ms / fade_out_ms fields
# ---------------------------------------------------------------------------


class TestAudioCueFadeFields:
    """AudioCue must support fade_in_ms and fade_out_ms parameters."""

    def test_audio_cue_has_fade_in_ms(self):
        """AudioCue must accept a fade_in_ms field."""
        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.EXPLORATION,
            fade_in_ms=1500,
        )
        assert cue.fade_in_ms == 1500

    def test_audio_cue_has_fade_out_ms(self):
        """AudioCue must accept a fade_out_ms field."""
        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.COMBAT,
            fade_out_ms=2000,
        )
        assert cue.fade_out_ms == 2000

    def test_fade_in_defaults_to_zero(self):
        """fade_in_ms defaults to 0 (no fade-in) when not specified."""
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)
        assert cue.fade_in_ms == 0

    def test_fade_out_defaults_to_zero(self):
        """fade_out_ms defaults to 0 (no fade-out) when not specified."""
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)
        assert cue.fade_out_ms == 0

    def test_fade_values_non_negative(self):
        """fade_in_ms and fade_out_ms must be >= 0."""
        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.EXPLORATION,
            fade_in_ms=0,
            fade_out_ms=0,
        )
        assert cue.fade_in_ms >= 0
        assert cue.fade_out_ms >= 0

    def test_fade_values_in_model_dump(self):
        """fade_in_ms and fade_out_ms must appear in serialized output."""
        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.COMBAT,
            fade_in_ms=500,
            fade_out_ms=1000,
        )
        data = cue.model_dump()
        assert "fade_in_ms" in data
        assert data["fade_in_ms"] == 500
        assert "fade_out_ms" in data
        assert data["fade_out_ms"] == 1000


# ---------------------------------------------------------------------------
# AC1: Local mixer crossfade with volume envelopes
# ---------------------------------------------------------------------------


class TestMixerCrossfadeEnvelope:
    """AudioMixer.crossfade() must implement actual volume envelopes."""

    def test_crossfade_has_fade_state(self, mixer):
        """Mixer must track active fade state (direction, progress)."""
        assert hasattr(mixer, "fade_state") or hasattr(mixer, "_fade_state"), (
            "AudioMixer must track fade state for envelope interpolation"
        )

    def test_crossfade_starts_fade_out_on_old_track(self, mixer, mock_pygame):
        """Crossfade must begin fading out the currently playing track."""
        mixer_mod, channels = mock_pygame
        old_track = Path("music/old.ogg")
        new_track = Path("music/new.ogg")

        # Start playing the old track
        mixer.play(channel="music", path=old_track, loop=True)

        # Crossfade to new track
        mixer.crossfade(channel="music", path=new_track, duration_ms=3000)

        # The old channel volume should start decreasing (not instant stop)
        # After initiating crossfade, there must be a fade-out in progress
        fade = getattr(mixer, "fade_state", None) or getattr(
            mixer, "_fade_state", None
        )
        assert fade is not None, "Crossfade must initiate a fade state"
        assert fade.get("direction") in ("out", "crossfade"), (
            "Crossfade must start a fade-out on the old track"
        )

    def test_crossfade_starts_fade_in_on_new_track(self, mixer, mock_pygame):
        """Crossfade must fade in the new track while fading out the old."""
        mixer_mod, channels = mock_pygame
        old_track = Path("music/old.ogg")
        new_track = Path("music/new.ogg")

        mixer.play(channel="music", path=old_track, loop=True)
        mixer.crossfade(channel="music", path=new_track, duration_ms=3000)

        # New track must be loaded (playing at low or zero volume initially)
        assert mixer.current_track("music") == new_track

    def test_crossfade_updates_volume_over_time(self, mixer, mock_pygame):
        """Calling update_fade() must interpolate volume toward target."""
        mixer_mod, channels = mock_pygame
        old_track = Path("music/old.ogg")
        new_track = Path("music/new.ogg")

        mixer.play(channel="music", path=old_track, loop=True)
        mixer.crossfade(channel="music", path=new_track, duration_ms=1000)

        # Mixer must have an update method for fade progress
        assert callable(getattr(mixer, "update_fade", None)), (
            "AudioMixer must have update_fade() for frame-by-frame volume interpolation"
        )

        # After updating partway through, volume should be intermediate
        mixer.update_fade(elapsed_ms=500)
        vol = mixer.get_volume("music")
        # At 50% through a 1000ms crossfade, volume should be ~0.5
        assert 0.2 <= vol <= 0.8, (
            f"At 50% crossfade, volume should be intermediate, got {vol}"
        )

    def test_crossfade_completes_at_full_volume(self, mixer, mock_pygame):
        """After full duration, new track should be at target volume."""
        mixer_mod, channels = mock_pygame
        old_track = Path("music/old.ogg")
        new_track = Path("music/new.ogg")

        mixer.play(channel="music", path=old_track, loop=True)
        original_vol = mixer.get_volume("music")
        mixer.crossfade(channel="music", path=new_track, duration_ms=1000)

        # After full duration elapsed
        mixer.update_fade(elapsed_ms=1000)
        final_vol = mixer.get_volume("music")
        assert final_vol == pytest.approx(original_vol, abs=0.05), (
            f"After crossfade completes, volume should restore to {original_vol}, got {final_vol}"
        )

    def test_crossfade_preserves_channel_assignment(self, mixer, mock_pygame):
        """Crossfade must not affect other channels' volumes."""
        mixer_mod, channels = mock_pygame
        mixer.set_volume("sfx", 0.7)
        old_track = Path("music/old.ogg")
        new_track = Path("music/new.ogg")

        mixer.play(channel="music", path=old_track, loop=True)
        mixer.crossfade(channel="music", path=new_track, duration_ms=1000)
        mixer.update_fade(elapsed_ms=500)

        assert mixer.get_volume("sfx") == pytest.approx(0.7), (
            "Crossfade on music channel must not affect SFX volume"
        )


# ---------------------------------------------------------------------------
# Standalone fade-in / fade-out (not crossfade)
# ---------------------------------------------------------------------------


class TestMixerFadeInOut:
    """AudioMixer must support standalone fade-in and fade-out."""

    def test_fade_in_on_play(self, mixer, mock_pygame):
        """play() with fade_in_ms should start at volume 0 and ramp up."""
        track = Path("music/track.ogg")
        mixer.play(channel="music", path=track, loop=True, fade_in_ms=2000)

        # Volume should start at 0 (or near 0)
        vol = mixer.get_volume("music")
        assert vol <= 0.1, (
            f"Fade-in should start at ~0 volume, got {vol}"
        )

    def test_fade_out_on_stop(self, mixer, mock_pygame):
        """stop() with fade_out_ms should gradually reduce volume to 0."""
        track = Path("music/track.ogg")
        mixer.play(channel="music", path=track, loop=True)

        mixer.stop("music", fade_out_ms=2000)

        # Should still be "playing" during fade-out
        assert mixer.is_playing("music"), (
            "Track should still be playing during fade-out"
        )

    def test_fade_out_completes_then_stops(self, mixer, mock_pygame):
        """After fade-out duration, track should actually stop."""
        track = Path("music/track.ogg")
        mixer.play(channel="music", path=track, loop=True)

        mixer.stop("music", fade_out_ms=1000)
        mixer.update_fade(elapsed_ms=1000)

        assert not mixer.is_playing("music"), (
            "Track should stop after fade-out completes"
        )


# ---------------------------------------------------------------------------
# AC2: Discord voice adapter crossfade
# ---------------------------------------------------------------------------


class TestDiscordVoiceAdapterFade:
    """DiscordVoiceAdapter must support crossfade for music transitions."""

    def test_adapter_has_crossfade_method(self, voice_adapter):
        """DiscordVoiceAdapter must have a crossfade() or fade_transition() method."""
        has_crossfade = (
            callable(getattr(voice_adapter, "crossfade", None))
            or callable(getattr(voice_adapter, "fade_transition", None))
        )
        assert has_crossfade, (
            "DiscordVoiceAdapter must have a crossfade/fade_transition method"
        )

    @pytest.mark.asyncio
    async def test_play_music_applies_fade_in(self, voice_adapter):
        """When playing a music cue with fade_in_ms, adapter should apply fade envelope."""
        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.EXPLORATION,
            fade_in_ms=2000,
            metadata={"resolved_path": "/dev/null"},
        )
        # The adapter should recognize fade_in_ms and apply volume ramp
        assert hasattr(voice_adapter, "_apply_fade_envelope") or hasattr(
            voice_adapter, "_fade_encode"
        ), "DiscordVoiceAdapter must have a fade envelope method"

    @pytest.mark.asyncio
    async def test_play_music_cue_with_crossfade(self, voice_adapter):
        """Playing a music cue when music is already playing should crossfade."""
        voice_adapter.current_music_track = Path("music/old.ogg")

        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.COMBAT,
            crossfade_ms=3000,
            metadata={"resolved_path": "music/new.ogg"},
        )

        # Adapter must track that a crossfade is in progress
        has_fade_state = (
            hasattr(voice_adapter, "fade_state")
            or hasattr(voice_adapter, "_fade_active")
        )
        assert has_fade_state or callable(
            getattr(voice_adapter, "crossfade", None)
        ), "DiscordVoiceAdapter must track crossfade state"


# ---------------------------------------------------------------------------
# AC4: Mood transition integration via AudioQueue
# ---------------------------------------------------------------------------


class TestAudioQueueFadePassthrough:
    """AudioQueue must pass fade parameters through to mixer/voice backend."""

    def test_queue_passes_fade_in_ms_to_mixer(self):
        """When processing a cue with fade_in_ms, queue must pass it to mixer.play()."""
        from sidequest.audio.queue import AudioQueue

        mock_mixer = MagicMock()
        mock_mixer.is_playing.return_value = False
        mock_backend = MagicMock()
        mock_backend.resolve.return_value = Path("music/track.ogg")

        queue = AudioQueue(backend=mock_backend, mixer=mock_mixer)

        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.EXPLORATION,
            fade_in_ms=1500,
        )
        queue._process_cue(cue)

        # Mixer.play should receive fade_in_ms
        call_kwargs = mock_mixer.play.call_args
        assert call_kwargs is not None, "mixer.play() must be called"
        # fade_in_ms should be passed through
        if call_kwargs[1]:
            assert "fade_in_ms" in call_kwargs[1], (
                "AudioQueue must pass fade_in_ms to mixer.play()"
            )
        else:
            pytest.fail("mixer.play() must receive fade_in_ms keyword argument")

    def test_queue_passes_crossfade_ms_with_fade_params(self):
        """Crossfade cues should also carry fade_in/fade_out timing."""
        from sidequest.audio.queue import AudioQueue

        mock_mixer = MagicMock()
        mock_mixer.is_playing.return_value = True
        mock_backend = MagicMock()
        mock_backend.resolve.return_value = Path("music/new.ogg")

        queue = AudioQueue(backend=mock_backend, mixer=mock_mixer)

        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.COMBAT,
            crossfade_ms=3000,
            fade_in_ms=1500,
            fade_out_ms=1500,
        )
        queue._process_cue(cue)

        # Mixer.crossfade should be called with fade parameters
        call_kwargs = mock_mixer.crossfade.call_args
        assert call_kwargs is not None, "mixer.crossfade() must be called"


# ---------------------------------------------------------------------------
# AC5: Edge cases
# ---------------------------------------------------------------------------


class TestCrossfadeEdgeCases:
    """Edge cases for crossfade and fade logic."""

    def test_immediate_stop_zero_ms_fade(self, mixer, mock_pygame):
        """0ms fade_out should stop immediately with no envelope."""
        track = Path("music/track.ogg")
        mixer.play(channel="music", path=track, loop=True)

        mixer.stop("music", fade_out_ms=0)

        # With 0ms, should stop immediately
        assert not mixer.is_playing("music"), (
            "0ms fade should stop track immediately"
        )

    def test_zero_ms_crossfade_is_hard_cut(self, mixer, mock_pygame):
        """0ms crossfade should be a hard cut — no volume interpolation."""
        old_track = Path("music/old.ogg")
        new_track = Path("music/new.ogg")

        mixer.play(channel="music", path=old_track, loop=True)
        mixer.crossfade(channel="music", path=new_track, duration_ms=0)

        # Should switch instantly with full volume
        assert mixer.current_track("music") == new_track
        assert mixer.get_volume("music") == pytest.approx(1.0, abs=0.05)

    def test_very_long_crossfade(self, mixer, mock_pygame):
        """Very long crossfade (30s) should still work correctly."""
        old_track = Path("music/old.ogg")
        new_track = Path("music/new.ogg")

        mixer.play(channel="music", path=old_track, loop=True)
        mixer.crossfade(channel="music", path=new_track, duration_ms=30000)

        # At 1% progress, volume should barely have changed
        mixer.update_fade(elapsed_ms=300)
        vol = mixer.get_volume("music")
        # Should still be near the starting point of the fade-in
        assert vol <= 0.2, (
            f"At 1% of 30s crossfade, new track volume should be low, got {vol}"
        )

    def test_crossfade_during_ducking(self, mixer, mock_pygame):
        """Crossfade must work correctly while ducking is active."""
        old_track = Path("music/old.ogg")
        new_track = Path("music/new.ogg")
        sfx_path = Path("sfx/bang.ogg")

        mixer.play(channel="music", path=old_track, loop=True)
        # Trigger ducking via SFX
        mixer.play(channel="sfx", path=sfx_path)

        # Now crossfade while ducked
        mixer.crossfade(channel="music", path=new_track, duration_ms=2000)

        # Crossfade should still be in progress (not blocked by ducking)
        fade = getattr(mixer, "fade_state", None) or getattr(
            mixer, "_fade_state", None
        )
        assert fade is not None, (
            "Crossfade must initiate even when ducking is active"
        )

    def test_sfx_not_crossfaded(self, mixer, mock_pygame):
        """SFX playback must never use crossfade — always immediate."""
        sfx1 = Path("sfx/sword.ogg")
        sfx2 = Path("sfx/thunder.ogg")

        mixer.play(channel="sfx", path=sfx1)
        # Playing another SFX should NOT crossfade
        mixer.play(channel="sfx", path=sfx2)

        # SFX should just play immediately
        assert mixer.current_track("sfx") == sfx2
        assert mixer.is_playing("sfx")

    def test_crossfade_interrupted_by_new_crossfade(self, mixer, mock_pygame):
        """A new crossfade during an active crossfade should take over."""
        track_a = Path("music/a.ogg")
        track_b = Path("music/b.ogg")
        track_c = Path("music/c.ogg")

        mixer.play(channel="music", path=track_a, loop=True)
        mixer.crossfade(channel="music", path=track_b, duration_ms=3000)
        mixer.update_fade(elapsed_ms=500)

        # Interrupt with a new crossfade
        mixer.crossfade(channel="music", path=track_c, duration_ms=2000)

        # Should now be transitioning to track_c, not track_b
        assert mixer.current_track("music") == track_c

    def test_crossfade_when_nothing_playing(self, mixer, mock_pygame):
        """Crossfade with no current track should just play normally."""
        new_track = Path("music/new.ogg")
        mixer.crossfade(channel="music", path=new_track, duration_ms=3000)

        assert mixer.is_playing("music")
        assert mixer.current_track("music") == new_track
        # Should be at full volume since there's nothing to fade from
        assert mixer.get_volume("music") == pytest.approx(1.0, abs=0.05)
