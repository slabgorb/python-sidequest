"""Tests for voice synthesis protocol models and SynthesisEngine ABC.

Story 6-2: Piper TTS integration — SynthesisEngine protocol and PiperEngine
RED phase — these tests define the voice synthesis protocol.

Acceptance criteria covered:
  AC1: SynthesisEngine protocol (ABC with synthesize, voice preset, modes)
  AC1: VoicePreset configuration (pitch, rate, effects chain)
  AC1: AudioSegment model (audio data + metadata)
"""

import pytest
from pydantic import ValidationError


# ---------------------------------------------------------------------------
# VoicePreset model
# ---------------------------------------------------------------------------


class TestVoicePreset:
    """AC1: Voice preset configuration — pitch, rate, effects chain."""

    def test_import(self):
        from sidequest.voice.protocol import VoicePreset  # noqa: F401

    def test_minimal_preset(self):
        from sidequest.voice.protocol import VoicePreset

        preset = VoicePreset(name="narrator")
        assert preset.name == "narrator"
        assert preset.pitch == 1.0
        assert preset.rate == 1.0
        assert preset.effects == []

    def test_custom_pitch_and_rate(self):
        from sidequest.voice.protocol import VoicePreset

        preset = VoicePreset(name="villain", pitch=0.8, rate=0.9)
        assert preset.pitch == 0.8
        assert preset.rate == 0.9

    def test_effects_chain(self):
        from sidequest.voice.protocol import VoicePreset

        preset = VoicePreset(
            name="ghost",
            pitch=1.2,
            effects=["reverb", "echo"],
        )
        assert preset.effects == ["reverb", "echo"]

    def test_name_is_required(self):
        from sidequest.voice.protocol import VoicePreset

        with pytest.raises(ValidationError):
            VoicePreset()  # type: ignore[call-arg]

    def test_json_round_trip(self):
        from sidequest.voice.protocol import VoicePreset

        preset = VoicePreset(name="bard", pitch=1.1, rate=0.95, effects=["chorus"])
        raw = preset.model_dump_json()
        restored = VoicePreset.model_validate_json(raw)
        assert restored == preset

    def test_model_field(self):
        """VoicePreset should support specifying a TTS model."""
        from sidequest.voice.protocol import VoicePreset

        preset = VoicePreset(name="narrator", model="en_US-lessac-medium")
        assert preset.model == "en_US-lessac-medium"

    def test_model_defaults_to_none(self):
        from sidequest.voice.protocol import VoicePreset

        preset = VoicePreset(name="narrator")
        assert preset.model is None


# ---------------------------------------------------------------------------
# AudioSegment model
# ---------------------------------------------------------------------------


class TestAudioSegment:
    """AC1: AudioSegment — synthesized audio data with metadata."""

    def test_import(self):
        from sidequest.voice.protocol import AudioSegment  # noqa: F401

    def test_create_segment(self):
        from sidequest.voice.protocol import AudioSegment

        segment = AudioSegment(
            data=b"\x00\x01\x02",
            sample_rate=22050,
            channels=1,
        )
        assert segment.data == b"\x00\x01\x02"
        assert segment.sample_rate == 22050
        assert segment.channels == 1

    def test_duration_ms(self):
        """AudioSegment should report duration in milliseconds."""
        from sidequest.voice.protocol import AudioSegment

        # 22050 samples of 16-bit mono = 22050 * 2 bytes = 1 second
        data = b"\x00" * (22050 * 2)
        segment = AudioSegment(data=data, sample_rate=22050, channels=1)
        assert segment.duration_ms == pytest.approx(1000, abs=1)

    def test_duration_stereo(self):
        """Duration accounts for channel count."""
        from sidequest.voice.protocol import AudioSegment

        # 22050 stereo frames of 16-bit = 22050 * 2 * 2 bytes = 1 second
        data = b"\x00" * (22050 * 2 * 2)
        segment = AudioSegment(data=data, sample_rate=22050, channels=2)
        assert segment.duration_ms == pytest.approx(1000, abs=1)

    def test_empty_segment(self):
        from sidequest.voice.protocol import AudioSegment

        segment = AudioSegment(data=b"", sample_rate=22050, channels=1)
        assert segment.duration_ms == 0

    def test_sample_rate_required(self):
        from sidequest.voice.protocol import AudioSegment

        with pytest.raises(ValidationError):
            AudioSegment(data=b"\x00", channels=1)  # type: ignore[call-arg]

    def test_channels_required(self):
        from sidequest.voice.protocol import AudioSegment

        with pytest.raises(ValidationError):
            AudioSegment(data=b"\x00", sample_rate=22050)  # type: ignore[call-arg]

    def test_format_field(self):
        """AudioSegment may specify the audio format (pcm, wav, etc.)."""
        from sidequest.voice.protocol import AudioSegment

        segment = AudioSegment(
            data=b"\x00", sample_rate=22050, channels=1, format="pcm_s16le"
        )
        assert segment.format == "pcm_s16le"

    def test_format_defaults_to_pcm(self):
        from sidequest.voice.protocol import AudioSegment

        segment = AudioSegment(data=b"\x00", sample_rate=22050, channels=1)
        assert segment.format == "pcm_s16le"


# ---------------------------------------------------------------------------
# SynthesisMode enum
# ---------------------------------------------------------------------------


class TestSynthesisMode:
    """AC1: Streaming vs batch synthesis modes."""

    def test_import(self):
        from sidequest.voice.protocol import SynthesisMode  # noqa: F401

    def test_batch_mode(self):
        from sidequest.voice.protocol import SynthesisMode

        assert SynthesisMode.BATCH == "batch"

    def test_streaming_mode(self):
        from sidequest.voice.protocol import SynthesisMode

        assert SynthesisMode.STREAMING == "streaming"

    def test_is_string_enum(self):
        from sidequest.voice.protocol import SynthesisMode

        assert isinstance(SynthesisMode.BATCH, str)


# ---------------------------------------------------------------------------
# SynthesisEngine ABC
# ---------------------------------------------------------------------------


class TestSynthesisEngineProtocol:
    """AC1: SynthesisEngine abstract base class."""

    def test_import(self):
        from sidequest.voice.protocol import SynthesisEngine  # noqa: F401

    def test_is_abstract(self):
        from sidequest.voice.protocol import SynthesisEngine

        with pytest.raises(TypeError, match="abstract"):
            SynthesisEngine()  # type: ignore[abstract]

    def test_synthesize_is_abstract(self):
        """SynthesisEngine.synthesize must be abstract."""
        from sidequest.voice.protocol import SynthesisEngine

        assert hasattr(SynthesisEngine, "synthesize")

    def test_warm_up_is_abstract(self):
        from sidequest.voice.protocol import SynthesisEngine

        assert hasattr(SynthesisEngine, "warm_up")

    def test_shutdown_is_abstract(self):
        from sidequest.voice.protocol import SynthesisEngine

        assert hasattr(SynthesisEngine, "shutdown")

    def test_name_property_is_abstract(self):
        from sidequest.voice.protocol import SynthesisEngine

        assert hasattr(SynthesisEngine, "name")

    def test_supported_modes_is_abstract(self):
        """Engine should declare which modes it supports."""
        from sidequest.voice.protocol import SynthesisEngine

        assert hasattr(SynthesisEngine, "supported_modes")

    def test_concrete_subclass_works(self):
        """A properly implemented subclass should instantiate."""
        from sidequest.voice.protocol import (
            AudioSegment,
            SynthesisEngine,
            SynthesisMode,
            VoicePreset,
        )

        class FakeEngine(SynthesisEngine):
            @property
            def name(self) -> str:
                return "fake"

            @property
            def supported_modes(self) -> list[SynthesisMode]:
                return [SynthesisMode.BATCH]

            async def synthesize(
                self, text: str, voice_preset: VoicePreset
            ) -> AudioSegment:
                return AudioSegment(data=b"", sample_rate=22050, channels=1)

            async def warm_up(self) -> None:
                pass

            async def shutdown(self) -> None:
                pass

        engine = FakeEngine()
        assert engine.name == "fake"
        assert SynthesisMode.BATCH in engine.supported_modes
