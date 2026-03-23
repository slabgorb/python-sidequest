"""MicRouter — local mic capture with push-to-talk state machine.

Story 46-1: Local mic capture via sounddevice with push-to-talk key binding.
"""

from __future__ import annotations

import logging

import sounddevice as sd

logger = logging.getLogger(__name__)


class MicRouter:
    """PTT-driven mic capture using sounddevice."""

    def __init__(
        self,
        sample_rate: int = 48000,
        channels: int = 1,
        dtype: str = "int16",
        on_error=None,
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.dtype = dtype
        self.max_capture_seconds = 30
        self.on_ptt_start = None
        self.on_ptt_end = None

        self._on_error = on_error
        self._buffer = bytearray()
        self._stream = None
        self._capturing = False
        self._available = True

    @property
    def is_capturing(self) -> bool:
        return self._capturing

    @property
    def available(self) -> bool:
        return self._available

    def get_audio_buffer(self) -> bytes:
        return bytes(self._buffer)

    def on_ptt_pressed(self) -> None:
        if not self._available:
            return
        if self._capturing:
            return

        self._buffer = bytearray()

        try:
            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype=self.dtype,
                callback=self._audio_callback,
            )
            self._stream.start()
        except sd.PortAudioError as e:
            self._available = False
            if self._on_error:
                self._on_error(e)
            return

        self._capturing = True
        if self.on_ptt_start:
            self.on_ptt_start()

    def on_ptt_released(self) -> None:
        if not self._capturing:
            return
        self._stop_capture()

    def _stop_capture(self) -> None:
        self._capturing = False
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        if self.on_ptt_end:
            self.on_ptt_end()

    def _audio_callback(self, indata, frames, time, status) -> None:
        if not self._capturing:
            return
        
        self._buffer.extend(indata.tobytes())

        max_bytes = self.sample_rate * 2 * self.channels * self.max_capture_seconds
        if len(self._buffer) >= max_bytes:
            self._buffer = self._buffer[:max_bytes]
            logger.warning(
                "Mic capture reached %d-second buffer cap, auto-stopping",
                self.max_capture_seconds,
            )
            self._stop_capture()
