"""Tests for low fantasy audio asset pack — file references match disk.

Story 5-11: Verify that every path referenced in audio.yaml exists on disk.
"""

from pathlib import Path

import yaml

from sidequest.genre.models import AudioConfig


GENRE_PACK_DIR = Path("genre_packs/low_fantasy")
AUDIO_YAML = GENRE_PACK_DIR / "audio.yaml"


class TestAudioAssetPackFiles:
    """Every file referenced in audio.yaml exists on disk."""

    def _load_config(self) -> AudioConfig:
        raw = yaml.safe_load(AUDIO_YAML.read_text())
        return AudioConfig.model_validate(raw)

    def test_audio_directory_exists(self):
        assert (GENRE_PACK_DIR / "audio").is_dir()

    def test_music_subdirectory_exists(self):
        assert (GENRE_PACK_DIR / "audio" / "music").is_dir()

    def test_sfx_subdirectory_exists(self):
        assert (GENRE_PACK_DIR / "audio" / "sfx").is_dir()

    def test_ambience_subdirectory_exists(self):
        assert (GENRE_PACK_DIR / "audio" / "ambience").is_dir()

    def test_mood_track_files_exist(self):
        config = self._load_config()
        for mood, tracks in config.mood_tracks.items():
            for track in tracks:
                path = GENRE_PACK_DIR / track.path
                assert path.exists(), f"Missing mood track: {track.path} (mood={mood})"

    def test_sfx_files_exist(self):
        config = self._load_config()
        for sfx_id, variants in config.sfx_library.items():
            for variant in variants:
                path = GENRE_PACK_DIR / variant
                assert path.exists(), f"Missing SFX: {variant} (sfx_id={sfx_id})"

    def test_all_mood_categories_have_tracks(self):
        """Each mood in audio.yaml has at least one track."""
        config = self._load_config()
        for mood, tracks in config.mood_tracks.items():
            assert len(tracks) > 0, f"Mood '{mood}' has no tracks"

    def test_credits_file_exists(self):
        assert (GENRE_PACK_DIR / "audio" / "CREDITS.md").exists()
