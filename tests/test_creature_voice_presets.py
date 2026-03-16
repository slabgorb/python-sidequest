"""Tests for creature voice presets in genre packs.

Story 5-8: Creature voice presets in genre packs
RED phase — tests for VoicePreset schema, validation, lookup, and genre pack integration.

Acceptance criteria covered:
  - CreatureVoicePreset gains creature_type and description fields
  - Pitch and rate validation (bounded ranges)
  - AudioConfig.get_voice_preset() lookup by creature type
  - Fallback/default preset for unknown creature types
  - Low fantasy pack defines dragon, goblin, undead presets
  - Backwards compatibility: packs without creature_voice_presets load cleanly
"""

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import AudioConfig, CreatureVoicePreset


# ---------------------------------------------------------------------------
# CreatureVoicePreset: creature_type and description fields
# ---------------------------------------------------------------------------


class TestCreatureVoicePresetFields:
    """CreatureVoicePreset should carry creature_type and description."""

    def test_creature_type_field_exists(self):
        preset = CreatureVoicePreset(creature_type="dragon")
        assert preset.creature_type == "dragon"

    def test_creature_type_defaults_empty(self):
        preset = CreatureVoicePreset()
        assert preset.creature_type == ""

    def test_description_field_exists(self):
        preset = CreatureVoicePreset(
            creature_type="goblin",
            description="High-pitched, fast, chittering voice",
        )
        assert preset.description == "High-pitched, fast, chittering voice"

    def test_description_defaults_empty(self):
        preset = CreatureVoicePreset()
        assert preset.description == ""

    def test_full_preset_construction(self):
        preset = CreatureVoicePreset(
            creature_type="undead",
            description="Hollow, echoing rasp from beyond the grave",
            pitch=0.7,
            rate=0.6,
            effects=[
                {"type": "reverb", "params": {"room_size": 0.6}},
            ],
        )
        assert preset.creature_type == "undead"
        assert preset.description == "Hollow, echoing rasp from beyond the grave"
        assert preset.pitch == 0.7
        assert preset.rate == 0.6
        assert len(preset.effects) == 1


# ---------------------------------------------------------------------------
# CreatureVoicePreset: pitch and rate validation
# ---------------------------------------------------------------------------


class TestCreatureVoicePresetValidation:
    """Pitch and rate must be within sane bounds."""

    def test_pitch_at_lower_bound(self):
        preset = CreatureVoicePreset(pitch=0.1)
        assert preset.pitch == 0.1

    def test_pitch_at_upper_bound(self):
        preset = CreatureVoicePreset(pitch=3.0)
        assert preset.pitch == 3.0

    def test_pitch_below_lower_bound_rejected(self):
        with pytest.raises(ValidationError):
            CreatureVoicePreset(pitch=0.0)

    def test_pitch_above_upper_bound_rejected(self):
        with pytest.raises(ValidationError):
            CreatureVoicePreset(pitch=3.1)

    def test_negative_pitch_rejected(self):
        with pytest.raises(ValidationError):
            CreatureVoicePreset(pitch=-0.5)

    def test_rate_at_lower_bound(self):
        preset = CreatureVoicePreset(rate=0.1)
        assert preset.rate == 0.1

    def test_rate_at_upper_bound(self):
        preset = CreatureVoicePreset(rate=3.0)
        assert preset.rate == 3.0

    def test_rate_below_lower_bound_rejected(self):
        with pytest.raises(ValidationError):
            CreatureVoicePreset(rate=0.0)

    def test_rate_above_upper_bound_rejected(self):
        with pytest.raises(ValidationError):
            CreatureVoicePreset(rate=3.1)

    def test_negative_rate_rejected(self):
        with pytest.raises(ValidationError):
            CreatureVoicePreset(rate=-1.0)


# ---------------------------------------------------------------------------
# AudioConfig: get_voice_preset() lookup
# ---------------------------------------------------------------------------


class TestAudioConfigVoicePresetLookup:
    """AudioConfig should provide lookup by creature type with fallback."""

    @pytest.fixture()
    def audio_config(self):
        return AudioConfig(
            creature_voice_presets={
                "dragon": CreatureVoicePreset(
                    creature_type="dragon",
                    description="Deep rumbling voice",
                    pitch=0.6,
                    rate=0.8,
                    effects=[{"type": "reverb", "params": {"room_size": 0.8}}],
                ),
                "goblin": CreatureVoicePreset(
                    creature_type="goblin",
                    description="High chittering voice",
                    pitch=1.4,
                    rate=1.3,
                    effects=[{"type": "highpass_filter", "params": {"cutoff_hz": 300}}],
                ),
                "undead": CreatureVoicePreset(
                    creature_type="undead",
                    description="Hollow echoing rasp",
                    pitch=0.7,
                    rate=0.6,
                    effects=[{"type": "reverb", "params": {"room_size": 0.6}}],
                ),
            },
        )

    def test_lookup_existing_creature(self, audio_config):
        preset = audio_config.get_voice_preset("dragon")
        assert preset.pitch == 0.6
        assert preset.rate == 0.8

    def test_lookup_another_creature(self, audio_config):
        preset = audio_config.get_voice_preset("goblin")
        assert preset.pitch == 1.4

    def test_lookup_unknown_returns_default(self, audio_config):
        preset = audio_config.get_voice_preset("treant")
        assert preset.pitch == 1.0
        assert preset.rate == 1.0
        assert preset.effects == []

    def test_lookup_empty_string_returns_default(self, audio_config):
        preset = audio_config.get_voice_preset("")
        assert preset.pitch == 1.0

    def test_lookup_case_insensitive(self, audio_config):
        preset = audio_config.get_voice_preset("Dragon")
        assert preset.pitch == 0.6

    def test_lookup_on_empty_config(self):
        config = AudioConfig()
        preset = config.get_voice_preset("anything")
        assert preset.pitch == 1.0
        assert preset.rate == 1.0

    def test_default_preset_is_fresh_instance(self, audio_config):
        """Each fallback call returns a new default, not a shared mutable."""
        a = audio_config.get_voice_preset("unknown_a")
        b = audio_config.get_voice_preset("unknown_b")
        assert a is not b


# ---------------------------------------------------------------------------
# Genre pack loader: creature voice presets from YAML
# ---------------------------------------------------------------------------


class TestGenreLoaderCreatureVoicePresets:
    """Loader picks up creature_voice_presets from audio.yaml."""

    def _make_pack(self, tmp_path, audio_data=None):
        """Helper: create a minimal genre pack directory."""
        pack_dir = tmp_path / "test_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            yaml.dump({"name": "test", "version": "0.1", "description": "Test"})
        )
        (pack_dir / "lore.yaml").write_text(yaml.dump({"world_name": "Test World"}))
        (pack_dir / "rules.yaml").write_text(yaml.dump({}))
        (pack_dir / "prompts.yaml").write_text(yaml.dump({}))
        if audio_data is not None:
            (pack_dir / "audio.yaml").write_text(yaml.dump(audio_data))
        return tmp_path

    def test_load_presets_from_yaml(self, tmp_path):
        audio_data = {
            "creature_voice_presets": {
                "dragon": {
                    "creature_type": "dragon",
                    "description": "Deep rumble",
                    "pitch": 0.6,
                    "rate": 0.8,
                    "effects": [],
                },
            },
        }
        packs_dir = self._make_pack(tmp_path, audio_data)
        loader = GenrePackLoader(genre_packs_dir=packs_dir)
        pack = loader.load("test_pack")
        assert "dragon" in pack.audio.creature_voice_presets
        preset = pack.audio.creature_voice_presets["dragon"]
        assert preset.creature_type == "dragon"
        assert preset.description == "Deep rumble"
        assert preset.pitch == 0.6

    def test_load_multiple_presets(self, tmp_path):
        audio_data = {
            "creature_voice_presets": {
                "dragon": {"pitch": 0.6, "rate": 0.8},
                "goblin": {"pitch": 1.4, "rate": 1.3},
                "undead": {"pitch": 0.7, "rate": 0.6},
            },
        }
        packs_dir = self._make_pack(tmp_path, audio_data)
        loader = GenrePackLoader(genre_packs_dir=packs_dir)
        pack = loader.load("test_pack")
        assert len(pack.audio.creature_voice_presets) == 3

    def test_no_audio_yaml_means_empty_presets(self, tmp_path):
        """Backwards compat: no audio.yaml = no crash, empty presets."""
        packs_dir = self._make_pack(tmp_path, audio_data=None)
        loader = GenrePackLoader(genre_packs_dir=packs_dir)
        pack = loader.load("test_pack")
        assert pack.audio.creature_voice_presets == {}

    def test_audio_yaml_without_presets_key(self, tmp_path):
        """audio.yaml with only mixer settings — no creature_voice_presets key."""
        audio_data = {"mixer": {"music_volume": 0.5}}
        packs_dir = self._make_pack(tmp_path, audio_data)
        loader = GenrePackLoader(genre_packs_dir=packs_dir)
        pack = loader.load("test_pack")
        assert pack.audio.creature_voice_presets == {}


# ---------------------------------------------------------------------------
# Low fantasy pack: specific creature presets
# ---------------------------------------------------------------------------


class TestLowFantasyCreatureVoicePresets:
    """Low fantasy genre pack defines creature voice presets."""

    @pytest.fixture()
    def low_fantasy(self):
        loader = GenrePackLoader()
        return loader.load("low_fantasy")

    def test_has_creature_voice_presets(self, low_fantasy):
        assert len(low_fantasy.audio.creature_voice_presets) > 0

    def test_dragon_preset(self, low_fantasy):
        assert "dragon" in low_fantasy.audio.creature_voice_presets
        dragon = low_fantasy.audio.creature_voice_presets["dragon"]
        assert dragon.pitch < 1.0, "Dragon should have lowered pitch"
        assert dragon.creature_type == "dragon"

    def test_goblin_preset(self, low_fantasy):
        assert "goblin" in low_fantasy.audio.creature_voice_presets
        goblin = low_fantasy.audio.creature_voice_presets["goblin"]
        assert goblin.pitch > 1.0, "Goblin should have raised pitch"
        assert goblin.creature_type == "goblin"

    def test_undead_preset(self, low_fantasy):
        assert "undead" in low_fantasy.audio.creature_voice_presets
        undead = low_fantasy.audio.creature_voice_presets["undead"]
        assert undead.rate < 1.0, "Undead should speak slowly"
        assert undead.creature_type == "undead"

    def test_dragon_has_effects(self, low_fantasy):
        dragon = low_fantasy.audio.creature_voice_presets["dragon"]
        assert len(dragon.effects) > 0, "Dragon should have audio effects"

    def test_presets_have_descriptions(self, low_fantasy):
        """Every preset in low fantasy should have a description."""
        for name, preset in low_fantasy.audio.creature_voice_presets.items():
            assert preset.description != "", f"{name} preset missing description"

    def test_lookup_dragon_via_method(self, low_fantasy):
        preset = low_fantasy.audio.get_voice_preset("dragon")
        assert preset.pitch == 0.6

    def test_lookup_unknown_creature_fallback(self, low_fantasy):
        preset = low_fantasy.audio.get_voice_preset("pixie")
        assert preset.pitch == 1.0
        assert preset.rate == 1.0
