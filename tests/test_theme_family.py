"""Tests for ThemeFamily data model and loader integration.

Story 20-3: Theme family data model and loader
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: ThemeFamily and Variation Pydantic models exist with correct fields
  AC2: AudioConfig has optional themes and variation_types fields
  AC3: Loader reads themes block from audio.yaml into ThemeFamily objects
  AC4: Loader validates variation file paths exist at load time
  AC5: audio.yaml without themes key loads successfully (backward compat)
  AC6: variation_types list stored on AudioConfig
"""

from pathlib import Path

import pytest
import yaml

from sidequest.genre.models import AudioConfig, ThemeFamily, Variation
from sidequest.genre.loader import GenrePackLoader


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _minimal_pack_files() -> dict[str, dict]:
    """Return minimal required YAML data for a genre pack."""
    return {
        "pack.yaml": {
            "name": "Test Pack",
            "version": "1.0.0",
            "description": "A test genre pack",
        },
        "lore.yaml": {"world_name": "Testworld"},
        "rules.yaml": {},
        "prompts.yaml": {},
    }


def _write_pack(tmp_path: Path, pack_name: str, files: dict[str, dict]) -> Path:
    """Write a genre pack directory with the given YAML files."""
    pack_dir = tmp_path / pack_name
    pack_dir.mkdir(parents=True)
    for filename, data in files.items():
        (pack_dir / filename).write_text(yaml.dump(data))
    return pack_dir


# ---------------------------------------------------------------------------
# AC1: Variation model
# ---------------------------------------------------------------------------


class TestVariationModel:
    """Variation has type (str) and path (str) fields."""

    def test_variation_has_type_field(self):
        v = Variation(type="full", path="audio/battle_full.mp3")
        assert v.type == "full"

    def test_variation_has_path_field(self):
        v = Variation(type="ambient", path="audio/forest_ambient.ogg")
        assert v.path == "audio/forest_ambient.ogg"

    def test_variation_requires_type(self):
        with pytest.raises(Exception):
            Variation(path="audio/something.mp3")

    def test_variation_requires_path(self):
        with pytest.raises(Exception):
            Variation(type="sparse")


# ---------------------------------------------------------------------------
# AC1: ThemeFamily model
# ---------------------------------------------------------------------------


class TestThemeFamilyModel:
    """ThemeFamily has name (str), base_prompt (str), mood (str), variations (list[Variation])."""

    def test_theme_family_fields(self):
        tf = ThemeFamily(
            name="Battle",
            base_prompt="Epic orchestral battle music",
            mood="combat",
            variations=[
                Variation(type="full", path="audio/battle_full.mp3"),
                Variation(type="ambient", path="audio/battle_ambient.mp3"),
            ],
        )
        assert tf.name == "Battle"
        assert tf.base_prompt == "Epic orchestral battle music"
        assert tf.mood == "combat"
        assert len(tf.variations) == 2

    def test_theme_family_requires_name(self):
        with pytest.raises(Exception):
            ThemeFamily(
                base_prompt="prompt",
                mood="exploration",
                variations=[],
            )

    def test_theme_family_requires_base_prompt(self):
        with pytest.raises(Exception):
            ThemeFamily(name="Explore", mood="exploration", variations=[])

    def test_theme_family_requires_mood(self):
        with pytest.raises(Exception):
            ThemeFamily(name="Explore", base_prompt="prompt", variations=[])

    def test_theme_family_variations_default_empty(self):
        tf = ThemeFamily(
            name="Tavern",
            base_prompt="Cozy tavern music",
            mood="social",
        )
        assert tf.variations == []


# ---------------------------------------------------------------------------
# AC2 + AC5: AudioConfig extended fields and backward compat
# ---------------------------------------------------------------------------


class TestAudioConfigThemeFields:
    """AudioConfig has optional themes (list[ThemeFamily]) and variation_types (list[str])."""

    def test_audio_config_has_themes_field(self):
        ac = AudioConfig(
            themes=[
                ThemeFamily(
                    name="Battle",
                    base_prompt="Battle music",
                    mood="combat",
                    variations=[],
                )
            ]
        )
        assert len(ac.themes) == 1
        assert ac.themes[0].name == "Battle"

    def test_audio_config_themes_default_empty(self):
        ac = AudioConfig()
        assert ac.themes == []

    def test_audio_config_has_variation_types_field(self):
        ac = AudioConfig(
            variation_types=["full", "ambient", "sparse", "tension_build"]
        )
        assert "full" in ac.variation_types
        assert len(ac.variation_types) == 4

    def test_audio_config_variation_types_default_empty(self):
        ac = AudioConfig()
        assert ac.variation_types == []

    def test_backward_compat_no_themes_key(self):
        """AudioConfig without themes or variation_types loads fine."""
        ac = AudioConfig.model_validate({
            "mood_tracks": {},
            "sfx_library": {},
        })
        assert ac.themes == []
        assert ac.variation_types == []


# ---------------------------------------------------------------------------
# AC3: Loader reads themes block from audio.yaml
# ---------------------------------------------------------------------------


class TestLoaderThemeFamily:
    """GenrePackLoader reads themes block from audio.yaml into ThemeFamily objects."""

    def test_loader_reads_themes_from_audio_yaml(self, tmp_path: Path):
        files = _minimal_pack_files()
        pack_dir = tmp_path / "test_pack"
        pack_dir.mkdir()

        # Create audio files so validation passes
        audio_dir = pack_dir / "audio"
        audio_dir.mkdir()
        (audio_dir / "battle_full.mp3").write_bytes(b"\x00")
        (audio_dir / "battle_ambient.mp3").write_bytes(b"\x00")

        files["audio.yaml"] = {
            "themes": [
                {
                    "name": "Battle",
                    "base_prompt": "Epic orchestral battle music",
                    "mood": "combat",
                    "variations": [
                        {"type": "full", "path": "audio/battle_full.mp3"},
                        {"type": "ambient", "path": "audio/battle_ambient.mp3"},
                    ],
                }
            ],
            "variation_types": ["full", "ambient", "sparse"],
        }

        for filename, data in files.items():
            (pack_dir / filename).write_text(yaml.dump(data))

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_pack")

        assert len(pack.audio.themes) == 1
        theme = pack.audio.themes[0]
        assert isinstance(theme, ThemeFamily)
        assert theme.name == "Battle"
        assert theme.mood == "combat"
        assert len(theme.variations) == 2

    def test_loader_reads_variation_types(self, tmp_path: Path):
        files = _minimal_pack_files()
        files["audio.yaml"] = {
            "variation_types": ["full", "ambient", "sparse", "tension_build", "resolution", "overture"],
        }
        _write_pack(tmp_path, "test_pack", files)

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_pack")

        assert pack.audio.variation_types == [
            "full", "ambient", "sparse", "tension_build", "resolution", "overture"
        ]


# ---------------------------------------------------------------------------
# AC4: Loader validates variation file paths exist
# ---------------------------------------------------------------------------


class TestLoaderVariationPathValidation:
    """Loader raises validation error when a variation path doesn't exist on disk."""

    def test_missing_variation_path_raises(self, tmp_path: Path):
        files = _minimal_pack_files()
        files["audio.yaml"] = {
            "themes": [
                {
                    "name": "Battle",
                    "base_prompt": "Battle music",
                    "mood": "combat",
                    "variations": [
                        {"type": "full", "path": "audio/nonexistent.mp3"},
                    ],
                }
            ],
        }
        _write_pack(tmp_path, "test_pack", files)

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        with pytest.raises((ValueError, FileNotFoundError)):
            loader.load("test_pack")

    def test_existing_variation_path_passes(self, tmp_path: Path):
        files = _minimal_pack_files()
        pack_dir = tmp_path / "test_pack"
        pack_dir.mkdir()

        # Create the audio file
        audio_dir = pack_dir / "audio"
        audio_dir.mkdir()
        (audio_dir / "battle_full.mp3").write_bytes(b"\x00")

        files["audio.yaml"] = {
            "themes": [
                {
                    "name": "Battle",
                    "base_prompt": "Battle music",
                    "mood": "combat",
                    "variations": [
                        {"type": "full", "path": "audio/battle_full.mp3"},
                    ],
                }
            ],
        }

        for filename, data in files.items():
            (pack_dir / filename).write_text(yaml.dump(data))

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_pack")
        assert len(pack.audio.themes[0].variations) == 1


# ---------------------------------------------------------------------------
# AC6: variation_types stored on AudioConfig
# ---------------------------------------------------------------------------


class TestVariationTypesStored:
    """variation_types list is stored on AudioConfig."""

    def test_variation_types_round_trip(self):
        types = ["full", "ambient", "sparse", "tension_build", "resolution", "overture"]
        ac = AudioConfig(variation_types=types)
        assert ac.variation_types == types

    def test_variation_types_from_dict(self):
        data = {"variation_types": ["full", "ambient"]}
        ac = AudioConfig.model_validate(data)
        assert ac.variation_types == ["full", "ambient"]
