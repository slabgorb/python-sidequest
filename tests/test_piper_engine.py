"""Tests for PiperEngine — concrete SynthesisEngine using Piper TTS.

Story 6-2: Piper TTS integration — SynthesisEngine protocol and PiperEngine
RED phase — PiperEngine implementation tests.

Acceptance criteria covered:
  AC2: PiperEngine implementation (model loading, text normalization, routing)
  AC3: Integration tests, edge cases
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# PiperEngine basics
# ---------------------------------------------------------------------------


class TestPiperEngineImport:
    """PiperEngine should be importable and a SynthesisEngine subclass."""

    def test_import(self):
        from sidequest.voice.piper import PiperEngine  # noqa: F401

    def test_is_synthesis_engine(self):
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.protocol import SynthesisEngine

        assert issubclass(PiperEngine, SynthesisEngine)

    def test_name_property(self):
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine()
        assert engine.name == "piper"

    def test_supported_modes(self):
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.protocol import SynthesisMode

        engine = PiperEngine()
        assert SynthesisMode.BATCH in engine.supported_modes


# ---------------------------------------------------------------------------
# Model loading (AC2)
# ---------------------------------------------------------------------------


class TestPiperEngineModelLoading:
    """AC2: Load Piper model(s) efficiently."""

    def test_default_model(self):
        """PiperEngine should have a default model."""
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine()
        assert engine.default_model is not None
        assert isinstance(engine.default_model, str)

    def test_custom_model_path(self):
        """PiperEngine can be initialized with a specific model."""
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine(model="en_US-lessac-medium")
        assert engine.default_model == "en_US-lessac-medium"

    @pytest.mark.asyncio
    async def test_warm_up_loads_model(self):
        """warm_up should prepare the model for synthesis."""
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine()
        # Patch the actual piper loading to avoid real model download
        with patch.object(engine, "_load_model") as mock_load:
            await engine.warm_up()
            mock_load.assert_called_once()

    @pytest.mark.asyncio
    async def test_warm_up_sets_ready_state(self):
        """After warm_up, engine should be ready."""
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
            assert engine.is_ready

    @pytest.mark.asyncio
    async def test_synthesize_before_warm_up_raises(self):
        """Synthesize without warm_up should raise."""
        from sidequest.voice.errors import ModelLoadError
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.protocol import VoicePreset

        engine = PiperEngine()
        preset = VoicePreset(name="narrator")
        with pytest.raises(ModelLoadError):
            await engine.synthesize("Hello", preset)

    @pytest.mark.asyncio
    async def test_shutdown_releases_resources(self):
        """shutdown should release the model."""
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        await engine.shutdown()
        assert not engine.is_ready


# ---------------------------------------------------------------------------
# Text normalization (AC2)
# ---------------------------------------------------------------------------


class TestTextNormalization:
    """AC2: Handle text normalization."""

    def test_normalize_strips_whitespace(self):
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine()
        assert engine._normalize_text("  hello world  ") == "hello world"

    def test_normalize_collapses_whitespace(self):
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine()
        assert engine._normalize_text("hello   world") == "hello world"

    def test_normalize_handles_newlines(self):
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine()
        result = engine._normalize_text("hello\nworld")
        assert "\n" not in result

    def test_normalize_empty_string(self):
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine()
        assert engine._normalize_text("") == ""

    def test_normalize_preserves_punctuation(self):
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine()
        text = "Hello, world! How are you?"
        assert engine._normalize_text(text) == text


# ---------------------------------------------------------------------------
# Synthesis (AC2)
# ---------------------------------------------------------------------------


class TestPiperSynthesis:
    """AC2: Synthesize text to AudioSegment."""

    @pytest.mark.asyncio
    async def test_synthesize_returns_audio_segment(self):
        """synthesize should return an AudioSegment with audio data."""
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.protocol import AudioSegment, VoicePreset

        engine = PiperEngine()
        # Mock the internal piper synthesis
        mock_audio = b"\x00" * 44100  # 1 second of fake audio
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_raw", return_value=mock_audio):
            preset = VoicePreset(name="narrator")
            result = await engine.synthesize("Hello adventurer", preset)
            assert isinstance(result, AudioSegment)
            assert len(result.data) > 0

    @pytest.mark.asyncio
    async def test_synthesize_uses_preset_model(self):
        """When preset specifies a model, use that model."""
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.protocol import VoicePreset

        engine = PiperEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_raw", return_value=b"\x00") as mock_syn:
            preset = VoicePreset(name="elf", model="en_US-amy-medium")
            await engine.synthesize("Greetings", preset)
            # The model parameter should be passed through
            call_args = mock_syn.call_args
            assert "en_US-amy-medium" in str(call_args)

    @pytest.mark.asyncio
    async def test_synthesize_sample_rate(self):
        """AudioSegment should have the correct sample rate for piper output."""
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.protocol import VoicePreset

        engine = PiperEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_raw", return_value=b"\x00" * 100):
            preset = VoicePreset(name="narrator")
            result = await engine.synthesize("Test", preset)
            # Piper typically outputs 22050 Hz
            assert result.sample_rate in (16000, 22050)


# ---------------------------------------------------------------------------
# Model variant routing (AC2)
# ---------------------------------------------------------------------------


class TestModelVariantRouting:
    """AC2: Route to appropriate model variant."""

    def test_select_model_from_preset(self):
        """When preset has a model, use it."""
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.protocol import VoicePreset

        engine = PiperEngine()
        preset = VoicePreset(name="narrator", model="en_US-lessac-high")
        model = engine._select_model(preset)
        assert model == "en_US-lessac-high"

    def test_select_model_falls_back_to_default(self):
        """When preset has no model, use engine default."""
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.protocol import VoicePreset

        engine = PiperEngine(model="en_US-lessac-medium")
        preset = VoicePreset(name="narrator")
        model = engine._select_model(preset)
        assert model == "en_US-lessac-medium"


# ---------------------------------------------------------------------------
# Edge cases (AC3)
# ---------------------------------------------------------------------------


class TestPiperEdgeCases:
    """AC3: Edge cases — empty text, unsupported languages, model load failures."""

    @pytest.mark.asyncio
    async def test_empty_text_returns_empty_segment(self):
        """Empty text should return an empty AudioSegment, not raise."""
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.protocol import VoicePreset

        engine = PiperEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_raw", return_value=b""):
            preset = VoicePreset(name="narrator")
            result = await engine.synthesize("", preset)
            assert result.data == b""
            assert result.duration_ms == 0

    @pytest.mark.asyncio
    async def test_model_load_failure(self):
        """Model load failure should raise ModelLoadError."""
        from sidequest.voice.errors import ModelLoadError
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine(model="nonexistent-model")
        with patch.object(
            engine, "_load_model", side_effect=ModelLoadError("Model not found")
        ):
            with pytest.raises(ModelLoadError, match="Model not found"):
                await engine.warm_up()

    @pytest.mark.asyncio
    async def test_synthesis_failure_wraps_error(self):
        """Internal piper errors should be wrapped in SynthesisFailedError."""
        from sidequest.voice.errors import SynthesisFailedError
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.protocol import VoicePreset

        engine = PiperEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(
            engine,
            "_synthesize_raw",
            side_effect=RuntimeError("piper crashed"),
        ):
            preset = VoicePreset(name="narrator")
            with pytest.raises(SynthesisFailedError, match="piper crashed"):
                await engine.synthesize("Hello", preset)

    @pytest.mark.asyncio
    async def test_whitespace_only_text(self):
        """Whitespace-only text normalizes to empty, returns empty segment."""
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.protocol import VoicePreset

        engine = PiperEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_raw", return_value=b""):
            preset = VoicePreset(name="narrator")
            result = await engine.synthesize("   \n\t  ", preset)
            assert result.data == b""

    def test_normalize_very_long_text(self):
        """Normalization should handle very long text without error."""
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine()
        long_text = "word " * 10000
        result = engine._normalize_text(long_text)
        assert len(result) > 0
