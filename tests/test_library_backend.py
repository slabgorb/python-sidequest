"""Tests for LibraryBackend — curated audio playback from genre packs.

Story 5-4: LibraryBackend resolves AudioCues to file paths in the genre
pack's audio directory. It is "the DJ, not the radio" — it picks tracks
but does NOT do playback (that's AudioMixer's job).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from sidequest.audio.models import AudioCue, AudioLane, AudioResult, MoodCategory
from sidequest.audio.protocol import AudioBackend


# ---------------------------------------------------------------------------
# Helpers: build a fake genre-pack audio tree on disk
# ---------------------------------------------------------------------------


def _build_audio_tree(tmp_path: Path) -> Path:
    """Create a minimal genre-pack audio directory with placeholder files."""
    audio_dir = tmp_path / "audio"

    # music tracks
    (audio_dir / "music").mkdir(parents=True)
    (audio_dir / "music" / "exploration_wanderers_path.ogg").touch()
    (audio_dir / "music" / "combat_steel_and_mud.ogg").touch()
    (audio_dir / "music" / "tavern_merry_minstrel.ogg").touch()

    # sfx
    (audio_dir / "sfx").mkdir(parents=True)
    (audio_dir / "sfx" / "sword_clash.ogg").touch()
    (audio_dir / "sfx" / "door_creak.ogg").touch()

    # ambience
    (audio_dir / "ambience").mkdir(parents=True)
    (audio_dir / "ambience" / "forest_ambient.ogg").touch()

    return audio_dir


def _make_audio_config() -> dict:
    """Return raw audio config dict matching the files in _build_audio_tree."""
    return {
        "mood_tracks": {
            "exploration": [
                {
                    "path": "audio/music/exploration_wanderers_path.ogg",
                    "title": "Wanderer's Path",
                    "bpm": 90,
                },
            ],
            "combat": [
                {
                    "path": "audio/music/combat_steel_and_mud.ogg",
                    "title": "Steel and Mud",
                    "bpm": 140,
                },
            ],
            "tavern": [
                {
                    "path": "audio/music/tavern_merry_minstrel.ogg",
                    "title": "The Merry Minstrel",
                    "bpm": 120,
                },
            ],
        },
        "sfx_library": {
            "sword_clash": ["audio/sfx/sword_clash.ogg"],
            "door_creak": ["audio/sfx/door_creak.ogg"],
        },
        "mixer": {
            "music_volume": 0.4,
            "sfx_volume": 0.7,
            "voice_volume": 1.0,
            "duck_music_for_voice": True,
            "duck_amount_db": -12.0,
            "crossfade_default_ms": 3000,
        },
        "ai_generation": {"enabled": False},
    }


@pytest.fixture()
def audio_dir(tmp_path: Path) -> Path:
    return _build_audio_tree(tmp_path)


@pytest.fixture()
def audio_config():
    from sidequest.genre.models import AudioConfig

    return AudioConfig(**_make_audio_config())


# ---------------------------------------------------------------------------
# Import guard — the class must exist
# ---------------------------------------------------------------------------


class TestLibraryBackendImport:
    def test_import(self):
        from sidequest.audio.library_backend import LibraryBackend  # noqa: F401

    def test_is_audio_backend(self):
        from sidequest.audio.library_backend import LibraryBackend

        assert issubclass(LibraryBackend, AudioBackend)


# ---------------------------------------------------------------------------
# Initialization
# ---------------------------------------------------------------------------


class TestLibraryBackendInit:
    def test_init_with_config_and_base_path(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        assert backend.name == "library"

    def test_base_path_stored(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        assert backend.base_path == audio_dir.parent


# ---------------------------------------------------------------------------
# Resolving music cues
# ---------------------------------------------------------------------------


class TestResolveMusicCue:
    def test_resolve_exploration_mood(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)
        result = backend.resolve(cue)

        assert result is not None
        assert isinstance(result, Path)
        assert result.name == "exploration_wanderers_path.ogg"
        assert result.exists()

    def test_resolve_combat_mood(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.COMBAT)
        result = backend.resolve(cue)

        assert result is not None
        assert result.name == "combat_steel_and_mud.ogg"

    def test_resolve_music_returns_absolute_path(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.TAVERN)
        result = backend.resolve(cue)

        assert result is not None
        assert result.is_absolute()


# ---------------------------------------------------------------------------
# Resolving SFX cues
# ---------------------------------------------------------------------------


class TestResolveSfxCue:
    def test_resolve_sfx_by_id(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")
        result = backend.resolve(cue)

        assert result is not None
        assert isinstance(result, Path)
        assert result.name == "sword_clash.ogg"
        assert result.exists()

    def test_resolve_sfx_door_creak(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.SFX, sfx_id="door_creak")
        result = backend.resolve(cue)

        assert result is not None
        assert result.name == "door_creak.ogg"


# ---------------------------------------------------------------------------
# Missing file / graceful handling
# ---------------------------------------------------------------------------


class TestMissingFiles:
    def test_missing_mood_returns_none(self, audio_dir, audio_config):
        """Mood not in AudioConfig → None."""
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.SORROW)
        result = backend.resolve(cue)
        assert result is None

    def test_missing_sfx_id_returns_none(self, audio_dir, audio_config):
        """SFX id not in AudioConfig → None."""
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.SFX, sfx_id="nonexistent_sfx")
        result = backend.resolve(cue)
        assert result is None

    def test_file_missing_on_disk_returns_none(self, audio_dir, audio_config):
        """Track listed in config but file deleted from disk → None."""
        from sidequest.audio.library_backend import LibraryBackend

        # Remove the file so config references a ghost
        (audio_dir / "music" / "exploration_wanderers_path.ogg").unlink()

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)
        result = backend.resolve(cue)
        assert result is None

    def test_music_cue_without_mood_returns_none(self, audio_dir, audio_config):
        """Music cue with no mood set → None."""
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.MUSIC)
        result = backend.resolve(cue)
        assert result is None

    def test_sfx_cue_without_id_returns_none(self, audio_dir, audio_config):
        """SFX cue with no sfx_id set → None."""
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.SFX)
        result = backend.resolve(cue)
        assert result is None


# ---------------------------------------------------------------------------
# Genre pack constrains available tracks
# ---------------------------------------------------------------------------


class TestGenreConstraints:
    def test_only_configured_moods_resolve(self, audio_dir, audio_config):
        """Moods NOT in the genre pack config must not resolve."""
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        # mystery and ritual are valid MoodCategory values but not in our config
        for mood in (MoodCategory.MYSTERY, MoodCategory.RITUAL, MoodCategory.TRIUMPH):
            cue = AudioCue(lane=AudioLane.MUSIC, mood=mood)
            assert backend.resolve(cue) is None, f"{mood} should not resolve"

    def test_only_configured_sfx_resolve(self, audio_dir, audio_config):
        """SFX ids NOT in the genre pack config must not resolve."""
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.SFX, sfx_id="thunder")
        assert backend.resolve(cue) is None


# ---------------------------------------------------------------------------
# Listing available tracks
# ---------------------------------------------------------------------------


class TestListAvailable:
    def test_list_music_tracks(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        tracks = backend.list_tracks("music")
        assert isinstance(tracks, list)
        assert len(tracks) == 3
        assert all(isinstance(t, Path) for t in tracks)

    def test_list_sfx_tracks(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        tracks = backend.list_tracks("sfx")
        assert isinstance(tracks, list)
        assert len(tracks) == 2

    def test_list_unknown_lane_returns_empty(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        tracks = backend.list_tracks("nonexistent")
        assert tracks == []

    def test_list_excludes_missing_files(self, audio_dir, audio_config):
        """Tracks in config but missing on disk should not appear in listing."""
        from sidequest.audio.library_backend import LibraryBackend

        (audio_dir / "sfx" / "sword_clash.ogg").unlink()
        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        tracks = backend.list_tracks("sfx")
        assert len(tracks) == 1  # only door_creak remains


# ---------------------------------------------------------------------------
# AudioBackend protocol: play() returns AudioResult
# ---------------------------------------------------------------------------


class TestPlayProtocol:
    @pytest.mark.asyncio
    async def test_play_returns_audio_result(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)
        result = await backend.play(cue)

        assert isinstance(result, AudioResult)
        assert result.lane == AudioLane.MUSIC
        assert result.cue == cue
        assert result.source == "library"
        assert result.audio_path.exists()

    @pytest.mark.asyncio
    async def test_play_sfx_returns_audio_result(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")
        result = await backend.play(cue)

        assert isinstance(result, AudioResult)
        assert result.lane == AudioLane.SFX

    @pytest.mark.asyncio
    async def test_play_unresolvable_cue_raises(self, audio_dir, audio_config):
        """Playing a cue that can't resolve should raise FileNotFoundError."""
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.SORROW)
        with pytest.raises(FileNotFoundError):
            await backend.play(cue)

    @pytest.mark.asyncio
    async def test_warm_up_and_shutdown(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        await backend.warm_up()
        await backend.shutdown()

    def test_supports_music_lane(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        assert backend.supports_lane(AudioLane.MUSIC) is True

    def test_supports_sfx_lane(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        assert backend.supports_lane(AudioLane.SFX) is True


# ---------------------------------------------------------------------------
# Integration: resolved path suitable for AudioMixer.play()
# ---------------------------------------------------------------------------


class TestMixerIntegration:
    def test_resolved_path_is_absolute_and_exists(self, audio_dir, audio_config):
        """AudioMixer.play() needs an absolute Path that exists on disk."""
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.COMBAT)
        resolved = backend.resolve(cue)

        assert resolved is not None
        assert resolved.is_absolute()
        assert resolved.exists()
        assert resolved.suffix == ".ogg"

    def test_resolved_sfx_path_is_absolute_and_exists(self, audio_dir, audio_config):
        from sidequest.audio.library_backend import LibraryBackend

        backend = LibraryBackend(audio_config=audio_config, base_path=audio_dir.parent)
        cue = AudioCue(lane=AudioLane.SFX, sfx_id="door_creak")
        resolved = backend.resolve(cue)

        assert resolved is not None
        assert resolved.is_absolute()
        assert resolved.exists()
