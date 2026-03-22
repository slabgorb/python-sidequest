"""Tests for EmotionClassifier (Story 33-13).

Verifies audio emotion classification, Transcript model extension,
parallel execution with Whisper, and graceful degradation.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest

from sidequest.discord.emotion_classifier import (
    EmotionClassifier,
    EmotionResult,
)
from sidequest.discord.whisper_transcriber import Transcript


# ---------------------------------------------------------------------------
# AC1 – EmotionResult model
# ---------------------------------------------------------------------------

class TestEmotionResult:
    def test_create_emotion_result(self):
        result = EmotionResult(emotion="nervous", confidence=0.82)
        assert result.emotion == "nervous"
        assert result.confidence == 0.82

    def test_emotion_labels_are_strings(self):
        result = EmotionResult(emotion="excited", confidence=0.5)
        assert isinstance(result.emotion, str)

    def test_confidence_range(self):
        result = EmotionResult(emotion="calm", confidence=0.0)
        assert result.confidence >= 0.0
        result2 = EmotionResult(emotion="angry", confidence=1.0)
        assert result2.confidence <= 1.0


# ---------------------------------------------------------------------------
# AC3 – Transcript model extended with emotion fields
# ---------------------------------------------------------------------------

class TestTranscriptEmotionFields:
    def test_transcript_without_emotion(self):
        t = Transcript(text="Hello", user_id=123, duration_ms=500.0)
        assert t.emotion is None
        assert t.emotion_confidence is None

    def test_transcript_with_emotion(self):
        t = Transcript(
            text="I open the chest",
            user_id=123,
            duration_ms=1200.0,
            emotion="nervous",
            emotion_confidence=0.75,
        )
        assert t.emotion == "nervous"
        assert t.emotion_confidence == 0.75


# ---------------------------------------------------------------------------
# AC1 – classify() returns emotion + confidence
# ---------------------------------------------------------------------------

class TestClassify:
    def test_classify_returns_emotion_result(self):
        classifier = EmotionClassifier()
        audio = np.random.randn(16000).astype(np.float32)  # 1s of noise
        result = classifier.classify_sync(audio)
        assert isinstance(result, EmotionResult)
        assert isinstance(result.emotion, str)
        assert 0.0 <= result.confidence <= 1.0

    def test_classify_silence_returns_calm(self):
        classifier = EmotionClassifier()
        audio = np.zeros(16000, dtype=np.float32)
        result = classifier.classify_sync(audio)
        assert result.emotion == "calm"

    def test_classify_loud_audio(self):
        classifier = EmotionClassifier()
        # High energy, varied pitch signal
        t = np.linspace(0, 1, 16000)
        audio = (np.sin(2 * np.pi * 400 * t) * 0.9).astype(np.float32)
        result = classifier.classify_sync(audio)
        assert isinstance(result, EmotionResult)

    def test_classify_very_short_audio(self):
        classifier = EmotionClassifier()
        audio = np.random.randn(160).astype(np.float32)  # 10ms
        result = classifier.classify_sync(audio)
        assert isinstance(result, EmotionResult)

    @pytest.mark.asyncio
    async def test_classify_async(self):
        classifier = EmotionClassifier()
        audio = np.random.randn(16000).astype(np.float32)
        result = await classifier.classify(audio)
        assert isinstance(result, EmotionResult)


# ---------------------------------------------------------------------------
# AC2 – Runs concurrently with transcription (no added latency)
# ---------------------------------------------------------------------------

class TestParallelExecution:
    @pytest.mark.asyncio
    async def test_runs_in_parallel(self):
        """Emotion classification should run concurrently, not sequentially."""
        classifier = EmotionClassifier()
        audio = np.random.randn(16000).astype(np.float32)

        # Simulate running both in parallel
        async def fake_transcribe():
            await asyncio.sleep(0.01)
            return "transcribed text"

        results = await asyncio.gather(
            classifier.classify(audio),
            fake_transcribe(),
        )

        emotion_result, text = results
        assert isinstance(emotion_result, EmotionResult)
        assert text == "transcribed text"


# ---------------------------------------------------------------------------
# AC4 – Narrator prompt includes emotion context
# ---------------------------------------------------------------------------

class TestEmotionPromptContext:
    def test_format_prompt_context(self):
        classifier = EmotionClassifier()
        result = EmotionResult(emotion="nervous", confidence=0.82)
        context = classifier.format_prompt_context(result)
        assert "nervous" in context
        assert "0.82" in context or "0.8" in context

    def test_format_prompt_context_none(self):
        classifier = EmotionClassifier()
        context = classifier.format_prompt_context(None)
        assert context == ""

    def test_format_prompt_context_low_confidence(self):
        classifier = EmotionClassifier()
        result = EmotionResult(emotion="angry", confidence=0.2)
        context = classifier.format_prompt_context(result)
        # Low confidence results should still be formatted
        # (the narrator decides whether to use it)
        assert isinstance(context, str)


# ---------------------------------------------------------------------------
# AC5 – Graceful degradation
# ---------------------------------------------------------------------------

class TestGracefulDegradation:
    @pytest.mark.asyncio
    async def test_classify_returns_none_on_error(self):
        classifier = EmotionClassifier()
        # Pass invalid input to trigger error handling
        result = await classifier.classify_safe(np.array([], dtype=np.float32))
        assert result is None

    @pytest.mark.asyncio
    async def test_classify_safe_catches_exceptions(self):
        classifier = EmotionClassifier()
        with patch.object(
            classifier, "classify_sync", side_effect=RuntimeError("boom")
        ):
            result = await classifier.classify_safe(
                np.random.randn(16000).astype(np.float32)
            )
            assert result is None


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------

class TestLifecycle:
    @pytest.mark.asyncio
    async def test_shutdown(self):
        classifier = EmotionClassifier()
        await classifier.shutdown()
        assert classifier._executor is None

    @pytest.mark.asyncio
    async def test_warm_up(self):
        classifier = EmotionClassifier()
        await classifier.warm_up()
        assert classifier._warmed_up is True
