"""Tests for KokoroEngine — SynthesisEngine implementation for Kokoro TTS.

Story 34-2: KokoroEngine — SynthesisEngine implementation
RED phase — all tests should fail until implementation exists.

Acceptance criteria covered:
  AC1: KokoroEngine implements SynthesisEngine protocol (synthesize method signature)
  AC2: Voice selection — voice_id (0-53), blending for voice_id > 54
  AC3: Streaming support — synthesize() yields audio chunks
  AC4: Model caching — reuses ModelManager, idempotent warm-up
  AC5: Integration — works with SynthesisStream pipeline
  AC6: Error handling — graceful errors, wraps exceptions
  AC7: Text normalization
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from sidequest.voice.errors import ModelLoadError, SynthesisFailedError, VoicePresetError
from sidequest.voice.kokoro import KokoroEngine
from sidequest.voice.protocol import (
    AudioSegment,
    SynthesisEngine,
    SynthesisMode,
    VoicePreset,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _pcm_bytes(duration_samples: int = 1000) -> bytes:
    """Generate minimal valid PCM s16le bytes."""
    return b"\x00\x01" * duration_samples


# ---------------------------------------------------------------------------
# 1. SynthesisEngine protocol conformance (AC1)
# ---------------------------------------------------------------------------


class TestKokoroEngineProtocol:
    """KokoroEngine must fully implement the SynthesisEngine ABC."""

    def test_is_subclass_of_synthesis_engine(self):
        assert issubclass(KokoroEngine, SynthesisEngine)

    def test_name_property_returns_kokoro(self):
        engine = KokoroEngine()
        assert engine.name == "kokoro"

    def test_supported_modes_includes_streaming(self):
        engine = KokoroEngine()
        assert SynthesisMode.STREAMING in engine.supported_modes

    def test_supported_modes_includes_batch(self):
        engine = KokoroEngine()
        assert SynthesisMode.BATCH in engine.supported_modes


# ---------------------------------------------------------------------------
# 2. Voice selection (AC2)
# ---------------------------------------------------------------------------


class TestKokoroVoiceSelection:
    """Voice selection: voice_id 0-53 for built-in, >54 for blending."""

    def test_default_voice_id(self):
        engine = KokoroEngine()
        assert engine.default_voice_id is not None
        assert isinstance(engine.default_voice_id, int)
        assert 0 <= engine.default_voice_id <= 53

    def test_custom_voice_id(self):
        engine = KokoroEngine(voice_id=7)
        assert engine.default_voice_id == 7

    def test_list_voices_returns_available_voices(self):
        """list_voices should return at least the 54 built-in voices."""
        engine = KokoroEngine()
        voices = engine.list_voices()
        assert isinstance(voices, list)
        assert len(voices) >= 54

    def test_voice_id_from_preset_model(self):
        """VoicePreset.model field maps to Kokoro voice_id."""
        engine = KokoroEngine()
        preset = VoicePreset(name="narrator", model="42")
        voice_id = engine._resolve_voice_id(preset)
        assert voice_id == 42

    def test_voice_id_falls_back_to_default(self):
        """When preset has no model, use engine default voice_id."""
        engine = KokoroEngine(voice_id=5)
        preset = VoicePreset(name="narrator")
        voice_id = engine._resolve_voice_id(preset)
        assert voice_id == 5

    def test_voice_blending_for_id_above_54(self):
        """voice_id > 54 triggers voice blending (combining two voices)."""
        engine = KokoroEngine()
        preset = VoicePreset(name="blended", model="55")
        voice_id = engine._resolve_voice_id(preset)
        assert voice_id == 55
        assert engine._is_blend_voice(voice_id)

    def test_standard_voice_is_not_blend(self):
        """voice_id 0-53 are standard, not blended."""
        engine = KokoroEngine()
        assert not engine._is_blend_voice(10)
        assert not engine._is_blend_voice(53)


# ---------------------------------------------------------------------------
# 3. Model loading and caching (AC4)
# ---------------------------------------------------------------------------


class TestKokoroModelLoading:
    """Model loading, warm-up, and caching via ModelManager."""

    def test_is_ready_false_before_warm_up(self):
        engine = KokoroEngine()
        assert engine.is_ready is False

    @pytest.mark.asyncio
    async def test_warm_up_loads_model(self):
        engine = KokoroEngine()
        with patch.object(engine, "_load_model") as mock_load:
            await engine.warm_up()
            mock_load.assert_called_once()

    @pytest.mark.asyncio
    async def test_warm_up_sets_is_ready(self):
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        assert engine.is_ready is True

    @pytest.mark.asyncio
    async def test_warm_up_failure_raises_model_load_error(self):
        engine = KokoroEngine()
        with patch.object(
            engine, "_load_model", side_effect=ModelLoadError("Kokoro weights not found")
        ):
            with pytest.raises(ModelLoadError, match="Kokoro weights not found"):
                await engine.warm_up()

    @pytest.mark.asyncio
    async def test_warm_up_failure_leaves_not_ready(self):
        engine = KokoroEngine()
        with patch.object(engine, "_load_model", side_effect=ModelLoadError("fail")):
            with pytest.raises(ModelLoadError):
                await engine.warm_up()
        assert engine.is_ready is False

    @pytest.mark.asyncio
    async def test_warm_up_idempotent_only_loads_once(self):
        """Calling warm_up() twice should only load the model once (AC4 caching)."""
        engine = KokoroEngine()
        with patch.object(engine, "_load_model") as mock_load:
            await engine.warm_up()
            await engine.warm_up()
            mock_load.assert_called_once()

    @pytest.mark.asyncio
    async def test_shutdown_clears_ready_state(self):
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        await engine.shutdown()
        assert engine.is_ready is False

    def test_default_sample_rate_is_24000(self):
        """Kokoro outputs 24kHz audio."""
        engine = KokoroEngine()
        assert engine.SAMPLE_RATE == 24000


# ---------------------------------------------------------------------------
# 4. Synthesis (AC1, AC3)
# ---------------------------------------------------------------------------


class TestKokoroSynthesis:
    """Core synthesis: batch and streaming output."""

    @pytest.mark.asyncio
    async def test_synthesize_requires_warm_up(self):
        engine = KokoroEngine()
        preset = VoicePreset(name="narrator")
        with pytest.raises(ModelLoadError, match="not ready"):
            await engine.synthesize("Hello adventurer", preset)

    @pytest.mark.asyncio
    async def test_synthesize_returns_audio_segment(self):
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_raw", return_value=_pcm_bytes(2000)):
            preset = VoicePreset(name="narrator")
            result = await engine.synthesize("The tavern door creaks open.", preset)
        assert isinstance(result, AudioSegment)
        assert len(result.data) > 0

    @pytest.mark.asyncio
    async def test_synthesize_sample_rate_is_24khz(self):
        """Kokoro outputs 24kHz audio."""
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_raw", return_value=_pcm_bytes(500)):
            preset = VoicePreset(name="narrator")
            result = await engine.synthesize("Test", preset)
        assert result.sample_rate == 24000

    @pytest.mark.asyncio
    async def test_synthesize_mono_output(self):
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_raw", return_value=_pcm_bytes(500)):
            preset = VoicePreset(name="narrator")
            result = await engine.synthesize("Hello", preset)
        assert result.channels == 1

    @pytest.mark.asyncio
    async def test_synthesize_empty_text_returns_empty_segment(self):
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        preset = VoicePreset(name="narrator")
        result = await engine.synthesize("", preset)
        assert isinstance(result, AudioSegment)
        assert result.data == b""
        assert result.duration_ms == 0

    @pytest.mark.asyncio
    async def test_synthesize_uses_voice_id_from_preset(self):
        """When preset.model specifies a voice_id, pass it through."""
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_raw", return_value=_pcm_bytes(500)) as mock_syn:
            preset = VoicePreset(name="villain", model="12")
            await engine.synthesize("You will kneel.", preset)
            assert mock_syn.call_args.kwargs["voice_id"] == 12

    @pytest.mark.asyncio
    async def test_synthesize_respects_speed_param(self):
        """VoicePreset.rate should control synthesis speed."""
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_raw", return_value=_pcm_bytes(500)) as mock_syn:
            preset = VoicePreset(name="narrator", rate=1.2)
            await engine.synthesize("Quickly now!", preset)
            assert mock_syn.call_args.kwargs["speed"] == pytest.approx(1.2)


# ---------------------------------------------------------------------------
# 5. Streaming synthesis (AC3)
# ---------------------------------------------------------------------------


class TestKokoroStreaming:
    """Streaming support: synthesize_stream yields audio chunks."""

    @pytest.mark.asyncio
    async def test_synthesize_stream_exists(self):
        """KokoroEngine should have a synthesize_stream method."""
        engine = KokoroEngine()
        assert hasattr(engine, "synthesize_stream")
        assert callable(engine.synthesize_stream)

    @pytest.mark.asyncio
    async def test_synthesize_stream_yields_chunks(self):
        """synthesize_stream should yield multiple AudioSegment chunks."""
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()

        chunks = []
        with patch.object(
            engine,
            "_synthesize_raw_chunks",
            return_value=[_pcm_bytes(500), _pcm_bytes(500), _pcm_bytes(500)],
        ):
            preset = VoicePreset(name="narrator")
            async for chunk in engine.synthesize_stream(
                "A long sentence that should produce multiple chunks.", preset
            ):
                chunks.append(chunk)

        assert len(chunks) >= 1
        assert all(isinstance(c, AudioSegment) for c in chunks)

    @pytest.mark.asyncio
    async def test_synthesize_stream_requires_warm_up(self):
        """Streaming without warm_up should raise."""
        engine = KokoroEngine()
        preset = VoicePreset(name="narrator")
        with pytest.raises(ModelLoadError, match="not ready"):
            async for _ in engine.synthesize_stream("Hello", preset):
                pass

    @pytest.mark.asyncio
    async def test_synthesize_stream_each_chunk_has_audio(self):
        """Each streamed chunk should contain non-empty audio data."""
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()

        with patch.object(
            engine,
            "_synthesize_raw_chunks",
            return_value=[_pcm_bytes(500), _pcm_bytes(300)],
        ):
            preset = VoicePreset(name="narrator")
            async for chunk in engine.synthesize_stream("Some text.", preset):
                assert isinstance(chunk, AudioSegment)
                assert len(chunk.data) > 0
                assert chunk.sample_rate == 24000

    @pytest.mark.asyncio
    async def test_synthesize_stream_wraps_internal_errors(self):
        """Internal errors during streaming should be wrapped in SynthesisFailedError."""
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()

        with patch.object(
            engine,
            "_synthesize_raw_chunks",
            side_effect=RuntimeError("kokoro stream crashed"),
        ):
            preset = VoicePreset(name="narrator")
            with pytest.raises(SynthesisFailedError, match="kokoro stream crashed"):
                async for _ in engine.synthesize_stream("Hello", preset):
                    pass


# ---------------------------------------------------------------------------
# 6. Error handling (AC6)
# ---------------------------------------------------------------------------


class TestKokoroErrorHandling:
    """Error handling: wraps exceptions, graceful failures."""

    @pytest.mark.asyncio
    async def test_synthesis_failure_wraps_in_synthesis_failed_error(self):
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(
            engine,
            "_synthesize_raw",
            side_effect=RuntimeError("kokoro internal error"),
        ):
            preset = VoicePreset(name="narrator")
            with pytest.raises(SynthesisFailedError, match="kokoro internal error"):
                await engine.synthesize("This will fail", preset)

    @pytest.mark.asyncio
    async def test_model_load_error_propagates(self):
        engine = KokoroEngine(model="nonexistent-model")
        with patch.object(
            engine, "_load_model", side_effect=ModelLoadError("Model not found")
        ):
            with pytest.raises(ModelLoadError, match="Model not found"):
                await engine.warm_up()

    @pytest.mark.asyncio
    async def test_negative_voice_id_raises_value_error(self):
        """Negative voice_id should raise ValueError, not silently proceed."""
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        preset = VoicePreset(name="bad_voice", model="-1")
        with pytest.raises(ValueError, match="voice_id"):
            await engine.synthesize("Hello", preset)

    @pytest.mark.asyncio
    async def test_non_numeric_voice_id_raises_voice_preset_error(self):
        """Non-numeric model string that isn't a valid voice name should raise."""
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        preset = VoicePreset(name="bad_voice", model="not_a_number")
        with pytest.raises(VoicePresetError, match="not_a_number"):
            await engine.synthesize("Hello", preset)

    @pytest.mark.asyncio
    async def test_whitespace_only_text_returns_empty(self):
        """Whitespace-only text normalizes to empty, returns empty segment."""
        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        preset = VoicePreset(name="narrator")
        result = await engine.synthesize("   \n\t  ", preset)
        assert result.data == b""


# ---------------------------------------------------------------------------
# 7. Text normalization (AC7)
# ---------------------------------------------------------------------------


class TestKokoroTextNormalization:
    """Text normalization preserves Kokoro's prosody-relevant punctuation."""

    def test_normalize_strips_whitespace(self):
        engine = KokoroEngine()
        assert engine._normalize_text("  hello world  ") == "hello world"

    def test_normalize_collapses_whitespace(self):
        engine = KokoroEngine()
        assert engine._normalize_text("hello   world") == "hello world"

    def test_normalize_handles_newlines(self):
        engine = KokoroEngine()
        result = engine._normalize_text("hello\nworld")
        assert "\n" not in result

    def test_normalize_empty_string(self):
        engine = KokoroEngine()
        assert engine._normalize_text("") == ""

    def test_normalize_preserves_punctuation(self):
        """Kokoro uses punctuation for prosody — must be preserved."""
        engine = KokoroEngine()
        text = "Hello, world! How are you? Well... I'm fine."
        assert engine._normalize_text(text) == text

    def test_normalize_preserves_ellipsis(self):
        """Ellipsis conveys dramatic pause — important for Kokoro prosody."""
        engine = KokoroEngine()
        text = "And then... silence."
        assert "..." in engine._normalize_text(text)

    def test_normalize_preserves_em_dash(self):
        """Em-dash indicates interrupted speech — preserve for prosody."""
        engine = KokoroEngine()
        text = "I was just\u2014never mind."
        assert "\u2014" in engine._normalize_text(text)


# ---------------------------------------------------------------------------
# 8. Pipeline integration (AC5)
# ---------------------------------------------------------------------------


class TestKokoroPipelineIntegration:
    """KokoroEngine works with the existing SynthesisStream."""

    @pytest.mark.asyncio
    async def test_kokoro_works_with_synthesis_stream(self):
        from sidequest.voice.stream import SynthesisStream

        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()

        stream = SynthesisStream(engine)
        preset = VoicePreset(name="narrator")
        pairs = [
            ("The night grows dark.", preset),
            ("A wolf howls in the distance.", preset),
        ]

        results = []
        with patch.object(engine, "_synthesize_raw", return_value=_pcm_bytes(1000)):
            async for text, audio, p in stream.synthesize(pairs):
                results.append((text, audio, p))

        assert len(results) == 2
        assert results[0][0] == "The night grows dark."
        assert results[1][0] == "A wolf howls in the distance."

    @pytest.mark.asyncio
    async def test_kokoro_synthesis_stream_returns_audio_segments(self):
        from sidequest.voice.stream import SynthesisStream

        engine = KokoroEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()

        stream = SynthesisStream(engine)
        preset = VoicePreset(name="narrator")
        pairs = [("Hello.", preset)]

        with patch.object(engine, "_synthesize_raw", return_value=_pcm_bytes(500)):
            async for text, audio, p in stream.synthesize(pairs):
                assert isinstance(audio, AudioSegment)
                assert len(audio.data) > 0
                assert audio.sample_rate == 24000


# ---------------------------------------------------------------------------
# 9. Constructor parameters
# ---------------------------------------------------------------------------


class TestKokoroConstructor:
    """Constructor accepts Kokoro-specific parameters."""

    def test_default_language_is_en(self):
        engine = KokoroEngine()
        assert engine.lang == "en"

    def test_custom_language(self):
        engine = KokoroEngine(lang="ja")
        assert engine.lang == "ja"

    def test_custom_speed(self):
        engine = KokoroEngine(speed=1.5)
        assert engine.speed == 1.5

    def test_default_speed_is_1(self):
        engine = KokoroEngine()
        assert engine.speed == 1.0

    def test_accepts_model_path(self):
        """KokoroEngine can be initialized with an explicit model name/path."""
        engine = KokoroEngine(model="kokoro-v0.19")
        assert engine.default_model == "kokoro-v0.19"

    def test_default_model(self):
        engine = KokoroEngine()
        assert engine.default_model is not None
        assert isinstance(engine.default_model, str)
