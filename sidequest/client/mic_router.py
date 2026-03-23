"""MicRouter — local mic capture with push-to-talk state machine.

Story 46-1: Local mic capture via sounddevice with push-to-talk key binding.
"""

from __future__ import annotations

import logging
import threading

import sounddevice as sd

logger = logging.getLogger(__name__)

_DTYPE_BYTES = {"int16": 2, "int32": 4, "float32": 4, "int8": 1, "uint8": 1}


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
        self._lock = threading.Lock()

    @property
    def is_capturing(self) -> bool:
        return self._capturing

    @property
    def available(self) -> bool:
        return self._available

    def get_audio_buffer(self) -> bytes:
        with self._lock:
            return bytes(self._buffer)

    def on_ptt_pressed(self) -> None:
        if not self._available:
            return
        if self._capturing:
            return

        # Clean up stream left open by a prior buffer-cap auto-stop
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None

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

        cap_reached = False
        with self._lock:
            self._buffer.extend(indata.tobytes())

            bytes_per_sample = _DTYPE_BYTES.get(self.dtype, 2)
            max_bytes = (
                self.sample_rate
                * bytes_per_sample
                * self.channels
                * self.max_capture_seconds
            )
            if len(self._buffer) >= max_bytes:
                self._buffer = self._buffer[:max_bytes]
                self._capturing = False
                cap_reached = True

        if cap_reached:
            logger.warning(
                "Mic capture reached %d-second buffer cap, auto-stopping",
                self.max_capture_seconds,
            )
            # Fire hook outside lock. Stream cleanup is deferred to
            # on_ptt_released() or the next on_ptt_pressed() — calling
            # stream.stop()/close() from within a PortAudio callback deadlocks.
            if self.on_ptt_end:
                self.on_ptt_end()
