"""Lightweight audio emotion classifier for player tone detection.

Story 33-13: Runs in parallel with Whisper transcription to detect
player emotion from audio features (pitch variance, energy, speaking
rate). Results are attached to the Transcript model and injected into
narrator prompts.

This is an MVP feature-based approach — no large ML model required.
Uses simple audio signal analysis to classify into game-useful emotions:
calm, nervous, excited, angry, sad, confident.
"""

from __future__ import annotations

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# Game-useful emotion categories
EMOTIONS = ("calm", "nervous", "excited", "angry", "sad", "confident")

# Audio analysis thresholds (tuned for 16kHz mono float32 input)
_SILENCE_RMS_THRESHOLD = 0.01
_HIGH_ENERGY_THRESHOLD = 0.15
_HIGH_PITCH_VAR_THRESHOLD = 50.0
_LOW_PITCH_VAR_THRESHOLD = 15.0
_FAST_SPEAKING_RATE_THRESHOLD = 8.0  # zero-crossings per ms


class EmotionResult(BaseModel):
    """Result of audio emotion classification."""

    emotion: str
    confidence: float


class EmotionClassifier:
    """Lightweight audio emotion classifier using signal features.

    Analyses pitch variance, RMS energy, and speaking rate to classify
    player tone into game-useful emotion categories. Designed to run
    concurrently with Whisper via run_in_executor.
    """

    def __init__(self) -> None:
        self._executor: ThreadPoolExecutor | None = ThreadPoolExecutor(max_workers=1)
        self._warmed_up: bool = False

    async def warm_up(self) -> None:
        """Pre-warm the classifier (minimal for feature-based approach)."""
        if self._warmed_up:
            return
        # Run a tiny classification to verify everything works
        dummy = np.zeros(1600, dtype=np.float32)
        self.classify_sync(dummy)
        self._warmed_up = True
        logger.info("EmotionClassifier: warmed up")

    def classify_sync(self, audio: np.ndarray) -> EmotionResult:
        """Synchronous emotion classification from audio features.

        Args:
            audio: 16kHz mono float32 numpy array.

        Returns:
            EmotionResult with emotion label and confidence score.
        """
        if len(audio) < 160:
            # Very short audio — not enough to analyse
            return EmotionResult(emotion="calm", confidence=0.3)

        # --- Feature extraction ---
        rms_energy = float(np.sqrt(np.mean(audio ** 2)))
        zero_crossings = int(np.sum(np.abs(np.diff(np.sign(audio))) > 0))
        zcr_per_ms = zero_crossings / (len(audio) / 16.0)  # per ms

        # Pitch variance via autocorrelation
        pitch_var = self._estimate_pitch_variance(audio)

        # --- Classification logic ---
        if rms_energy < _SILENCE_RMS_THRESHOLD:
            return EmotionResult(emotion="calm", confidence=0.7)

        # High energy + high pitch variance = excited or angry
        if rms_energy > _HIGH_ENERGY_THRESHOLD:
            if zcr_per_ms > _FAST_SPEAKING_RATE_THRESHOLD:
                return EmotionResult(emotion="excited", confidence=0.65)
            if pitch_var > _HIGH_PITCH_VAR_THRESHOLD:
                return EmotionResult(emotion="angry", confidence=0.55)
            return EmotionResult(emotion="confident", confidence=0.6)

        # Moderate energy
        if pitch_var > _HIGH_PITCH_VAR_THRESHOLD:
            if zcr_per_ms > _FAST_SPEAKING_RATE_THRESHOLD:
                return EmotionResult(emotion="nervous", confidence=0.55)
            return EmotionResult(emotion="excited", confidence=0.5)

        if pitch_var < _LOW_PITCH_VAR_THRESHOLD and rms_energy < 0.08:
            return EmotionResult(emotion="sad", confidence=0.45)

        return EmotionResult(emotion="calm", confidence=0.5)

    def _estimate_pitch_variance(self, audio: np.ndarray) -> float:
        """Estimate pitch variance using zero-crossing rate in windowed frames.

        Returns variance of per-frame zero-crossing rates as a proxy
        for pitch variation.
        """
        frame_size = 800  # 50ms frames at 16kHz
        if len(audio) < frame_size * 2:
            return 0.0

        n_frames = len(audio) // frame_size
        zcrs = []
        for i in range(n_frames):
            frame = audio[i * frame_size : (i + 1) * frame_size]
            zc = int(np.sum(np.abs(np.diff(np.sign(frame))) > 0))
            zcrs.append(zc)

        if len(zcrs) < 2:
            return 0.0
        return float(np.var(zcrs))

    async def classify(self, audio: np.ndarray) -> EmotionResult:
        """Async emotion classification — runs in executor thread.

        Args:
            audio: 16kHz mono float32 numpy array.

        Returns:
            EmotionResult with emotion label and confidence.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            self._executor,
            self.classify_sync,
            audio,
        )

    async def classify_safe(self, audio: np.ndarray) -> EmotionResult | None:
        """Classify with graceful degradation — returns None on any error.

        This is the primary entry point for production use. If classification
        fails for any reason, the transcript proceeds without emotion data.
        """
        try:
            if len(audio) == 0:
                return None
            return await self.classify(audio)
        except Exception:
            logger.warning("EmotionClassifier: classification failed", exc_info=True)
            return None

    def format_prompt_context(self, result: EmotionResult | None) -> str:
        """Format emotion result as narrator prompt context.

        Args:
            result: Emotion classification result, or None if unavailable.

        Returns:
            Prompt context string, or empty string if no result.
        """
        if result is None:
            return ""
        return f"[Player tone: {result.emotion}, confidence: {result.confidence:.2f}]"

    async def shutdown(self) -> None:
        """Release resources and shut down executor."""
        self._warmed_up = False
        if self._executor is not None:
            self._executor.shutdown(wait=False)
            self._executor = None
        logger.info("EmotionClassifier: shutdown complete")
