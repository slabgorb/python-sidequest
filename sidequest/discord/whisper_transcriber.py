"""Async mlx-whisper speech-to-text transcription.

Story 33-2: Wraps mlx-whisper for non-blocking transcription of
per-user audio buffers captured by VoiceReceiver.
"""

from __future__ import annotations

import asyncio
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import numpy as np
from pydantic import BaseModel
from scipy.signal import resample

logger = logging.getLogger(__name__)

# Lazy import — mlx-whisper may not be installed in test environments.
try:
    import mlx_whisper
except ImportError:  # pragma: no cover
    mlx_whisper = None  # type: ignore[assignment]


class Transcript(BaseModel):
    """Structured transcription result."""

    text: str
    user_id: int
    duration_ms: float
    confidence: float | None = None
    emotion: str | None = None
    emotion_confidence: float | None = None


def convert_audio(
    pcm_bytes: bytes,
    src_rate: int = 48000,
    channels: int = 2,
    target_rate: int = 16000,
) -> np.ndarray:
    """Convert raw PCM bytes to 16kHz mono float32 numpy array.

    Args:
        pcm_bytes: Raw PCM audio as int16 bytes.
        src_rate: Source sample rate (default 48000 from Discord).
        channels: Number of audio channels (default 2 for stereo).
        target_rate: Target sample rate for Whisper (default 16000).

    Returns:
        Mono float32 numpy array at target_rate.
    """
    audio_i16 = np.frombuffer(pcm_bytes, dtype=np.int16)

    # Stereo -> mono: average the two channels
    if channels == 2:
        audio_i16 = audio_i16.reshape(-1, 2).mean(axis=1).astype(np.int16)

    # int16 -> float32, normalized to [-1.0, 1.0]
    audio_f32 = audio_i16.astype(np.float32) / 32768.0

    # Resample to target rate
    if src_rate != target_rate:
        target_length = int(len(audio_f32) * target_rate / src_rate)
        audio_f32 = resample(audio_f32, target_length).astype(np.float32)

    return audio_f32


class WhisperTranscriber:
    """Async wrapper around mlx-whisper for speech-to-text.

    Uses a dedicated thread pool executor to avoid blocking
    the asyncio event loop during GPU-bound transcription.
    """

    def __init__(self, model_size: str = "large-v3") -> None:
        self._model_size = model_size
        self._model_loaded: bool = False
        self._executor: ThreadPoolExecutor | None = ThreadPoolExecutor(max_workers=1)

    async def warm_up(self) -> None:
        """Pre-load the Whisper model into GPU memory.

        Runs a tiny transcription to force model loading.
        """
        if self._model_loaded:
            return

        logger.info("WhisperTranscriber: warming up model %s", self._model_size)

        # Run a tiny transcription to force model loading
        dummy_audio = np.zeros(16000, dtype=np.float32)  # 1s silence
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            self._executor,
            self._transcribe_sync,
            dummy_audio,
        )
        self._model_loaded = True
        logger.info("WhisperTranscriber: model loaded")

    async def transcribe(
        self, audio: np.ndarray, user_id: int
    ) -> Transcript:
        """Transcribe audio to text.

        Args:
            audio: 16kHz mono float32 numpy array.
            user_id: Discord user ID of the speaker.

        Returns:
            Transcript with recognized text and metadata.
        """
        duration_ms = len(audio) / 16000.0 * 1000.0

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            self._executor,
            self._transcribe_sync,
            audio,
        )

        text = result.get("text", "").strip()
        return Transcript(
            text=text,
            user_id=user_id,
            duration_ms=duration_ms,
        )

    def _transcribe_sync(self, audio: np.ndarray) -> dict[str, Any]:
        """Synchronous transcription — runs in executor thread.

        Args:
            audio: 16kHz mono float32 numpy array.

        Returns:
            Raw mlx-whisper result dict.
        """
        return mlx_whisper.transcribe(
            audio,
            path_or_hf_repo=f"mlx-community/whisper-{self._model_size}-mlx",
        )

    async def shutdown(self) -> None:
        """Release model resources and shut down executor."""
        self._model_loaded = False
        if self._executor is not None:
            self._executor.shutdown(wait=False)
            self._executor = None
        logger.info("WhisperTranscriber: shutdown complete")
