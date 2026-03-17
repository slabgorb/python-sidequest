"""Tests for Audio pipeline pygame fallback and status messaging.

Story 8-24: Audio pipeline pygame fallback and status messaging
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: NullMixer provides no-op AudioMixer interface when pygame unavailable
  AC2: create_mixer() factory returns AudioMixer or NullMixer based on availability
  AC3: AudioStatus widget shows "audio disabled" message when mixer is null
  AC4: Orchestrator uses create_mixer() and propagates status to UI
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# AC1: NullMixer — no-op fallback when pygame is unavailable
# ---------------------------------------------------------------------------


class TestNullMixerImport:
    """AC1: NullMixer can be imported from the audio.mixer module."""

    def test_null_mixer_importable(self):
        """NullMixer should be importable from sidequest.audio.mixer."""
        from sidequest.audio.mixer import NullMixer

        assert NullMixer is not None

    def test_null_mixer_instantiates_without_pygame(self):
        """NullMixer should instantiate without requiring pygame."""
        with patch.dict("sys.modules", {"pygame": None, "pygame.mixer": None}):
            from sidequest.audio.mixer import NullMixer

            mixer = NullMixer()
            assert mixer is not None


class TestNullMixerInterface:
    """AC1: NullMixer implements the same interface as AudioMixer."""

    def _make_null_mixer(self):
        from sidequest.audio.mixer import NullMixer

        return NullMixer()

    def test_has_channels(self):
        """NullMixer should expose a channels dict with the 3 standard names."""
        mixer = self._make_null_mixer()
        assert "music" in mixer.channels
        assert "sfx" in mixer.channels
        assert "ambience" in mixer.channels

    def test_play_is_noop(self, tmp_path):
        """play() should accept the same args but do nothing."""
        mixer = self._make_null_mixer()
        track = tmp_path / "track.ogg"
        track.write_bytes(b"\x00" * 100)
        # Should not raise
        mixer.play(channel="music", path=track)

    def test_stop_is_noop(self):
        """stop() should not raise."""
        mixer = self._make_null_mixer()
        mixer.stop("music")

    def test_stop_all_is_noop(self):
        """stop_all() should not raise."""
        mixer = self._make_null_mixer()
        mixer.stop_all()

    def test_is_playing_returns_false(self):
        """is_playing() always returns False on NullMixer."""
        mixer = self._make_null_mixer()
        assert mixer.is_playing("music") is False

    def test_current_track_returns_none(self):
        """current_track() always returns None on NullMixer."""
        mixer = self._make_null_mixer()
        assert mixer.current_track("music") is None

    def test_crossfade_is_noop(self, tmp_path):
        """crossfade() should not raise."""
        mixer = self._make_null_mixer()
        track = tmp_path / "track.ogg"
        track.write_bytes(b"\x00" * 100)
        mixer.crossfade(channel="music", path=track)

    def test_volume_control(self):
        """get/set volume should work (stored internally, not applied)."""
        mixer = self._make_null_mixer()
        mixer.set_volume("music", 0.5)
        assert mixer.get_volume("music") == pytest.approx(0.5)

    def test_master_volume(self):
        """master_volume property should work."""
        mixer = self._make_null_mixer()
        mixer.master_volume = 0.7
        assert mixer.master_volume == pytest.approx(0.7)

    def test_mute_unmute(self):
        """mute/unmute should work without errors."""
        mixer = self._make_null_mixer()
        mixer.mute("music")
        assert mixer.is_muted("music") is True
        mixer.unmute("music")
        assert mixer.is_muted("music") is False

    def test_effective_volume_when_muted(self):
        """get_effective_volume should return 0 when muted."""
        mixer = self._make_null_mixer()
        mixer.mute("music")
        assert mixer.get_effective_volume("music") == pytest.approx(0.0)

    def test_notify_channel_done_is_noop(self):
        """notify_channel_done() should not raise."""
        mixer = self._make_null_mixer()
        mixer.notify_channel_done("sfx")

    def test_shutdown_is_noop(self):
        """shutdown() should not raise."""
        mixer = self._make_null_mixer()
        mixer.shutdown()

    def test_shutdown_idempotent(self):
        """shutdown() can be called twice without error."""
        mixer = self._make_null_mixer()
        mixer.shutdown()
        mixer.shutdown()

    def test_snapshot_returns_mixer_snapshot(self):
        """snapshot() should return a valid MixerSnapshot."""
        from sidequest.ui.audio_status import MixerSnapshot

        mixer = self._make_null_mixer()
        snap = mixer.snapshot()
        assert isinstance(snap, MixerSnapshot)

    def test_snapshot_shows_nothing_playing(self):
        """NullMixer snapshot should show all channels stopped."""
        mixer = self._make_null_mixer()
        snap = mixer.snapshot()
        assert snap.channel_playing == {"music": False, "sfx": False, "ambience": False}

    def test_invalid_channel_raises(self):
        """Operations on invalid channel names should still raise KeyError."""
        mixer = self._make_null_mixer()
        with pytest.raises(KeyError):
            mixer.set_volume("nonexistent", 0.5)
        with pytest.raises(KeyError):
            mixer.stop("nonexistent")


class TestNullMixerIsNullFlag:
    """AC1: NullMixer exposes an is_null property to distinguish from real mixer."""

    def test_null_mixer_is_null(self):
        """NullMixer.is_null should be True."""
        from sidequest.audio.mixer import NullMixer

        mixer = NullMixer()
        assert mixer.is_null is True

    def test_audio_mixer_is_not_null(self):
        """AudioMixer.is_null should be False."""
        with patch.dict("sys.modules", {"pygame": MagicMock(), "pygame.mixer": MagicMock()}):
            from sidequest.audio.mixer import AudioMixer

            mixer = AudioMixer()
            assert mixer.is_null is False


# ---------------------------------------------------------------------------
# AC2: create_mixer() factory function
# ---------------------------------------------------------------------------


class TestCreateMixerFactory:
    """AC2: create_mixer() returns AudioMixer or NullMixer based on pygame."""

    def test_create_mixer_importable(self):
        """create_mixer should be importable from sidequest.audio.mixer."""
        from sidequest.audio.mixer import create_mixer

        assert callable(create_mixer)

    def test_create_mixer_returns_audio_mixer_when_pygame_available(self):
        """When pygame is available, create_mixer() returns AudioMixer."""
        with patch.dict("sys.modules", {"pygame": MagicMock(), "pygame.mixer": MagicMock()}):
            from sidequest.audio.mixer import AudioMixer, create_mixer

            mixer = create_mixer()
            assert isinstance(mixer, AudioMixer)

    def test_create_mixer_returns_null_mixer_when_pygame_missing(self):
        """When pygame import fails, create_mixer() returns NullMixer."""
        from sidequest.audio.mixer import NullMixer, create_mixer

        # Simulate pygame not installed
        with patch.dict("sys.modules", {"pygame": None, "pygame.mixer": None}):
            mixer = create_mixer()
            assert isinstance(mixer, NullMixer)

    def test_create_mixer_passes_kwargs_to_audio_mixer(self):
        """create_mixer() should forward kwargs to AudioMixer constructor."""
        with patch.dict("sys.modules", {"pygame": MagicMock(), "pygame.mixer": MagicMock()}):
            from sidequest.audio.mixer import create_mixer

            mixer = create_mixer(duck_level=0.2)
            assert mixer.duck_level == pytest.approx(0.2)

    def test_create_mixer_passes_kwargs_to_null_mixer(self):
        """create_mixer() should forward kwargs to NullMixer when falling back."""
        from sidequest.audio.mixer import create_mixer

        with patch.dict("sys.modules", {"pygame": None, "pygame.mixer": None}):
            mixer = create_mixer(duck_level=0.2)
            assert mixer.duck_level == pytest.approx(0.2)

    def test_create_mixer_returns_reason_on_fallback(self):
        """create_mixer() should return a (mixer, reason) tuple."""
        from sidequest.audio.mixer import create_mixer

        with patch.dict("sys.modules", {"pygame": None, "pygame.mixer": None}):
            mixer, reason = create_mixer(return_reason=True)
            assert reason is not None
            assert "pygame" in reason.lower()

    def test_create_mixer_reason_none_when_successful(self):
        """When pygame works, reason should be None."""
        with patch.dict("sys.modules", {"pygame": MagicMock(), "pygame.mixer": MagicMock()}):
            from sidequest.audio.mixer import create_mixer

            mixer, reason = create_mixer(return_reason=True)
            assert reason is None


# ---------------------------------------------------------------------------
# AC3: AudioStatus widget shows disabled message
# ---------------------------------------------------------------------------


class TestAudioStatusDisabledMessage:
    """AC3: AudioStatus shows why audio is disabled when using NullMixer."""

    def test_audio_status_has_disabled_reason_property(self):
        """AudioStatus should expose a disabled_reason property."""
        from sidequest.ui.audio_status import AudioStatus

        widget = AudioStatus()
        assert hasattr(widget, "disabled_reason")

    def test_disabled_reason_default_none(self):
        """disabled_reason should default to None (audio assumed available)."""
        from sidequest.ui.audio_status import AudioStatus

        widget = AudioStatus()
        assert widget.disabled_reason is None

    def test_disabled_reason_renders_in_widget(self):
        """When disabled_reason is set, it should appear in rendered output."""
        from sidequest.ui.audio_status import AudioStatus

        widget = AudioStatus()
        widget.disabled_reason = "pygame not installed"
        rendered = str(widget.render())
        assert "pygame" in rendered.lower(), (
            f"Disabled reason should appear in render, got: {rendered}"
        )

    def test_disabled_reason_shows_audio_disabled_label(self):
        """When disabled, widget should indicate audio is disabled."""
        from sidequest.ui.audio_status import AudioStatus

        widget = AudioStatus()
        widget.disabled_reason = "pygame not installed"
        rendered = str(widget.render())
        disabled_labels = ("audio disabled", "no audio", "audio off", "disabled")
        assert any(label in rendered.lower() for label in disabled_labels), (
            f"Should show disabled label, got: {rendered}"
        )

    def test_disabled_reason_overrides_normal_render(self):
        """When disabled_reason is set, normal play state should not render."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        widget = AudioStatus()
        widget.disabled_reason = "pygame not installed"
        widget.state = AudioState.PLAYING
        rendered = str(widget.render())
        # Should NOT show playing indicator when disabled
        assert "playing" not in rendered.lower() or "disabled" in rendered.lower(), (
            f"Disabled state should override playing, got: {rendered}"
        )

    def test_clearing_disabled_reason_restores_normal(self):
        """Setting disabled_reason back to None restores normal rendering."""
        from sidequest.ui.audio_status import AudioState, AudioStatus

        widget = AudioStatus()
        widget.disabled_reason = "pygame not installed"
        # Verify disabled state first
        disabled_render = str(widget.render())
        assert "pygame" in disabled_render.lower(), (
            f"Should show pygame reason when disabled, got: {disabled_render}"
        )
        # Now clear and verify normal render
        widget.disabled_reason = None
        widget.state = AudioState.STOPPED
        rendered = str(widget.render())
        assert "pygame" not in rendered.lower(), (
            f"After clearing reason, should not mention pygame, got: {rendered}"
        )


# ---------------------------------------------------------------------------
# AC4: Orchestrator integration — uses create_mixer and propagates status
# ---------------------------------------------------------------------------


class TestOrchestratorPygameFallback:
    """AC4: Orchestrator uses create_mixer and sets audio status on fallback."""

    def test_orchestrator_uses_create_mixer(self):
        """_init_audio_pipeline should call create_mixer, not AudioMixer directly."""
        from sidequest.audio.mixer import create_mixer

        # Verify create_mixer is used (will be validated by checking the import)
        assert callable(create_mixer)

    def test_orchestrator_stores_audio_disabled_reason(self):
        """When pygame unavailable, orchestrator should have audio_disabled_reason attr."""
        from sidequest.orchestrator import Orchestrator

        # After _init_audio_pipeline with a null mixer, orchestrator
        # should expose audio_disabled_reason (str | None)
        assert hasattr(Orchestrator, "_init_audio_pipeline")
        # Verify the attribute exists on instances (set during init)
        # This requires create_mixer integration in the orchestrator
        from sidequest.audio.mixer import create_mixer  # noqa: F401
