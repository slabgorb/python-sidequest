"""Audio status bar with volume sliders for music, SFX, and narrator TTS."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSlider, QWidget

log = logging.getLogger(__name__)

_DEFAULT_PREFS_PATH = Path.home() / ".sidequest" / "client_prefs.json"


class AudioStatusBar(QWidget):
    """Compact volume control bar with music, SFX, and narrator sliders."""

    def __init__(self, parent: QWidget | None = None, *, prefs_path: Path | None = None) -> None:
        super().__init__(parent)
        self._prefs_path = prefs_path or _DEFAULT_PREFS_PATH
        self._mixer: Any = None
        self._audio_client: Any = None
        self._debounce_ms = 50

        # Load saved prefs
        prefs = self._load_prefs()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)

        # Music slider
        layout.addWidget(QLabel("Music"))
        self._music_slider = QSlider(Qt.Orientation.Horizontal)
        self._music_slider.setRange(0, 100)
        self._music_slider.setValue(prefs.get("music_volume", 80))
        self._music_slider.setFixedWidth(120)
        layout.addWidget(self._music_slider)

        # SFX slider
        layout.addWidget(QLabel("SFX"))
        self._sfx_slider = QSlider(Qt.Orientation.Horizontal)
        self._sfx_slider.setRange(0, 100)
        self._sfx_slider.setValue(prefs.get("sfx_volume", 80))
        self._sfx_slider.setFixedWidth(120)
        layout.addWidget(self._sfx_slider)

        # Narrator slider
        layout.addWidget(QLabel("Narrator"))
        self._narrator_slider = QSlider(Qt.Orientation.Horizontal)
        self._narrator_slider.setRange(0, 100)
        self._narrator_slider.setValue(prefs.get("narrator_volume", 100))
        self._narrator_slider.setFixedWidth(120)
        layout.addWidget(self._narrator_slider)

        layout.addStretch()

        # Debounce timers
        self._music_debounce = QTimer(self)
        self._music_debounce.setSingleShot(True)
        self._music_debounce.setInterval(self._debounce_ms)
        self._music_debounce.timeout.connect(self._apply_music_volume)

        self._sfx_debounce = QTimer(self)
        self._sfx_debounce.setSingleShot(True)
        self._sfx_debounce.setInterval(self._debounce_ms)
        self._sfx_debounce.timeout.connect(self._apply_sfx_volume)

        self._narrator_debounce = QTimer(self)
        self._narrator_debounce.setSingleShot(True)
        self._narrator_debounce.setInterval(self._debounce_ms)
        self._narrator_debounce.timeout.connect(self._apply_narrator_volume)

        # Connect slider signals to debounce timers
        self._music_slider.valueChanged.connect(lambda _: self._music_debounce.start())
        self._sfx_slider.valueChanged.connect(lambda _: self._sfx_debounce.start())
        self._narrator_slider.valueChanged.connect(lambda _: self._narrator_debounce.start())

    def connect_audio(self, *, mixer: Any = None, audio_client: Any = None) -> None:
        """Wire volume controls to AudioMixer and/or LocalAudioClient."""
        if mixer is not None:
            self._mixer = mixer
        if audio_client is not None:
            self._audio_client = audio_client
        # Apply saved slider values immediately so mixer matches UI on connect
        self._apply_music_volume()
        self._apply_sfx_volume()
        self._apply_narrator_volume()

    def _apply_music_volume(self) -> None:
        if self._mixer is not None:
            self._mixer.set_volume("music", self._music_slider.value() / 100.0)
        self._save_prefs()

    def _apply_sfx_volume(self) -> None:
        if self._mixer is not None:
            self._mixer.set_volume("sfx", self._sfx_slider.value() / 100.0)
        self._save_prefs()

    def _apply_narrator_volume(self) -> None:
        if self._audio_client is not None:
            self._audio_client.set_tts_volume(self._narrator_slider.value() / 100.0)
        self._save_prefs()

    def _save_prefs(self) -> None:
        try:
            self._prefs_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "music_volume": self._music_slider.value(),
                "sfx_volume": self._sfx_slider.value(),
                "narrator_volume": self._narrator_slider.value(),
            }
            self._prefs_path.write_text(json.dumps(data))
        except Exception as exc:
            log.warning("Failed to save audio prefs: %s", exc)

    def _load_prefs(self) -> dict:
        try:
            if self._prefs_path.exists():
                return json.loads(self._prefs_path.read_text())
        except Exception as exc:
            log.warning("Failed to load audio prefs: %s", exc)
        return {}
