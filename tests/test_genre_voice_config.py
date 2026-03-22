"""Tests for genre pack voice configuration model.

Story 34-7: Genre pack voice config — YAML voice assignments per role
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: GenreVoiceConfig Pydantic model loadable from genre pack YAML
  AC2: Voice assignments per role: narrator, npc_default, combat
  AC3: Each assignment specifies engine (piper/kokoro) and voice_id/model
  AC4: Fallback defaults when genre pack has no voice config
  AC5: VoiceRouter reads the genre voice config to select voice per role
  AC6: Different genre packs can have different voice assignments
"""

import pytest
import yaml

from sidequest.voice.protocol import VoicePreset


# ---------------------------------------------------------------------------
# AC1: GenreVoiceConfig model exists and is loadable
# ---------------------------------------------------------------------------


class TestGenreVoiceConfigImport:
    """GenreVoiceConfig Pydantic model exists and is importable."""

    def test_model_importable(self):
        """GenreVoiceConfig can be imported."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        assert GenreVoiceConfig is not None

    def test_role_assignment_importable(self):
        """VoiceRoleAssignment can be imported."""
        from sidequest.voice.genre_config import VoiceRoleAssignment

        assert VoiceRoleAssignment is not None

    def test_model_is_pydantic(self):
        """GenreVoiceConfig is a Pydantic BaseModel."""
        from pydantic import BaseModel

        from sidequest.voice.genre_config import GenreVoiceConfig

        assert issubclass(GenreVoiceConfig, BaseModel)


class TestGenreVoiceConfigFromYAML:
    """GenreVoiceConfig can be constructed from YAML-style dicts."""

    def test_from_dict(self):
        """GenreVoiceConfig can be constructed from a dict."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        data = {
            "narrator": {
                "engine": "kokoro",
                "voice_id": 0,
                "model": "kokoro-v1_0",
                "pitch": 1.0,
                "rate": 0.95,
            },
            "npc_default": {
                "engine": "piper",
                "model": "en_US-lessac-medium",
            },
        }
        config = GenreVoiceConfig(**data)
        assert config.narrator.engine == "kokoro"

    def test_from_yaml_string(self):
        """GenreVoiceConfig loads from a YAML string (round-trip)."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        yaml_str = """
narrator:
  engine: kokoro
  voice_id: 0
  model: kokoro-v1_0
  pitch: 1.0
  rate: 0.95
npc_default:
  engine: piper
  model: en_US-lessac-medium
combat:
  engine: piper
  model: en_US-ryan-high
  pitch: 0.9
  rate: 1.1
"""
        data = yaml.safe_load(yaml_str)
        config = GenreVoiceConfig(**data)
        assert config.narrator.engine == "kokoro"
        assert config.combat.engine == "piper"


# ---------------------------------------------------------------------------
# AC2: Voice assignments per role
# ---------------------------------------------------------------------------


class TestRoleAssignments:
    """GenreVoiceConfig has assignments for narrator, npc_default, combat."""

    def test_has_narrator_role(self):
        """GenreVoiceConfig has a narrator field."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        config = GenreVoiceConfig(
            narrator={"engine": "kokoro", "voice_id": 0},
        )
        assert config.narrator is not None
        assert config.narrator.engine == "kokoro"

    def test_has_npc_default_role(self):
        """GenreVoiceConfig has an npc_default field."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        config = GenreVoiceConfig(
            npc_default={"engine": "piper", "model": "en_US-lessac-medium"},
        )
        assert config.npc_default is not None
        assert config.npc_default.engine == "piper"

    def test_has_combat_role(self):
        """GenreVoiceConfig has a combat field."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        config = GenreVoiceConfig(
            combat={"engine": "piper", "model": "en_US-ryan-high"},
        )
        assert config.combat is not None

    def test_all_roles_assignable(self):
        """All three roles can be set simultaneously."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        config = GenreVoiceConfig(
            narrator={"engine": "kokoro", "voice_id": 0},
            npc_default={"engine": "piper", "model": "en_US-lessac-medium"},
            combat={"engine": "piper", "model": "en_US-ryan-high"},
        )
        assert config.narrator.engine == "kokoro"
        assert config.npc_default.engine == "piper"
        assert config.combat.engine == "piper"


# ---------------------------------------------------------------------------
# AC3: Each assignment specifies engine and voice_id/model
# ---------------------------------------------------------------------------


class TestVoiceRoleAssignment:
    """VoiceRoleAssignment has engine, voice_id, model, pitch, rate."""

    def test_engine_field(self):
        """VoiceRoleAssignment has an engine field."""
        from sidequest.voice.genre_config import VoiceRoleAssignment

        assignment = VoiceRoleAssignment(engine="piper", model="en_US-lessac-high")
        assert assignment.engine == "piper"

    def test_kokoro_engine(self):
        """VoiceRoleAssignment accepts 'kokoro' engine."""
        from sidequest.voice.genre_config import VoiceRoleAssignment

        assignment = VoiceRoleAssignment(engine="kokoro", voice_id=5)
        assert assignment.engine == "kokoro"

    def test_voice_id_field(self):
        """VoiceRoleAssignment has an optional voice_id for Kokoro."""
        from sidequest.voice.genre_config import VoiceRoleAssignment

        assignment = VoiceRoleAssignment(engine="kokoro", voice_id=12)
        assert assignment.voice_id == 12

    def test_model_field(self):
        """VoiceRoleAssignment has an optional model for Piper."""
        from sidequest.voice.genre_config import VoiceRoleAssignment

        assignment = VoiceRoleAssignment(engine="piper", model="en_US-ryan-high")
        assert assignment.model == "en_US-ryan-high"

    def test_pitch_and_rate(self):
        """VoiceRoleAssignment supports pitch and rate."""
        from sidequest.voice.genre_config import VoiceRoleAssignment

        assignment = VoiceRoleAssignment(
            engine="piper", model="en_US-lessac-high", pitch=0.9, rate=1.1,
        )
        assert assignment.pitch == 0.9
        assert assignment.rate == 1.1

    def test_effects_list(self):
        """VoiceRoleAssignment supports an effects list."""
        from sidequest.voice.genre_config import VoiceRoleAssignment

        assignment = VoiceRoleAssignment(
            engine="piper",
            model="en_US-lessac-high",
            effects=["reverb", "compressor"],
        )
        assert assignment.effects == ["reverb", "compressor"]

    def test_to_voice_preset(self):
        """VoiceRoleAssignment converts to a VoicePreset."""
        from sidequest.voice.genre_config import VoiceRoleAssignment

        assignment = VoiceRoleAssignment(
            engine="piper",
            model="en_US-lessac-high",
            pitch=0.95,
            rate=1.0,
            effects=["reverb"],
        )
        preset = assignment.to_voice_preset(name="narrator")
        assert isinstance(preset, VoicePreset)
        assert preset.name == "narrator"
        assert preset.model == "en_US-lessac-high"
        assert preset.pitch == 0.95

    def test_invalid_engine_rejected(self):
        """Engine must be 'piper' or 'kokoro'."""
        from sidequest.voice.genre_config import VoiceRoleAssignment

        with pytest.raises(ValueError):
            VoiceRoleAssignment(engine="invalid_engine", model="foo")


# ---------------------------------------------------------------------------
# AC4: Fallback defaults when genre pack has no voice config
# ---------------------------------------------------------------------------


class TestFallbackDefaults:
    """GenreVoiceConfig has sensible defaults when fields are omitted."""

    def test_empty_config_valid(self):
        """GenreVoiceConfig() with no arguments produces valid defaults."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        config = GenreVoiceConfig()
        assert config.narrator is not None
        assert config.npc_default is not None

    def test_default_narrator_engine(self):
        """Default narrator uses piper engine."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        config = GenreVoiceConfig()
        assert config.narrator.engine == "piper"

    def test_default_npc_engine(self):
        """Default npc_default uses piper engine."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        config = GenreVoiceConfig()
        assert config.npc_default.engine == "piper"

    def test_default_combat_is_none_or_piper(self):
        """Default combat role is None or defaults to piper."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        config = GenreVoiceConfig()
        # Combat can be None (falls back to npc_default) or default piper
        if config.combat is not None:
            assert config.combat.engine == "piper"

    def test_partial_override(self):
        """Setting only narrator preserves defaults for other roles."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        config = GenreVoiceConfig(
            narrator={"engine": "kokoro", "voice_id": 0},
        )
        assert config.narrator.engine == "kokoro"
        assert config.npc_default is not None  # Still has a default


# ---------------------------------------------------------------------------
# AC5: VoiceRouter reads the genre voice config
# ---------------------------------------------------------------------------


class TestVoiceRouterIntegration:
    """VoicePresetRegistry can be built from GenreVoiceConfig."""

    def test_registry_from_genre_voice_config(self):
        """VoicePresetRegistry.from_voice_config() accepts GenreVoiceConfig."""
        from sidequest.voice.genre_config import GenreVoiceConfig
        from sidequest.voice.registry import VoicePresetRegistry

        config = GenreVoiceConfig(
            narrator={"engine": "kokoro", "voice_id": 0, "pitch": 1.0},
            npc_default={"engine": "piper", "model": "en_US-lessac-medium"},
        )
        registry = VoicePresetRegistry.from_voice_config(config)
        assert registry is not None

    def test_narrator_preset_from_config(self):
        """Registry narrator preset matches GenreVoiceConfig narrator."""
        from sidequest.voice.genre_config import GenreVoiceConfig
        from sidequest.voice.registry import VoicePresetRegistry

        config = GenreVoiceConfig(
            narrator={"engine": "kokoro", "voice_id": 3, "pitch": 0.95},
        )
        registry = VoicePresetRegistry.from_voice_config(config)
        preset = registry.get_narrator_preset()
        assert preset.pitch == 0.95
        assert preset.voice_id == 3

    def test_fallback_preset_from_npc_default(self):
        """Registry fallback preset uses npc_default from config."""
        from sidequest.voice.genre_config import GenreVoiceConfig
        from sidequest.voice.registry import VoicePresetRegistry

        config = GenreVoiceConfig(
            npc_default={"engine": "piper", "model": "en_US-ryan-high", "pitch": 0.85},
        )
        registry = VoicePresetRegistry.from_voice_config(config)
        fallback = registry.get("unknown_npc")
        assert fallback.model == "en_US-ryan-high"
        assert fallback.pitch == 0.85

    def test_config_engine_accessible(self):
        """The engine name is accessible from the config for selector routing."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        config = GenreVoiceConfig(
            narrator={"engine": "kokoro", "voice_id": 0},
            npc_default={"engine": "piper", "model": "en_US-lessac-medium"},
        )
        assert config.narrator.engine == "kokoro"
        assert config.npc_default.engine == "piper"


# ---------------------------------------------------------------------------
# AC6: Different genre packs have different voice assignments
# ---------------------------------------------------------------------------


class TestGenrePackVariation:
    """Different genre packs produce different voice configurations."""

    def test_low_fantasy_config(self):
        """Low fantasy prefers warm, clear Piper voices."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        lf = GenreVoiceConfig(
            narrator={"engine": "kokoro", "voice_id": 0, "rate": 0.95},
            npc_default={"engine": "piper", "model": "en_US-lessac-high"},
            combat={"engine": "piper", "model": "en_US-ryan-high", "pitch": 0.9},
        )
        assert lf.narrator.engine == "kokoro"
        assert lf.combat.model == "en_US-ryan-high"

    def test_wasteland_config(self):
        """Mutant wasteland uses different voices than low fantasy."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        wl = GenreVoiceConfig(
            narrator={"engine": "piper", "model": "en_US-ryan-high", "pitch": 0.85},
            npc_default={"engine": "piper", "model": "en_US-lessac-medium"},
            combat={"engine": "piper", "model": "en_US-ryan-high", "rate": 1.2},
        )
        assert wl.narrator.engine == "piper"
        assert wl.narrator.pitch == 0.85

    def test_configs_are_independent(self):
        """Two configs don't share state."""
        from sidequest.voice.genre_config import GenreVoiceConfig

        a = GenreVoiceConfig(
            narrator={"engine": "kokoro", "voice_id": 0},
        )
        b = GenreVoiceConfig(
            narrator={"engine": "piper", "model": "en_US-ryan-high"},
        )
        assert a.narrator.engine != b.narrator.engine
