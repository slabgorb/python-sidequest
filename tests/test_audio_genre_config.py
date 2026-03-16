"""Tests for AudioConfig genre pack integration.

Story 5-1: AudioCue model + AudioConfig genre pack schema
RED phase — tests for AudioConfig on GenrePack and genre loader integration.

Acceptance criteria covered:
  AC3: AudioConfig and sub-models added to GenrePack in sidequest/genre/models.py
  AC4: Genre loader loads audio.yaml when present (optional, no crash if missing)
  AC5: Stub audio.yaml in genre_packs/low_fantasy/ with valid schema
  AC6: Serialization round-trip for AudioConfig
"""

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import (
    AudioConfig,
    AIGenerationConfig,
    CreatureVoicePreset,
    GenrePack,
    MixerSettings,
    MoodTrack,
)


# ---------------------------------------------------------------------------
# AC3: AudioConfig sub-models
# ---------------------------------------------------------------------------


class TestMoodTrack:
    """MoodTrack model for individual track entries."""

    def test_minimal_track(self):
        track = MoodTrack(path="audio/music/exploration_01.ogg")
        assert track.path == "audio/music/exploration_01.ogg"

    def test_path_is_required(self):
        with pytest.raises(ValidationError):
            MoodTrack()  # type: ignore[call-arg]

    def test_title_defaults_empty(self):
        track = MoodTrack(path="audio/music/track.ogg")
        assert track.title == ""

    def test_bpm_defaults_zero(self):
        track = MoodTrack(path="audio/music/track.ogg")
        assert track.bpm == 0

    def test_full_track(self):
        track = MoodTrack(
            path="audio/music/tavern_01.ogg",
            title="The Merry Minstrel",
            bpm=120,
        )
        assert track.title == "The Merry Minstrel"
        assert track.bpm == 120


class TestMixerSettings:
    """MixerSettings with volume and ducking configuration."""

    def test_defaults(self):
        settings = MixerSettings()
        assert settings.music_volume == 0.4
        assert settings.sfx_volume == 0.7
        assert settings.voice_volume == 1.0
        assert settings.duck_music_for_voice is True
        assert settings.duck_amount_db == -12.0
        assert settings.crossfade_default_ms == 3000

    def test_custom_values(self):
        settings = MixerSettings(
            music_volume=0.6,
            sfx_volume=0.5,
            voice_volume=0.8,
            duck_music_for_voice=False,
            duck_amount_db=-6.0,
            crossfade_default_ms=2000,
        )
        assert settings.music_volume == 0.6
        assert settings.duck_music_for_voice is False
        assert settings.crossfade_default_ms == 2000


class TestAIGenerationConfig:
    """AIGenerationConfig for AI music generation settings."""

    def test_defaults(self):
        config = AIGenerationConfig()
        assert config.enabled is True
        assert config.model == "musicgen_small"
        assert config.max_generation_time_s == 15
        assert config.cache_generated is True

    def test_disabled(self):
        config = AIGenerationConfig(enabled=False)
        assert config.enabled is False

    def test_custom_model(self):
        config = AIGenerationConfig(model="stable_audio")
        assert config.model == "stable_audio"


class TestCreatureVoicePreset:
    """CreatureVoicePreset for monster voice filtering."""

    def test_defaults(self):
        preset = CreatureVoicePreset()
        assert preset.pitch == 1.0
        assert preset.rate == 1.0
        assert preset.effects == []

    def test_dragon_preset(self):
        preset = CreatureVoicePreset(
            pitch=0.6,
            rate=0.8,
            effects=[
                {"type": "reverb", "params": {"room_size": 0.8}},
                {"type": "lowpass_filter", "params": {"cutoff_hz": 2000}},
            ],
        )
        assert preset.pitch == 0.6
        assert preset.rate == 0.8
        assert len(preset.effects) == 2
        assert preset.effects[0]["type"] == "reverb"

    def test_goblin_preset(self):
        preset = CreatureVoicePreset(
            pitch=1.4,
            rate=1.3,
            effects=[{"type": "highpass_filter", "params": {"cutoff_hz": 300}}],
        )
        assert preset.pitch == 1.4
        assert len(preset.effects) == 1


# ---------------------------------------------------------------------------
# AC3: AudioConfig model
# ---------------------------------------------------------------------------


class TestAudioConfig:
    """AudioConfig aggregates all audio configuration."""

    def test_defaults(self):
        config = AudioConfig()
        assert config.mood_tracks == {}
        assert config.sfx_library == {}
        assert config.creature_voice_presets == {}
        assert isinstance(config.mixer, MixerSettings)
        assert isinstance(config.ai_generation, AIGenerationConfig)

    def test_with_mood_tracks(self):
        config = AudioConfig(
            mood_tracks={
                "exploration": [
                    MoodTrack(path="audio/music/explore_01.ogg", title="Wanderer"),
                ],
                "combat": [
                    MoodTrack(path="audio/music/combat_01.ogg", title="Steel and Fire"),
                ],
            },
        )
        assert len(config.mood_tracks) == 2
        assert len(config.mood_tracks["exploration"]) == 1
        assert config.mood_tracks["exploration"][0].title == "Wanderer"

    def test_with_sfx_library(self):
        config = AudioConfig(
            sfx_library={
                "sword_clash": ["audio/sfx/sword_01.ogg", "audio/sfx/sword_02.ogg"],
                "door_creak": ["audio/sfx/door_01.ogg"],
            },
        )
        assert len(config.sfx_library["sword_clash"]) == 2

    def test_with_creature_presets(self):
        config = AudioConfig(
            creature_voice_presets={
                "dragon": CreatureVoicePreset(pitch=0.6, rate=0.8),
                "goblin": CreatureVoicePreset(pitch=1.4, rate=1.3),
            },
        )
        assert config.creature_voice_presets["dragon"].pitch == 0.6
        assert config.creature_voice_presets["goblin"].pitch == 1.4


# ---------------------------------------------------------------------------
# AC3: AudioConfig on GenrePack
# ---------------------------------------------------------------------------


class TestGenrePackAudioField:
    """GenrePack has an optional audio field defaulting to AudioConfig()."""

    def test_genre_pack_has_audio_field(self):
        assert hasattr(GenrePack, "model_fields")
        assert "audio" in GenrePack.model_fields

    def test_audio_defaults_to_empty_config(self):
        """GenrePack without audio field gets default AudioConfig."""
        # Build a minimal GenrePack (required fields only)
        from sidequest.genre.models import Lore, PackMeta, PromptExtensions, RulesConfig

        pack = GenrePack(
            meta=PackMeta(name="test", version="0.1", description="Test pack"),
            lore=Lore(world_name="Test World"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
        )
        assert isinstance(pack.audio, AudioConfig)
        assert pack.audio.mood_tracks == {}


# ---------------------------------------------------------------------------
# AC4: Genre loader loads audio.yaml (optional)
# ---------------------------------------------------------------------------


class TestGenreLoaderAudioYaml:
    """Genre loader loads audio.yaml when present, doesn't crash when absent."""

    def test_load_without_audio_yaml(self, tmp_path):
        """Genre pack without audio.yaml loads successfully."""
        pack_dir = tmp_path / "test_pack"
        pack_dir.mkdir()

        # Write required files
        (pack_dir / "pack.yaml").write_text(
            yaml.dump({"name": "test", "version": "0.1", "description": "Test"})
        )
        (pack_dir / "lore.yaml").write_text(
            yaml.dump({"world_name": "Test World"})
        )
        (pack_dir / "rules.yaml").write_text(yaml.dump({}))
        (pack_dir / "prompts.yaml").write_text(yaml.dump({}))

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_pack")
        assert isinstance(pack.audio, AudioConfig)
        assert pack.audio.mood_tracks == {}

    def test_load_with_audio_yaml(self, tmp_path):
        """Genre pack with audio.yaml loads the audio config."""
        pack_dir = tmp_path / "test_pack"
        pack_dir.mkdir()

        # Write required files
        (pack_dir / "pack.yaml").write_text(
            yaml.dump({"name": "test", "version": "0.1", "description": "Test"})
        )
        (pack_dir / "lore.yaml").write_text(
            yaml.dump({"world_name": "Test World"})
        )
        (pack_dir / "rules.yaml").write_text(yaml.dump({}))
        (pack_dir / "prompts.yaml").write_text(yaml.dump({}))

        # Write audio.yaml
        audio_data = {
            "mood_tracks": {
                "exploration": [
                    {"path": "audio/music/explore.ogg", "title": "Wanderer", "bpm": 90}
                ],
            },
            "sfx_library": {
                "sword_clash": ["audio/sfx/sword.ogg"],
            },
            "creature_voice_presets": {
                "dragon": {"pitch": 0.6, "rate": 0.8, "effects": []},
            },
            "mixer": {
                "music_volume": 0.5,
                "crossfade_default_ms": 2000,
            },
            "ai_generation": {
                "enabled": False,
            },
        }
        (pack_dir / "audio.yaml").write_text(yaml.dump(audio_data))

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_pack")
        assert len(pack.audio.mood_tracks) == 1
        assert pack.audio.mood_tracks["exploration"][0].title == "Wanderer"
        assert pack.audio.sfx_library["sword_clash"] == ["audio/sfx/sword.ogg"]
        assert pack.audio.creature_voice_presets["dragon"].pitch == 0.6
        assert pack.audio.mixer.music_volume == 0.5
        assert pack.audio.ai_generation.enabled is False

    def test_load_with_empty_audio_yaml(self, tmp_path):
        """Genre pack with empty audio.yaml gets default AudioConfig."""
        pack_dir = tmp_path / "test_pack"
        pack_dir.mkdir()

        (pack_dir / "pack.yaml").write_text(
            yaml.dump({"name": "test", "version": "0.1", "description": "Test"})
        )
        (pack_dir / "lore.yaml").write_text(
            yaml.dump({"world_name": "Test World"})
        )
        (pack_dir / "rules.yaml").write_text(yaml.dump({}))
        (pack_dir / "prompts.yaml").write_text(yaml.dump({}))
        (pack_dir / "audio.yaml").write_text("")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_pack")
        assert isinstance(pack.audio, AudioConfig)


# ---------------------------------------------------------------------------
# AC5: Stub audio.yaml in low_fantasy
# ---------------------------------------------------------------------------


class TestLowFantasyAudioYaml:
    """Low fantasy genre pack has a valid audio.yaml stub."""

    def test_audio_yaml_exists(self):
        audio_path = Path("genre_packs/low_fantasy/audio.yaml")
        assert audio_path.exists(), f"Expected {audio_path} to exist"

    def test_audio_yaml_is_valid(self):
        audio_path = Path("genre_packs/low_fantasy/audio.yaml")
        raw = yaml.safe_load(audio_path.read_text())
        assert raw is not None, "audio.yaml should not be empty"

    def test_audio_yaml_parses_to_config(self):
        """audio.yaml can be parsed into an AudioConfig model."""
        audio_path = Path("genre_packs/low_fantasy/audio.yaml")
        raw = yaml.safe_load(audio_path.read_text())
        config = AudioConfig.model_validate(raw)
        assert isinstance(config, AudioConfig)

    def test_low_fantasy_pack_loads_with_audio(self):
        """Full low_fantasy genre pack loads with audio config."""
        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        assert isinstance(pack.audio, AudioConfig)


# ---------------------------------------------------------------------------
# AC6: AudioConfig serialization
# ---------------------------------------------------------------------------


class TestAudioConfigSerialization:
    """AudioConfig serializes and deserializes correctly."""

    def test_json_round_trip(self):
        config = AudioConfig(
            mood_tracks={
                "combat": [
                    MoodTrack(path="audio/combat.ogg", title="Battle", bpm=140),
                ],
            },
            sfx_library={"sword": ["audio/sfx/sword.ogg"]},
            creature_voice_presets={
                "undead": CreatureVoicePreset(pitch=0.7, rate=0.6),
            },
            mixer=MixerSettings(music_volume=0.3),
            ai_generation=AIGenerationConfig(enabled=False),
        )
        raw = config.model_dump_json()
        restored = AudioConfig.model_validate_json(raw)
        assert restored.mood_tracks["combat"][0].title == "Battle"
        assert restored.sfx_library["sword"] == ["audio/sfx/sword.ogg"]
        assert restored.creature_voice_presets["undead"].pitch == 0.7
        assert restored.mixer.music_volume == 0.3
        assert restored.ai_generation.enabled is False

    def test_dict_round_trip(self):
        config = AudioConfig(
            mixer=MixerSettings(crossfade_default_ms=5000),
        )
        data = config.model_dump()
        restored = AudioConfig.model_validate(data)
        assert restored.mixer.crossfade_default_ms == 5000
