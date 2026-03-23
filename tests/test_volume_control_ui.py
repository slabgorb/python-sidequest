"""Tests for story 45-4: Volume control UI (music, SFX, TTS sliders).

AudioStatusBar widget with three sliders wired to AudioMixer and LocalAudioClient.
"""

import json
import sys
import uuid
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from PySide6.QtWidgets import QApplication

# Ensure a QApplication exists for widget tests
_app = QApplication.instance() or QApplication(sys.argv)


def _fresh_prefs_path() -> Path:
    """Return a unique non-existent prefs path so tests don't bleed."""
    return Path(f"/tmp/sq-test-prefs-{uuid.uuid4().hex}.json")


# ---------------------------------------------------------------------------
# AC-1: Three sliders render with defaults
# ---------------------------------------------------------------------------

class TestSliderRendering:
    """AudioStatusBar has three labeled sliders at default values."""

    def test_audio_status_bar_importable(self):
        """AudioStatusBar is importable from client module."""
        from sidequest.client.audio_status import AudioStatusBar
        assert AudioStatusBar is not None

    def test_has_three_sliders(self):
        """AudioStatusBar creates music, sfx, and narrator sliders."""
        from sidequest.client.audio_status import AudioStatusBar

        bar = AudioStatusBar(prefs_path=_fresh_prefs_path())
        assert hasattr(bar, "_music_slider")
        assert hasattr(bar, "_sfx_slider")
        assert hasattr(bar, "_narrator_slider")

    def test_default_values(self):
        """Sliders default to 80, 80, 100."""
        from sidequest.client.audio_status import AudioStatusBar

        bar = AudioStatusBar(prefs_path=_fresh_prefs_path())
        assert bar._music_slider.value() == 80
        assert bar._sfx_slider.value() == 80
        assert bar._narrator_slider.value() == 100

    def test_slider_range(self):
        """Sliders have range 0-100."""
        from sidequest.client.audio_status import AudioStatusBar

        bar = AudioStatusBar(prefs_path=_fresh_prefs_path())
        assert bar._music_slider.minimum() == 0
        assert bar._music_slider.maximum() == 100


# ---------------------------------------------------------------------------
# AC-2: Music slider adjusts AudioMixer
# ---------------------------------------------------------------------------

class TestMusicSlider:
    """Music slider calls AudioMixer.set_volume('music', ...)."""

    def test_music_slider_calls_set_volume(self):
        """Setting music slider to 40 calls mixer.set_volume('music', 0.4)."""
        from sidequest.client.audio_status import AudioStatusBar

        mixer = MagicMock()
        bar = AudioStatusBar(prefs_path=_fresh_prefs_path())
        bar.connect_audio(mixer=mixer)

        bar._music_slider.setValue(40)
        # Trigger the debounced handler immediately
        bar._apply_music_volume()

        mixer.set_volume.assert_called_with("music", pytest.approx(0.4))


# ---------------------------------------------------------------------------
# AC-3: SFX slider adjusts AudioMixer
# ---------------------------------------------------------------------------

class TestSfxSlider:
    """SFX slider calls AudioMixer.set_volume('sfx', ...)."""

    def test_sfx_slider_zero_silences(self):
        """Setting SFX slider to 0 calls mixer.set_volume('sfx', 0.0)."""
        from sidequest.client.audio_status import AudioStatusBar

        mixer = MagicMock()
        bar = AudioStatusBar(prefs_path=_fresh_prefs_path())
        bar.connect_audio(mixer=mixer)

        bar._sfx_slider.setValue(0)
        bar._apply_sfx_volume()

        mixer.set_volume.assert_called_with("sfx", 0.0)


# ---------------------------------------------------------------------------
# AC-4: Narrator slider adjusts TTS volume
# ---------------------------------------------------------------------------

class TestNarratorSlider:
    """Narrator slider calls LocalAudioClient.set_tts_volume."""

    def test_narrator_slider_calls_set_tts_volume(self):
        """Setting narrator slider to 60 calls set_tts_volume(0.6)."""
        from sidequest.client.audio_status import AudioStatusBar

        audio_client = MagicMock()
        bar = AudioStatusBar(prefs_path=_fresh_prefs_path())
        bar.connect_audio(audio_client=audio_client)

        bar._narrator_slider.setValue(60)
        bar._apply_narrator_volume()

        audio_client.set_tts_volume.assert_called_with(pytest.approx(0.6))


# ---------------------------------------------------------------------------
# AC-5: Values persist between sessions
# ---------------------------------------------------------------------------

class TestPersistence:
    """Slider values save to and load from client_prefs.json."""

    def test_save_prefs(self, tmp_path):
        """Slider values are saved to prefs file."""
        from sidequest.client.audio_status import AudioStatusBar

        prefs_path = tmp_path / "client_prefs.json"
        bar = AudioStatusBar(prefs_path=prefs_path)
        bar._music_slider.setValue(50)
        bar._save_prefs()

        data = json.loads(prefs_path.read_text())
        assert data["music_volume"] == 50

    def test_restore_prefs(self, tmp_path):
        """Slider values are restored from prefs file on init."""
        from sidequest.client.audio_status import AudioStatusBar

        prefs_path = tmp_path / "client_prefs.json"
        prefs_path.write_text(json.dumps({
            "music_volume": 50,
            "sfx_volume": 30,
            "narrator_volume": 90,
        }))

        bar = AudioStatusBar(prefs_path=prefs_path)
        assert bar._music_slider.value() == 50
        assert bar._sfx_slider.value() == 30
        assert bar._narrator_slider.value() == 90

    def test_missing_prefs_uses_defaults(self, tmp_path):
        """Missing prefs file uses default values."""
        from sidequest.client.audio_status import AudioStatusBar

        prefs_path = tmp_path / "nonexistent.json"
        bar = AudioStatusBar(prefs_path=prefs_path)

        assert bar._music_slider.value() == 80
        assert bar._sfx_slider.value() == 80
        assert bar._narrator_slider.value() == 100


# ---------------------------------------------------------------------------
# AC-6: Debounce prevents excessive calls
# ---------------------------------------------------------------------------

class TestDebounce:
    """Slider changes are debounced at 50ms."""

    def test_debounce_timer_exists(self):
        """AudioStatusBar has debounce timers for each slider."""
        from sidequest.client.audio_status import AudioStatusBar

        bar = AudioStatusBar(prefs_path=_fresh_prefs_path())
        assert hasattr(bar, "_music_debounce") or hasattr(bar, "_debounce_ms")


# ---------------------------------------------------------------------------
# Integration: set_tts_volume on LocalAudioClient
# ---------------------------------------------------------------------------

class TestSetTtsVolume:
    """LocalAudioClient has set_tts_volume method."""

    def test_local_audio_client_has_set_tts_volume(self):
        """LocalAudioClient exposes set_tts_volume(float)."""
        from sidequest.client.local_audio import LocalAudioClient

        assert hasattr(LocalAudioClient, "set_tts_volume")
