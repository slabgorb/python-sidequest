"""Tests for Post-processing Effects Chain.

Story 6-4: Post-processing effects chain — Pedalboard presets per character
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: PedalboardEffectsChain wrapper around Pedalboard's Board API
  AC2: Character effects presets — load from genre pack YAML, preset mapping
  AC3: Effects integration — pipeline from SynthesisEngine through effects chain

IMPORTANT: Pedalboard is an external dependency that won't be installed.
All tests mock the pedalboard library and focus on wrapper API, preset
management, and integration logic.
"""

from unittest.mock import MagicMock, patch
import sys

import numpy as np
import pytest


# ---------------------------------------------------------------------------
# Mock pedalboard before any imports that depend on it
# ---------------------------------------------------------------------------

_mock_pedalboard = MagicMock()
_mock_pedalboard.Reverb = MagicMock
_mock_pedalboard.Compressor = MagicMock
_mock_pedalboard.HighpassFilter = MagicMock
_mock_pedalboard.LowpassFilter = MagicMock
_mock_pedalboard.Gain = MagicMock
_mock_pedalboard.Board = MagicMock


@pytest.fixture(autouse=True)
def mock_pedalboard():
    """Inject a mock pedalboard module for all tests.

    Forces reimport of sidequest.voice.effects so it picks up the mock,
    even when running in a full test suite where the module may have been
    previously imported with a different (or real) pedalboard.
    """
    import importlib
    with patch.dict(sys.modules, {"pedalboard": _mock_pedalboard}):
        # Remove cached module so reimport picks up the mock
        sys.modules.pop("sidequest.voice.effects", None)
        yield _mock_pedalboard
        # Clean up so other tests reimport fresh
        sys.modules.pop("sidequest.voice.effects", None)


# ---------------------------------------------------------------------------
# AC1: PedalboardEffectsChain Wrapper
# ---------------------------------------------------------------------------


class TestPedalboardEffectsChainInit:
    """AC1: Initialize a Board with a list of Effect objects."""

    def test_import_effects_chain(self):
        """The PedalboardEffectsChain class is importable."""
        from sidequest.voice.effects import PedalboardEffectsChain

        assert PedalboardEffectsChain is not None

    def test_init_with_empty_effects(self):
        """Chain can be created with no effects."""
        from sidequest.voice.effects import PedalboardEffectsChain

        chain = PedalboardEffectsChain(effects=[])
        assert chain.effects == []

    def test_init_with_effects_list(self):
        """Chain accepts a list of effect instances."""
        from sidequest.voice.effects import PedalboardEffectsChain

        reverb = MagicMock(name="reverb_effect")
        compressor = MagicMock(name="compressor_effect")
        chain = PedalboardEffectsChain(effects=[reverb, compressor])
        assert len(chain.effects) == 2

    def test_init_creates_board(self):
        """Initializing a chain creates an underlying pedalboard Board."""
        from sidequest.voice.effects import PedalboardEffectsChain

        chain = PedalboardEffectsChain(effects=[MagicMock()])
        assert chain.board is not None


class TestPedalboardEffectsChainProcess:
    """AC1: Process audio (numpy arrays) through the effect chain."""

    def test_process_returns_numpy_array(self):
        """Processing audio returns a numpy array."""
        from sidequest.voice.effects import PedalboardEffectsChain

        chain = PedalboardEffectsChain(effects=[])
        audio = np.zeros((1, 16000), dtype=np.float32)
        result = chain.process(audio, sample_rate=16000)
        assert isinstance(result, np.ndarray)

    def test_process_preserves_shape_mono(self):
        """Mono audio shape is preserved after processing."""
        from sidequest.voice.effects import PedalboardEffectsChain

        chain = PedalboardEffectsChain(effects=[])
        audio = np.zeros((1, 16000), dtype=np.float32)
        result = chain.process(audio, sample_rate=16000)
        assert result.shape == audio.shape

    def test_process_preserves_shape_stereo(self):
        """Stereo audio shape is preserved after processing."""
        from sidequest.voice.effects import PedalboardEffectsChain

        chain = PedalboardEffectsChain(effects=[])
        audio = np.zeros((2, 16000), dtype=np.float32)
        result = chain.process(audio, sample_rate=16000)
        assert result.shape == audio.shape

    def test_process_accepts_different_sample_rates(self):
        """Processing works with various sample rates."""
        from sidequest.voice.effects import PedalboardEffectsChain

        chain = PedalboardEffectsChain(effects=[])
        for sr in [8000, 16000, 22050, 44100, 48000]:
            audio = np.zeros((1, sr), dtype=np.float32)
            result = chain.process(audio, sample_rate=sr)
            assert result is not None

    def test_process_calls_board(self):
        """Processing routes audio through the pedalboard Board."""
        from sidequest.voice.effects import PedalboardEffectsChain

        mock_effect = MagicMock()
        chain = PedalboardEffectsChain(effects=[mock_effect])
        audio = np.zeros((1, 16000), dtype=np.float32)
        chain.process(audio, sample_rate=16000)
        # The board's __call__ or process method should have been invoked
        assert chain.board.called or chain.board.process.called


class TestPedalboardEffectsChainSerialization:
    """AC1: Serialize/deserialize effect chains to/from dicts."""

    def test_to_dict_returns_dict(self):
        """to_dict produces a dictionary representation."""
        from sidequest.voice.effects import PedalboardEffectsChain

        chain = PedalboardEffectsChain(effects=[])
        result = chain.to_dict()
        assert isinstance(result, dict)

    def test_to_dict_contains_effects_key(self):
        """Serialized dict has an 'effects' key."""
        from sidequest.voice.effects import PedalboardEffectsChain

        chain = PedalboardEffectsChain(effects=[])
        result = chain.to_dict()
        assert "effects" in result

    def test_from_dict_creates_chain(self):
        """from_dict class method reconstructs a chain from a dict."""
        from sidequest.voice.effects import PedalboardEffectsChain

        config = {
            "effects": [
                {"type": "reverb", "params": {"room_size": 0.5}},
                {"type": "compressor", "params": {"threshold_db": -20}},
            ]
        }
        chain = PedalboardEffectsChain.from_dict(config)
        assert isinstance(chain, PedalboardEffectsChain)
        assert len(chain.effects) == 2

    def test_round_trip_serialization(self):
        """to_dict → from_dict produces equivalent chain."""
        from sidequest.voice.effects import PedalboardEffectsChain

        config = {
            "effects": [
                {"type": "reverb", "params": {"room_size": 0.3}},
            ]
        }
        chain1 = PedalboardEffectsChain.from_dict(config)
        exported = chain1.to_dict()
        chain2 = PedalboardEffectsChain.from_dict(exported)
        assert chain2.to_dict() == exported

    def test_from_dict_unknown_effect_raises(self):
        """from_dict raises ValueError for unknown effect types."""
        from sidequest.voice.effects import PedalboardEffectsChain

        config = {
            "effects": [
                {"type": "nonexistent_effect", "params": {}},
            ]
        }
        with pytest.raises(ValueError, match="nonexistent_effect"):
            PedalboardEffectsChain.from_dict(config)


class TestPedalboardEffectsChainAudioFormats:
    """AC1: Handle different audio formats (mono, stereo, sample rates)."""

    def test_mono_1d_array_accepted(self):
        """1D numpy array is treated as mono audio."""
        from sidequest.voice.effects import PedalboardEffectsChain

        chain = PedalboardEffectsChain(effects=[])
        audio = np.zeros(16000, dtype=np.float32)
        result = chain.process(audio, sample_rate=16000)
        assert result is not None

    def test_stereo_2d_array_accepted(self):
        """2D numpy array with 2 channels is treated as stereo."""
        from sidequest.voice.effects import PedalboardEffectsChain

        chain = PedalboardEffectsChain(effects=[])
        audio = np.zeros((2, 16000), dtype=np.float32)
        result = chain.process(audio, sample_rate=16000)
        assert result.shape[0] == 2

    def test_float32_dtype_preserved(self):
        """Output dtype matches float32 input."""
        from sidequest.voice.effects import PedalboardEffectsChain

        chain = PedalboardEffectsChain(effects=[])
        audio = np.zeros((1, 16000), dtype=np.float32)
        result = chain.process(audio, sample_rate=16000)
        assert result.dtype == np.float32


# ---------------------------------------------------------------------------
# AC2: Character Effects Presets
# ---------------------------------------------------------------------------


class TestBuiltInPresets:
    """AC2: Built-in presets (dry, bright, dark, intimate)."""

    def test_import_preset_library(self):
        """EffectsPresetLibrary is importable."""
        from sidequest.voice.presets import EffectsPresetLibrary

        assert EffectsPresetLibrary is not None

    def test_builtin_dry_preset(self):
        """'dry' preset exists and has no effects."""
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        preset = lib.get_preset("dry")
        assert preset is not None
        assert preset["effects"] == []

    def test_builtin_bright_preset(self):
        """'bright' preset exists with EQ boost."""
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        preset = lib.get_preset("bright")
        assert preset is not None
        assert len(preset["effects"]) > 0

    def test_builtin_dark_preset(self):
        """'dark' preset exists with low-pass filter."""
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        preset = lib.get_preset("dark")
        assert preset is not None
        assert len(preset["effects"]) > 0

    def test_builtin_intimate_preset(self):
        """'intimate' preset exists with compression and reverb."""
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        preset = lib.get_preset("intimate")
        assert preset is not None
        assert len(preset["effects"]) > 0

    def test_list_builtin_presets(self):
        """All four built-in presets are listed."""
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        names = lib.list_presets()
        for name in ["dry", "bright", "dark", "intimate"]:
            assert name in names

    def test_unknown_preset_raises(self):
        """Getting a nonexistent preset raises KeyError."""
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        with pytest.raises(KeyError):
            lib.get_preset("nonexistent_preset")


class TestPresetFromGenrePack:
    """AC2: Load preset configurations from genre pack data (YAML)."""

    def test_load_presets_from_yaml_dict(self):
        """Presets can be loaded from a YAML-style dict."""
        from sidequest.voice.presets import EffectsPresetLibrary

        yaml_data = {
            "narrator": {
                "effects": [
                    {"type": "reverb", "params": {"room_size": 0.4}},
                ]
            },
            "villain": {
                "effects": [
                    {"type": "lowpass_filter", "params": {"cutoff_hz": 3000}},
                    {"type": "reverb", "params": {"room_size": 0.7}},
                ]
            },
        }
        lib = EffectsPresetLibrary()
        lib.load_from_dict(yaml_data)
        assert lib.get_preset("narrator") is not None
        assert lib.get_preset("villain") is not None

    def test_loaded_presets_override_builtins(self):
        """Genre-pack presets with the same name override built-ins."""
        from sidequest.voice.presets import EffectsPresetLibrary

        yaml_data = {
            "dry": {
                "effects": [
                    {"type": "gain", "params": {"gain_db": -3}},
                ]
            },
        }
        lib = EffectsPresetLibrary()
        lib.load_from_dict(yaml_data)
        preset = lib.get_preset("dry")
        assert len(preset["effects"]) == 1  # overridden, not empty


class TestCharacterPresetMapping:
    """AC2: Map characters to effect presets."""

    def test_import_character_effects_router(self):
        """CharacterEffectsRouter is importable."""
        from sidequest.voice.presets import CharacterEffectsRouter

        assert CharacterEffectsRouter is not None

    def test_default_narrator_preset(self):
        """Characters without explicit mapping get the narrator preset."""
        from sidequest.voice.presets import CharacterEffectsRouter, EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        router = CharacterEffectsRouter(library=lib, default_preset="dry")
        preset = router.get_preset_for_character("unknown_npc")
        assert preset is not None

    def test_explicit_character_mapping(self):
        """Characters can be mapped to specific presets."""
        from sidequest.voice.presets import CharacterEffectsRouter, EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        router = CharacterEffectsRouter(library=lib, default_preset="dry")
        router.map_character("dark_lord", "dark")
        preset = router.get_preset_for_character("dark_lord")
        assert preset == lib.get_preset("dark")

    def test_map_character_to_nonexistent_preset_raises(self):
        """Mapping to a nonexistent preset raises KeyError."""
        from sidequest.voice.presets import CharacterEffectsRouter, EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        router = CharacterEffectsRouter(library=lib, default_preset="dry")
        with pytest.raises(KeyError):
            router.map_character("npc", "nonexistent_preset")


class TestPresetComposition:
    """AC2: Support preset composition (base preset + character-specific layers)."""

    def test_compose_presets(self):
        """Composing two presets merges their effects lists."""
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        lib.load_from_dict(
            {
                "base_reverb": {
                    "effects": [{"type": "reverb", "params": {"room_size": 0.3}}]
                },
                "extra_compression": {
                    "effects": [{"type": "compressor", "params": {"threshold_db": -15}}]
                },
            }
        )
        composed = lib.compose_presets(["base_reverb", "extra_compression"])
        assert len(composed["effects"]) == 2

    def test_compose_empty_list_returns_dry(self):
        """Composing an empty list returns a dry (no-effect) preset."""
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        composed = lib.compose_presets([])
        assert composed["effects"] == []

    def test_compose_single_preset(self):
        """Composing a single preset returns it unchanged."""
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        composed = lib.compose_presets(["bright"])
        assert composed == lib.get_preset("bright")


# ---------------------------------------------------------------------------
# AC3: Effects Integration
# ---------------------------------------------------------------------------


class TestEffectsProcessor:
    """AC3: Pipeline integration — process audio through character effects."""

    def test_import_effects_processor(self):
        """EffectsProcessor is importable."""
        from sidequest.voice.effects import EffectsProcessor

        assert EffectsProcessor is not None

    def test_process_audio_segment(self):
        """Process a raw audio numpy array through character effects."""
        from sidequest.voice.effects import EffectsProcessor
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        processor = EffectsProcessor(preset_library=lib)
        audio = np.zeros((1, 16000), dtype=np.float32)
        result = processor.process(
            audio=audio,
            sample_rate=16000,
            character_id="narrator",
            preset_name="dry",
        )
        assert isinstance(result, np.ndarray)

    def test_process_routes_through_character_preset(self):
        """Processor uses the character's mapped preset."""
        from sidequest.voice.effects import EffectsProcessor
        from sidequest.voice.presets import (
            CharacterEffectsRouter,
            EffectsPresetLibrary,
        )

        lib = EffectsPresetLibrary()
        router = CharacterEffectsRouter(library=lib, default_preset="dry")
        router.map_character("villain", "dark")
        processor = EffectsProcessor(preset_library=lib, router=router)

        audio = np.zeros((1, 16000), dtype=np.float32)
        result = processor.process(
            audio=audio,
            sample_rate=16000,
            character_id="villain",
        )
        assert isinstance(result, np.ndarray)

    def test_dry_run_bypass(self):
        """Dry-run mode returns unprocessed audio."""
        from sidequest.voice.effects import EffectsProcessor
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        processor = EffectsProcessor(preset_library=lib)
        audio = np.random.randn(1, 16000).astype(np.float32)
        result = processor.process(
            audio=audio,
            sample_rate=16000,
            character_id="narrator",
            preset_name="bright",
            dry_run=True,
        )
        np.testing.assert_array_equal(result, audio)

    def test_process_without_character_uses_default(self):
        """When no character_id is given, uses default preset."""
        from sidequest.voice.effects import EffectsProcessor
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        processor = EffectsProcessor(preset_library=lib, default_preset="dry")
        audio = np.zeros((1, 16000), dtype=np.float32)
        result = processor.process(audio=audio, sample_rate=16000)
        assert isinstance(result, np.ndarray)

    def test_process_returns_same_sample_rate(self):
        """Output audio has same length as input (no resampling)."""
        from sidequest.voice.effects import EffectsProcessor
        from sidequest.voice.presets import EffectsPresetLibrary

        lib = EffectsPresetLibrary()
        processor = EffectsProcessor(preset_library=lib, default_preset="dry")
        audio = np.zeros((1, 22050), dtype=np.float32)
        result = processor.process(audio=audio, sample_rate=22050)
        assert result.shape == audio.shape
