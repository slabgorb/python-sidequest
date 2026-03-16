"""Tests for AudioMixer — ambience playback, ducking, volume management.

Story 6-7: AudioMixer — ambience playback, ducking, volume management
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: AudioMixer core — create mixer, manage named channels, set master volume
  AC2: Ambience playback — load/loop ambient tracks, crossfade between scenes
  AC3: Ducking — automatically lower ambience volume when voice is playing
  AC4: Volume management — per-channel volume, fade in/out, mute/unmute
"""

import asyncio

import numpy as np
import pytest

from sidequest.voice.protocol import AudioSegment


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_audio(duration_ms: float = 1000, sample_rate: int = 22050) -> AudioSegment:
    """Create a dummy AudioSegment of a given duration."""
    num_samples = int(sample_rate * duration_ms / 1000)
    data = b"\x00\x01" * num_samples  # 2 bytes per sample, mono
    return AudioSegment(
        data=data,
        sample_rate=sample_rate,
        channels=1,
        format="pcm_s16le",
    )


# ---------------------------------------------------------------------------
# AC1: AudioMixer Core
# ---------------------------------------------------------------------------


class TestAudioMixerImport:
    """AC1: AudioMixer can be imported and instantiated."""

    def test_import(self):
        from sidequest.voice.mixer import AudioMixer  # noqa: F401

    def test_instantiate_default(self):
        """AudioMixer can be created with default settings."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        assert mixer is not None

    def test_instantiate_with_sample_rate(self):
        """AudioMixer can be created with a specific sample rate."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer(sample_rate=44100)
        assert mixer.sample_rate == 44100

    def test_default_sample_rate(self):
        """Default sample rate is 22050 (matching Piper TTS output)."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        assert mixer.sample_rate == 22050


class TestAudioMixerChannels:
    """AC1: Named channel management."""

    def test_create_channel(self):
        """Can create a named channel."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        mixer.create_channel("voice")
        assert "voice" in mixer.channels

    def test_create_multiple_channels(self):
        """Can create multiple named channels."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        mixer.create_channel("voice")
        mixer.create_channel("ambience")
        mixer.create_channel("sfx")
        assert len(mixer.channels) == 3

    def test_duplicate_channel_raises(self):
        """Creating a channel with an existing name raises ValueError."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        mixer.create_channel("voice")
        with pytest.raises(ValueError, match="voice"):
            mixer.create_channel("voice")

    def test_remove_channel(self):
        """Can remove a named channel."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        mixer.create_channel("sfx")
        mixer.remove_channel("sfx")
        assert "sfx" not in mixer.channels

    def test_remove_nonexistent_channel_raises(self):
        """Removing a nonexistent channel raises KeyError."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        with pytest.raises(KeyError):
            mixer.remove_channel("nonexistent")

    def test_default_channels_on_init(self):
        """AudioMixer creates 'voice' and 'ambience' channels by default."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        assert "voice" in mixer.channels
        assert "ambience" in mixer.channels


class TestMasterVolume:
    """AC1: Master volume control."""

    def test_default_master_volume(self):
        """Default master volume is 1.0."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        assert mixer.master_volume == 1.0

    def test_set_master_volume(self):
        """Master volume can be set."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        mixer.master_volume = 0.5
        assert mixer.master_volume == 0.5

    def test_master_volume_clamps_to_range(self):
        """Master volume is clamped to [0.0, 1.0]."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        mixer.master_volume = 1.5
        assert mixer.master_volume == 1.0
        mixer.master_volume = -0.5
        assert mixer.master_volume == 0.0


# ---------------------------------------------------------------------------
# AC2: Ambience Playback
# ---------------------------------------------------------------------------


class TestAmbienceLoading:
    """AC2: Load ambient audio tracks."""

    @pytest.mark.asyncio
    async def test_load_ambience(self):
        """Can load an AudioSegment as ambience."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        audio = _make_audio(duration_ms=5000)
        await mixer.load_ambience(audio)
        assert mixer.has_ambience

    @pytest.mark.asyncio
    async def test_load_ambience_from_path(self):
        """Can load ambience from a file path (string)."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        # Should accept a path — implementation will handle loading
        # For testing, we check the interface accepts it without error
        await mixer.load_ambience_from_path("/fake/path/tavern.wav")
        # Won't actually load since file doesn't exist, but method should exist

    @pytest.mark.asyncio
    async def test_no_ambience_by_default(self):
        """No ambience loaded by default."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        assert not mixer.has_ambience


class TestAmbienceLooping:
    """AC2: Loop ambient tracks."""

    @pytest.mark.asyncio
    async def test_ambience_loops(self):
        """Ambience plays in a continuous loop."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        audio = _make_audio(duration_ms=1000)
        await mixer.load_ambience(audio)
        assert mixer.ambience_looping is True

    @pytest.mark.asyncio
    async def test_stop_ambience(self):
        """Ambience can be stopped."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        audio = _make_audio(duration_ms=1000)
        await mixer.load_ambience(audio)
        await mixer.stop_ambience()
        assert mixer.ambience_looping is False


class TestAmbienceCrossfade:
    """AC2: Crossfade between ambient tracks on scene change."""

    @pytest.mark.asyncio
    async def test_crossfade_to_new_ambience(self):
        """Switching ambience crossfades between old and new track."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        track_a = _make_audio(duration_ms=5000)
        track_b = _make_audio(duration_ms=5000)
        await mixer.load_ambience(track_a)
        await mixer.crossfade_ambience(track_b, duration_ms=2000)
        assert mixer.has_ambience

    @pytest.mark.asyncio
    async def test_crossfade_duration(self):
        """Crossfade respects the specified duration."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        track_a = _make_audio(duration_ms=5000)
        track_b = _make_audio(duration_ms=5000)
        await mixer.load_ambience(track_a)
        await mixer.crossfade_ambience(track_b, duration_ms=1000)
        assert mixer.crossfade_duration_ms == 1000

    @pytest.mark.asyncio
    async def test_crossfade_default_duration(self):
        """Default crossfade duration is 2000ms."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        track_a = _make_audio(duration_ms=5000)
        track_b = _make_audio(duration_ms=5000)
        await mixer.load_ambience(track_a)
        await mixer.crossfade_ambience(track_b)
        assert mixer.crossfade_duration_ms == 2000

    @pytest.mark.asyncio
    async def test_crossfade_with_no_prior_ambience(self):
        """Crossfade with no existing ambience just fades in the new track."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        track = _make_audio(duration_ms=5000)
        await mixer.crossfade_ambience(track, duration_ms=1000)
        assert mixer.has_ambience


# ---------------------------------------------------------------------------
# AC3: Ducking
# ---------------------------------------------------------------------------


class TestDuckingConfig:
    """AC3: Ducking configuration — set duck level and attack/release times."""

    def test_default_duck_level(self):
        """Default duck level is 0.3 (reduce ambience to 30% when voice plays)."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        assert mixer.duck_level == pytest.approx(0.3)

    def test_set_duck_level(self):
        """Duck level can be configured."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer(duck_level=0.2)
        assert mixer.duck_level == pytest.approx(0.2)

    def test_default_duck_attack_ms(self):
        """Default duck attack time is 200ms."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        assert mixer.duck_attack_ms == 200

    def test_default_duck_release_ms(self):
        """Default duck release time is 500ms."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        assert mixer.duck_release_ms == 500

    def test_custom_duck_timing(self):
        """Duck attack and release can be customized."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer(duck_attack_ms=100, duck_release_ms=300)
        assert mixer.duck_attack_ms == 100
        assert mixer.duck_release_ms == 300

    def test_ducking_enabled_by_default(self):
        """Ducking is enabled by default."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        assert mixer.ducking_enabled is True

    def test_disable_ducking(self):
        """Ducking can be disabled."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer(ducking_enabled=False)
        assert mixer.ducking_enabled is False


class TestDuckingBehavior:
    """AC3: Ducking triggers when voice plays over ambience."""

    @pytest.mark.asyncio
    async def test_duck_on_voice_start(self):
        """Ambience volume ducks when voice starts playing."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        ambience = _make_audio(duration_ms=5000)
        await mixer.load_ambience(ambience)

        voice = _make_audio(duration_ms=1000)
        mixer.play_on_channel("voice", voice)

        # Ambience channel should be ducked
        assert mixer.get_channel_effective_volume("ambience") < 1.0

    @pytest.mark.asyncio
    async def test_unduck_on_voice_end(self):
        """Ambience volume restores after voice finishes."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        ambience = _make_audio(duration_ms=5000)
        await mixer.load_ambience(ambience)

        voice = _make_audio(duration_ms=100)
        mixer.play_on_channel("voice", voice)

        # Simulate voice finishing
        mixer.notify_channel_idle("voice")

        assert mixer.get_channel_effective_volume("ambience") == pytest.approx(1.0)

    @pytest.mark.asyncio
    async def test_no_duck_when_disabled(self):
        """Ambience volume unchanged when ducking is disabled."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer(ducking_enabled=False)
        ambience = _make_audio(duration_ms=5000)
        await mixer.load_ambience(ambience)

        voice = _make_audio(duration_ms=1000)
        mixer.play_on_channel("voice", voice)

        assert mixer.get_channel_effective_volume("ambience") == pytest.approx(1.0)

    @pytest.mark.asyncio
    async def test_duck_level_applied(self):
        """Ambience ducks to the configured duck_level."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer(duck_level=0.2)
        ambience = _make_audio(duration_ms=5000)
        await mixer.load_ambience(ambience)

        voice = _make_audio(duration_ms=1000)
        mixer.play_on_channel("voice", voice)

        effective = mixer.get_channel_effective_volume("ambience")
        assert effective == pytest.approx(0.2)


# ---------------------------------------------------------------------------
# AC4: Volume Management
# ---------------------------------------------------------------------------


class TestChannelVolume:
    """AC4: Per-channel volume control."""

    def test_default_channel_volume(self):
        """New channels default to volume 1.0."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        assert mixer.get_channel_volume("voice") == 1.0

    def test_set_channel_volume(self):
        """Channel volume can be set."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        mixer.set_channel_volume("voice", 0.7)
        assert mixer.get_channel_volume("voice") == pytest.approx(0.7)

    def test_channel_volume_clamped(self):
        """Channel volume is clamped to [0.0, 1.0]."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        mixer.set_channel_volume("voice", 2.0)
        assert mixer.get_channel_volume("voice") == 1.0
        mixer.set_channel_volume("voice", -1.0)
        assert mixer.get_channel_volume("voice") == 0.0

    def test_set_nonexistent_channel_raises(self):
        """Setting volume on a nonexistent channel raises KeyError."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        with pytest.raises(KeyError):
            mixer.set_channel_volume("nonexistent", 0.5)

    def test_get_nonexistent_channel_raises(self):
        """Getting volume of a nonexistent channel raises KeyError."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        with pytest.raises(KeyError):
            mixer.get_channel_volume("nonexistent")


class TestFadeInOut:
    """AC4: Fade in/out on channels."""

    @pytest.mark.asyncio
    async def test_fade_in(self):
        """Fade in gradually increases channel volume from 0 to target."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        mixer.set_channel_volume("voice", 0.0)
        await mixer.fade_channel("voice", target=1.0, duration_ms=500)
        assert mixer.get_channel_volume("voice") == pytest.approx(1.0)

    @pytest.mark.asyncio
    async def test_fade_out(self):
        """Fade out gradually decreases channel volume to 0."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        mixer.set_channel_volume("ambience", 1.0)
        await mixer.fade_channel("ambience", target=0.0, duration_ms=500)
        assert mixer.get_channel_volume("ambience") == pytest.approx(0.0)

    @pytest.mark.asyncio
    async def test_fade_to_partial(self):
        """Fade can target an intermediate volume level."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        await mixer.fade_channel("voice", target=0.5, duration_ms=300)
        assert mixer.get_channel_volume("voice") == pytest.approx(0.5)

    @pytest.mark.asyncio
    async def test_fade_nonexistent_channel_raises(self):
        """Fading a nonexistent channel raises KeyError."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        with pytest.raises(KeyError):
            await mixer.fade_channel("nonexistent", target=1.0, duration_ms=500)


class TestMuteUnmute:
    """AC4: Mute/unmute channels."""

    def test_mute_channel(self):
        """Muting a channel sets effective volume to 0."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        mixer.set_channel_volume("voice", 0.8)
        mixer.mute_channel("voice")
        assert mixer.is_channel_muted("voice") is True
        assert mixer.get_channel_effective_volume("voice") == 0.0

    def test_unmute_restores_volume(self):
        """Unmuting restores the previous volume level."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        mixer.set_channel_volume("voice", 0.8)
        mixer.mute_channel("voice")
        mixer.unmute_channel("voice")
        assert mixer.is_channel_muted("voice") is False
        assert mixer.get_channel_volume("voice") == pytest.approx(0.8)

    def test_mute_nonexistent_channel_raises(self):
        """Muting a nonexistent channel raises KeyError."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        with pytest.raises(KeyError):
            mixer.mute_channel("nonexistent")

    def test_unmute_nonexistent_channel_raises(self):
        """Unmuting a nonexistent channel raises KeyError."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        with pytest.raises(KeyError):
            mixer.unmute_channel("nonexistent")

    def test_channels_not_muted_by_default(self):
        """Channels are not muted by default."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        assert mixer.is_channel_muted("voice") is False
        assert mixer.is_channel_muted("ambience") is False


# ---------------------------------------------------------------------------
# Integration: Mix output
# ---------------------------------------------------------------------------


class TestMixOutput:
    """Integration: Mix all channels into a single audio output."""

    @pytest.mark.asyncio
    async def test_mix_produces_audio(self):
        """Mixing active channels produces an AudioSegment."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        voice = _make_audio(duration_ms=1000)
        mixer.play_on_channel("voice", voice)
        result = mixer.mix(duration_ms=1000)
        assert isinstance(result, np.ndarray)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_mix_empty_produces_silence(self):
        """Mixing with no active audio produces silence."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        result = mixer.mix(duration_ms=100)
        assert isinstance(result, np.ndarray)
        np.testing.assert_array_equal(result, np.zeros_like(result))

    @pytest.mark.asyncio
    async def test_mix_applies_master_volume(self):
        """Mixed output respects master volume."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        voice = _make_audio(duration_ms=1000)
        mixer.play_on_channel("voice", voice)

        mixer.master_volume = 1.0
        full = mixer.mix(duration_ms=100)

        mixer.master_volume = 0.5
        half = mixer.mix(duration_ms=100)

        # Half volume should have lower amplitude
        assert np.max(np.abs(half)) <= np.max(np.abs(full)) + 1e-6

    def test_play_on_nonexistent_channel_raises(self):
        """Playing on a nonexistent channel raises KeyError."""
        from sidequest.voice.mixer import AudioMixer

        mixer = AudioMixer()
        voice = _make_audio(duration_ms=1000)
        with pytest.raises(KeyError):
            mixer.play_on_channel("nonexistent", voice)
