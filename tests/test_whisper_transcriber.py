"""Tests for WhisperTranscriber — async mlx-whisper speech-to-text.

Story 33-2: mlx-whisper integration
Tests cover unit-level behavior with mocked mlx-whisper.

Acceptance criteria covered:
  - AC1: Instantiation and warm_up()
  - AC2: transcribe() returns Transcript model
  - AC3: Audio format conversion (48kHz stereo PCM -> 16kHz mono float32)
  - AC4: transcribe() runs in executor (non-blocking)
  - AC5: shutdown() releases resources
  - AC7: Unit tests with mocked mlx-whisper
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def transcriber():
    """Create a WhisperTranscriber with mocked mlx_whisper."""
    from sidequest.discord.whisper_transcriber import WhisperTranscriber

    return WhisperTranscriber(model_size="tiny")


@pytest.fixture
def sample_audio_16k_mono():
    """Sample 16kHz mono float32 audio — 1 second of a 440Hz sine wave."""
    t = np.linspace(0, 1.0, 16000, dtype=np.float32)
    return np.sin(2 * np.pi * 440 * t).astype(np.float32)


@pytest.fixture
def sample_pcm_48k_stereo():
    """Sample 48kHz stereo int16 PCM bytes — 0.5s of silence."""
    num_samples = 24000  # 0.5s at 48kHz
    # Stereo: interleave L and R channels
    stereo = np.zeros(num_samples * 2, dtype=np.int16)
    return stereo.tobytes()


# ---------------------------------------------------------------------------
# AC1: Instantiation and warm_up
# ---------------------------------------------------------------------------


class TestInstantiationAndWarmup:
    """AC1: WhisperTranscriber can be instantiated and warmed up."""

    def test_can_instantiate(self):
        from sidequest.discord.whisper_transcriber import WhisperTranscriber

        wt = WhisperTranscriber()
        assert wt is not None

    def test_can_instantiate_with_model_size(self):
        from sidequest.discord.whisper_transcriber import WhisperTranscriber

        wt = WhisperTranscriber(model_size="large-v3")
        assert wt._model_size == "large-v3"

    @pytest.mark.asyncio
    async def test_warm_up_loads_model(self, transcriber):
        """warm_up() should set _model_loaded flag."""
        with patch("sidequest.discord.whisper_transcriber.mlx_whisper") as mock_mlx:
            mock_mlx.transcribe.return_value = {
                "text": "", "segments": [], "language": "en"
            }
            await transcriber.warm_up()
            assert transcriber._model_loaded is True

    @pytest.mark.asyncio
    async def test_warm_up_is_coroutine(self, transcriber):
        assert asyncio.iscoroutinefunction(transcriber.warm_up)


# ---------------------------------------------------------------------------
# AC2: transcribe() returns Transcript model
# ---------------------------------------------------------------------------


class TestTranscribe:
    """AC2: transcribe() returns a structured Transcript."""

    def test_transcript_model_has_required_fields(self):
        from sidequest.discord.whisper_transcriber import Transcript

        t = Transcript(text="Hello world", user_id=12345, duration_ms=1500.0)
        assert t.text == "Hello world"
        assert t.user_id == 12345
        assert t.duration_ms == 1500.0

    def test_transcript_confidence_optional(self):
        from sidequest.discord.whisper_transcriber import Transcript

        t = Transcript(text="test", user_id=1, duration_ms=100.0)
        assert t.confidence is None

    def test_transcript_confidence_settable(self):
        from sidequest.discord.whisper_transcriber import Transcript

        t = Transcript(text="test", user_id=1, duration_ms=100.0, confidence=0.95)
        assert t.confidence == 0.95

    @pytest.mark.asyncio
    async def test_transcribe_returns_transcript(
        self, transcriber, sample_audio_16k_mono
    ):
        """transcribe() returns a Transcript with recognized text."""
        mock_result = {
            "text": "Hello adventurers",
            "segments": [{"text": "Hello adventurers"}],
            "language": "en",
        }
        with patch("sidequest.discord.whisper_transcriber.mlx_whisper") as mock_mlx:
            mock_mlx.transcribe.return_value = mock_result
            result = await transcriber.transcribe(sample_audio_16k_mono, user_id=111)

        assert result.text == "Hello adventurers"
        assert result.user_id == 111
        assert result.duration_ms > 0

    @pytest.mark.asyncio
    async def test_transcribe_is_coroutine(self, transcriber):
        assert asyncio.iscoroutinefunction(transcriber.transcribe)


# ---------------------------------------------------------------------------
# AC3: Audio format conversion
# ---------------------------------------------------------------------------


class TestAudioFormatConversion:
    """AC3: PCM 48kHz stereo -> 16kHz mono float32."""

    def test_convert_pcm_to_float32(self):
        from sidequest.discord.whisper_transcriber import convert_audio

        # 48kHz stereo, 0.1s = 4800 samples * 2 channels = 9600 int16 values
        pcm = np.zeros(9600, dtype=np.int16).tobytes()
        result = convert_audio(pcm, src_rate=48000, channels=2)
        assert result.dtype == np.float32
        # Should be mono
        assert result.ndim == 1

    def test_convert_resamples_to_16khz(self):
        from sidequest.discord.whisper_transcriber import convert_audio

        # 0.5s at 48kHz stereo = 24000 * 2 = 48000 int16 values
        pcm = np.zeros(48000, dtype=np.int16).tobytes()
        result = convert_audio(pcm, src_rate=48000, channels=2)
        # Expected length: 0.5s * 16000 = 8000 samples (approximately)
        expected_len = int(24000 * 16000 / 48000)
        assert abs(len(result) - expected_len) <= 1

    def test_convert_mono_input(self):
        from sidequest.discord.whisper_transcriber import convert_audio

        # 0.1s at 48kHz mono = 4800 int16 values
        pcm = np.zeros(4800, dtype=np.int16).tobytes()
        result = convert_audio(pcm, src_rate=48000, channels=1)
        assert result.dtype == np.float32
        assert result.ndim == 1

    def test_convert_normalizes_to_neg1_pos1(self):
        from sidequest.discord.whisper_transcriber import convert_audio

        # Max int16 value
        pcm = np.array([32767] * 4800, dtype=np.int16).tobytes()
        result = convert_audio(pcm, src_rate=48000, channels=1)
        assert result.max() <= 1.0
        assert result.min() >= -1.0

    def test_convert_preserves_signal(self):
        from sidequest.discord.whisper_transcriber import convert_audio

        # Non-zero signal
        t = np.linspace(0, 0.1, 4800)
        signal = (np.sin(2 * np.pi * 440 * t) * 16000).astype(np.int16)
        pcm = signal.tobytes()
        result = convert_audio(pcm, src_rate=48000, channels=1)
        # Result should have non-zero energy
        assert np.abs(result).max() > 0.01


# ---------------------------------------------------------------------------
# AC4: Non-blocking execution
# ---------------------------------------------------------------------------


class TestNonBlockingExecution:
    """AC4: transcribe() does not block the asyncio event loop."""

    @pytest.mark.asyncio
    async def test_transcribe_uses_executor(
        self, transcriber, sample_audio_16k_mono
    ):
        """transcribe() should use run_in_executor to avoid blocking."""
        mock_result = {
            "text": "test",
            "segments": [],
            "language": "en",
        }
        with patch("sidequest.discord.whisper_transcriber.mlx_whisper") as mock_mlx:
            mock_mlx.transcribe.return_value = mock_result
            with patch.object(
                asyncio.get_event_loop(),
                "run_in_executor",
                new_callable=AsyncMock,
            ) as mock_executor:
                mock_executor.return_value = mock_result
                await transcriber.transcribe(sample_audio_16k_mono, user_id=1)
                mock_executor.assert_awaited_once()


# ---------------------------------------------------------------------------
# AC5: shutdown() releases resources
# ---------------------------------------------------------------------------


class TestShutdown:
    """AC5: shutdown() releases model resources."""

    @pytest.mark.asyncio
    async def test_shutdown_resets_model_loaded(self, transcriber):
        with patch("sidequest.discord.whisper_transcriber.mlx_whisper") as mock_mlx:
            mock_mlx.transcribe.return_value = {
                "text": "", "segments": [], "language": "en"
            }
            await transcriber.warm_up()
            assert transcriber._model_loaded is True
            await transcriber.shutdown()
            assert transcriber._model_loaded is False

    @pytest.mark.asyncio
    async def test_shutdown_is_coroutine(self, transcriber):
        assert asyncio.iscoroutinefunction(transcriber.shutdown)

    @pytest.mark.asyncio
    async def test_double_shutdown_is_safe(self, transcriber):
        await transcriber.shutdown()
        await transcriber.shutdown()

    @pytest.mark.asyncio
    async def test_shutdown_shuts_down_executor(self, transcriber):
        with patch("sidequest.discord.whisper_transcriber.mlx_whisper") as mock_mlx:
            mock_mlx.transcribe.return_value = {
                "text": "", "segments": [], "language": "en"
            }
            await transcriber.warm_up()
            await transcriber.shutdown()
            assert transcriber._executor is None


# ---------------------------------------------------------------------------
# AC7: Dependency check
# ---------------------------------------------------------------------------


class TestDependency:
    """mlx-whisper is in pyproject.toml."""

    def test_mlx_whisper_in_pyproject(self):
        from pathlib import Path

        pyproject = Path(__file__).parent.parent / "pyproject.toml"
        content = pyproject.read_text()
        assert "mlx-whisper" in content
