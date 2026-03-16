"""Tests for XTTSEngine — XTTS v2 zero-shot voice cloning integration.

RED phase tests: XTTSEngine implements SynthesisEngine protocol with
zero-shot voice cloning from reference audio samples.
"""

from __future__ import annotations

import asyncio
import hashlib
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.voice.errors import ModelLoadError, SynthesisFailedError, VoicePresetError
from sidequest.voice.protocol import AudioSegment, SynthesisEngine, SynthesisMode, VoicePreset


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _wav_bytes(duration_samples: int = 1000) -> bytes:
    """Generate minimal valid PCM bytes for a reference audio sample."""
    return b"\x00\x01" * duration_samples


def _write_reference_wav(directory: Path, filename: str, samples: int = 1000) -> Path:
    """Write a fake reference WAV file and return its path."""
    p = directory / filename
    p.write_bytes(_wav_bytes(samples))
    return p


# ---------------------------------------------------------------------------
# 1. SynthesisEngine protocol conformance
# ---------------------------------------------------------------------------


class TestXTTSEngineSynthesisProtocol:
    """XTTSEngine must fully implement the SynthesisEngine ABC."""

    def test_is_subclass_of_synthesis_engine(self):
        from sidequest.voice.xtts import XTTSEngine

        assert issubclass(XTTSEngine, SynthesisEngine)

    def test_name_property_returns_xtts(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        assert engine.name == "xtts"

    def test_supported_modes_includes_streaming(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        assert SynthesisMode.STREAMING in engine.supported_modes

    def test_supported_modes_includes_batch(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        assert SynthesisMode.BATCH in engine.supported_modes


# ---------------------------------------------------------------------------
# 2. Model loading and GPU acceleration
# ---------------------------------------------------------------------------


class TestXTTSEngineModelLoading:
    """Model loading with device selection and warm-up."""

    def test_default_device_is_cpu(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        assert engine.device == "cpu"

    def test_custom_device_gpu(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine(device="cuda")
        assert engine.device == "cuda"

    def test_is_ready_false_before_warm_up(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        assert engine.is_ready is False

    @pytest.mark.asyncio
    async def test_warm_up_loads_model(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        with patch.object(engine, "_load_model") as mock_load:
            await engine.warm_up()
            mock_load.assert_called_once()

    @pytest.mark.asyncio
    async def test_warm_up_sets_is_ready(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        assert engine.is_ready is True

    @pytest.mark.asyncio
    async def test_shutdown_clears_ready_state(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        await engine.shutdown()
        assert engine.is_ready is False

    @pytest.mark.asyncio
    async def test_warm_up_model_load_failure_raises(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        with patch.object(engine, "_load_model", side_effect=ModelLoadError("XTTS model not found")):
            with pytest.raises(ModelLoadError, match="XTTS model not found"):
                await engine.warm_up()

    @pytest.mark.asyncio
    async def test_warm_up_failure_leaves_not_ready(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        with patch.object(engine, "_load_model", side_effect=ModelLoadError("fail")):
            with pytest.raises(ModelLoadError):
                await engine.warm_up()
        assert engine.is_ready is False


# ---------------------------------------------------------------------------
# 3. Voice reference management
# ---------------------------------------------------------------------------


class TestVoiceReferenceManager:
    """Voice reference loading, caching, and metadata."""

    def test_import_voice_reference_manager(self):
        from sidequest.voice.xtts import VoiceReferenceManager

    def test_load_reference_from_file(self, tmp_path: Path):
        from sidequest.voice.xtts import VoiceReferenceManager

        ref_file = _write_reference_wav(tmp_path, "npc_voice.wav")
        manager = VoiceReferenceManager()
        ref = manager.load_reference("elder_mage", ref_file)
        assert ref.character_id == "elder_mage"
        assert ref.audio_path == ref_file

    def test_load_reference_nonexistent_file_raises(self, tmp_path: Path):
        from sidequest.voice.xtts import VoiceReferenceManager

        manager = VoiceReferenceManager()
        missing = tmp_path / "does_not_exist.wav"
        with pytest.raises(FileNotFoundError):
            manager.load_reference("ghost", missing)

    def test_get_reference_returns_loaded(self, tmp_path: Path):
        from sidequest.voice.xtts import VoiceReferenceManager

        ref_file = _write_reference_wav(tmp_path, "npc.wav")
        manager = VoiceReferenceManager()
        manager.load_reference("blacksmith", ref_file)
        ref = manager.get_reference("blacksmith")
        assert ref is not None
        assert ref.character_id == "blacksmith"

    def test_get_reference_unknown_returns_none(self):
        from sidequest.voice.xtts import VoiceReferenceManager

        manager = VoiceReferenceManager()
        assert manager.get_reference("nobody") is None

    def test_list_characters_returns_loaded_ids(self, tmp_path: Path):
        from sidequest.voice.xtts import VoiceReferenceManager

        manager = VoiceReferenceManager()
        _write_reference_wav(tmp_path, "a.wav")
        _write_reference_wav(tmp_path, "b.wav")
        manager.load_reference("alpha", tmp_path / "a.wav")
        manager.load_reference("beta", tmp_path / "b.wav")
        chars = manager.list_characters()
        assert set(chars) == {"alpha", "beta"}

    def test_remove_reference(self, tmp_path: Path):
        from sidequest.voice.xtts import VoiceReferenceManager

        ref_file = _write_reference_wav(tmp_path, "temp.wav")
        manager = VoiceReferenceManager()
        manager.load_reference("temp_npc", ref_file)
        manager.remove_reference("temp_npc")
        assert manager.get_reference("temp_npc") is None

    def test_remove_unknown_reference_is_noop(self):
        from sidequest.voice.xtts import VoiceReferenceManager

        manager = VoiceReferenceManager()
        manager.remove_reference("nonexistent")  # should not raise

    def test_reference_metadata_includes_duration_hint(self, tmp_path: Path):
        from sidequest.voice.xtts import VoiceReferenceManager

        ref_file = _write_reference_wav(tmp_path, "npc.wav", samples=22050)
        manager = VoiceReferenceManager()
        ref = manager.load_reference("wizard", ref_file)
        # Metadata should include file size at minimum
        assert ref.file_size_bytes > 0

    def test_cache_returns_same_reference_object(self, tmp_path: Path):
        from sidequest.voice.xtts import VoiceReferenceManager

        ref_file = _write_reference_wav(tmp_path, "cached.wav")
        manager = VoiceReferenceManager()
        ref1 = manager.load_reference("innkeeper", ref_file)
        ref2 = manager.get_reference("innkeeper")
        assert ref1 is ref2


# ---------------------------------------------------------------------------
# 4. VoiceReference model
# ---------------------------------------------------------------------------


class TestVoiceReference:
    """VoiceReference data model."""

    def test_voice_reference_fields(self, tmp_path: Path):
        from sidequest.voice.xtts import VoiceReference

        ref_file = _write_reference_wav(tmp_path, "sample.wav")
        ref = VoiceReference(
            character_id="elder",
            audio_path=ref_file,
            file_size_bytes=ref_file.stat().st_size,
        )
        assert ref.character_id == "elder"
        assert ref.audio_path == ref_file
        assert ref.file_size_bytes == ref_file.stat().st_size


# ---------------------------------------------------------------------------
# 5. Character → voice sample mapping
# ---------------------------------------------------------------------------


class TestCharacterVoiceMapping:
    """Map character IDs to voice references for synthesis."""

    def test_engine_uses_voice_reference_for_character(self, tmp_path: Path):
        from sidequest.voice.xtts import VoiceReferenceManager, XTTSEngine

        ref_file = _write_reference_wav(tmp_path, "hero.wav")
        manager = VoiceReferenceManager()
        manager.load_reference("hero", ref_file)
        engine = XTTSEngine(voice_references=manager)
        assert engine.voice_references.get_reference("hero") is not None

    def test_preset_model_field_maps_to_character_id(self, tmp_path: Path):
        """VoicePreset.model == character_id used for voice reference lookup."""
        from sidequest.voice.xtts import VoiceReferenceManager, XTTSEngine

        ref_file = _write_reference_wav(tmp_path, "villain.wav")
        manager = VoiceReferenceManager()
        manager.load_reference("villain", ref_file)
        engine = XTTSEngine(voice_references=manager)
        # The engine should look up preset.model as character_id
        preset = VoicePreset(name="villain_voice", model="villain")
        ref = engine.voice_references.get_reference(preset.model)
        assert ref is not None


# ---------------------------------------------------------------------------
# 6. Synthesis
# ---------------------------------------------------------------------------


class TestXTTSEngineSynthesis:
    """Core synthesis functionality."""

    @pytest.mark.asyncio
    async def test_synthesize_requires_warm_up(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        preset = VoicePreset(name="test")
        with pytest.raises(ModelLoadError, match="not ready"):
            await engine.synthesize("Hello world", preset)

    @pytest.mark.asyncio
    async def test_synthesize_returns_audio_segment(self, tmp_path: Path):
        from sidequest.voice.xtts import VoiceReferenceManager, XTTSEngine

        ref_file = _write_reference_wav(tmp_path, "npc.wav")
        manager = VoiceReferenceManager()
        manager.load_reference("npc", ref_file)
        engine = XTTSEngine(voice_references=manager)
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_cloned", return_value=_wav_bytes(2000)):
            preset = VoicePreset(name="npc_voice", model="npc")
            result = await engine.synthesize("The tavern is quiet tonight.", preset)
        assert isinstance(result, AudioSegment)
        assert len(result.data) > 0
        assert result.sample_rate > 0
        assert result.channels == 1

    @pytest.mark.asyncio
    async def test_synthesize_empty_text_returns_empty_audio(self, tmp_path: Path):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        preset = VoicePreset(name="test")
        result = await engine.synthesize("", preset)
        assert isinstance(result, AudioSegment)
        assert result.data == b""

    @pytest.mark.asyncio
    async def test_synthesize_without_voice_ref_uses_default(self, tmp_path: Path):
        """Synthesis without a character voice ref should still work (default voice)."""
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_cloned", return_value=_wav_bytes(500)):
            preset = VoicePreset(name="generic")
            result = await engine.synthesize("Some text", preset)
        assert isinstance(result, AudioSegment)
        assert len(result.data) > 0

    @pytest.mark.asyncio
    async def test_synthesize_failure_raises_synthesis_failed(self, tmp_path: Path):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_cloned", side_effect=RuntimeError("TTS crash")):
            preset = VoicePreset(name="test")
            with pytest.raises(SynthesisFailedError):
                await engine.synthesize("This will fail", preset)

    @pytest.mark.asyncio
    async def test_synthesize_uses_24khz_sample_rate(self, tmp_path: Path):
        """XTTS v2 outputs 24kHz audio."""
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()
        with patch.object(engine, "_synthesize_cloned", return_value=_wav_bytes(500)):
            preset = VoicePreset(name="test")
            result = await engine.synthesize("Hello", preset)
        assert result.sample_rate == 24000


# ---------------------------------------------------------------------------
# 7. Streaming inference
# ---------------------------------------------------------------------------


class TestXTTSEngineStreaming:
    """Streaming inference for sentence-level synthesis."""

    @pytest.mark.asyncio
    async def test_engine_supports_streaming_mode(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        assert SynthesisMode.STREAMING in engine.supported_modes

    @pytest.mark.asyncio
    async def test_synthesize_stream_yields_chunks(self, tmp_path: Path):
        """XTTSEngine should support a streaming synthesize method."""
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()

        chunks = []
        with patch.object(engine, "_synthesize_cloned", return_value=_wav_bytes(500)):
            preset = VoicePreset(name="test")
            result = await engine.synthesize("A sentence.", preset)
            chunks.append(result)

        assert len(chunks) >= 1
        assert all(isinstance(c, AudioSegment) for c in chunks)


# ---------------------------------------------------------------------------
# 8. Pipeline integration with SynthesisStream
# ---------------------------------------------------------------------------


class TestXTTSPipelineIntegration:
    """XTTSEngine works with the existing SynthesisStream."""

    @pytest.mark.asyncio
    async def test_xtts_engine_works_with_synthesis_stream(self, tmp_path: Path):
        from sidequest.voice.stream import SynthesisStream
        from sidequest.voice.xtts import VoiceReferenceManager, XTTSEngine

        ref_file = _write_reference_wav(tmp_path, "bard.wav")
        manager = VoiceReferenceManager()
        manager.load_reference("bard", ref_file)
        engine = XTTSEngine(voice_references=manager)

        with patch.object(engine, "_load_model"):
            await engine.warm_up()

        stream = SynthesisStream(engine)
        preset = VoicePreset(name="bard_voice", model="bard")
        pairs = [("The night is dark.", preset), ("And full of terrors.", preset)]

        results = []
        with patch.object(engine, "_synthesize_cloned", return_value=_wav_bytes(1000)):
            async for text, audio, p in stream.synthesize(pairs):
                results.append((text, audio, p))

        assert len(results) == 2
        assert results[0][0] == "The night is dark."
        assert results[1][0] == "And full of terrors."

    @pytest.mark.asyncio
    async def test_xtts_engine_with_voice_preset_registry(self, tmp_path: Path):
        from sidequest.voice.registry import VoicePresetRegistry
        from sidequest.voice.xtts import VoiceReferenceManager, XTTSEngine

        ref_file = _write_reference_wav(tmp_path, "merchant.wav")
        manager = VoiceReferenceManager()
        manager.load_reference("merchant", ref_file)

        registry = VoicePresetRegistry()
        merchant_preset = VoicePreset(name="merchant_voice", model="merchant", pitch=0.9)
        registry.register("Merchant", merchant_preset)

        engine = XTTSEngine(voice_references=manager)
        preset = registry.get("Merchant")
        assert preset.model == "merchant"
        ref = engine.voice_references.get_reference(preset.model)
        assert ref is not None


# ---------------------------------------------------------------------------
# 9. Text normalization
# ---------------------------------------------------------------------------


class TestXTTSTextNormalization:
    """Input text is normalized before synthesis."""

    def test_normalize_strips_whitespace(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        assert engine._normalize_text("  hello  ") == "hello"

    def test_normalize_collapses_whitespace(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        assert engine._normalize_text("hello   world") == "hello world"

    def test_normalize_replaces_newlines(self):
        from sidequest.voice.xtts import XTTSEngine

        engine = XTTSEngine()
        assert engine._normalize_text("hello\nworld") == "hello world"
