"""Tests for LibraryBackend theme resolution.

Story 20-5: LibraryBackend theme resolution
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: When themes exist for a mood, resolves from theme variations via ThemeRotator
  AC2: When no themes but mood_tracks exist, falls back to mood_tracks with ThemeRotator
  AC3: When neither themes nor mood_tracks exist, returns None
  AC4: ThemeRotator receives correct track list from theme family variations
  AC5: Intensity parameter passed through to ThemeRotator.pick()
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from sidequest.audio.library_backend import LibraryBackend
from sidequest.audio.models import AudioCue, AudioLane, MoodCategory
from sidequest.genre.models import AudioConfig, MoodTrack, ThemeFamily, Variation


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_audio_file(base: Path, rel_path: str) -> Path:
    """Create a dummy audio file and return the absolute path."""
    p = base / rel_path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\x00")
    return p


def _music_cue(mood: MoodCategory, intensity: float = 0.5) -> AudioCue:
    return AudioCue(lane=AudioLane.MUSIC, mood=mood, intensity=intensity)


# ---------------------------------------------------------------------------
# AC1: Themes matching mood → resolve from theme variations
# ---------------------------------------------------------------------------


class TestResolveFromThemes:
    """When AudioConfig has themes matching current mood, resolves via ThemeRotator."""

    def test_resolves_from_theme_variations(self, tmp_path: Path):
        _make_audio_file(tmp_path, "audio/combat_full.ogg")
        _make_audio_file(tmp_path, "audio/combat_ambient.ogg")

        config = AudioConfig(
            themes=[
                ThemeFamily(
                    name="Battle",
                    base_prompt="Battle music",
                    mood="combat",
                    variations=[
                        Variation(type="full", path="audio/combat_full.ogg"),
                        Variation(type="ambient", path="audio/combat_ambient.ogg"),
                    ],
                )
            ],
        )
        backend = LibraryBackend(audio_config=config, base_path=tmp_path)
        cue = _music_cue(MoodCategory.COMBAT)

        result = backend.resolve(cue)
        assert result is not None
        assert result.exists()

    def test_theme_resolution_returns_absolute_path(self, tmp_path: Path):
        _make_audio_file(tmp_path, "audio/explore_sparse.ogg")

        config = AudioConfig(
            themes=[
                ThemeFamily(
                    name="Explore",
                    base_prompt="Exploration music",
                    mood="exploration",
                    variations=[
                        Variation(type="sparse", path="audio/explore_sparse.ogg"),
                    ],
                )
            ],
        )
        backend = LibraryBackend(audio_config=config, base_path=tmp_path)
        cue = _music_cue(MoodCategory.EXPLORATION)

        result = backend.resolve(cue)
        assert result is not None
        assert result.is_absolute()

    def test_themes_preferred_over_mood_tracks(self, tmp_path: Path):
        """When both themes and mood_tracks exist for a mood, themes win."""
        _make_audio_file(tmp_path, "audio/combat_theme.ogg")
        _make_audio_file(tmp_path, "audio/combat_legacy.ogg")

        config = AudioConfig(
            themes=[
                ThemeFamily(
                    name="Battle",
                    base_prompt="Battle music",
                    mood="combat",
                    variations=[
                        Variation(type="full", path="audio/combat_theme.ogg"),
                    ],
                )
            ],
            mood_tracks={
                "combat": [MoodTrack(path="audio/combat_legacy.ogg", title="Legacy")],
            },
        )
        backend = LibraryBackend(audio_config=config, base_path=tmp_path)
        cue = _music_cue(MoodCategory.COMBAT)

        # Run multiple times to confirm theme track is always chosen
        results = set()
        for _ in range(10):
            r = backend.resolve(cue)
            assert r is not None
            results.add(r.name)

        # Should only ever resolve the theme track, not legacy mood_tracks
        assert "combat_theme.ogg" in results
        assert "combat_legacy.ogg" not in results


# ---------------------------------------------------------------------------
# AC2: No themes → fall back to mood_tracks
# ---------------------------------------------------------------------------


class TestFallbackToMoodTracks:
    """When no themes but mood_tracks exist, falls back to mood_tracks."""

    def test_fallback_to_mood_tracks(self, tmp_path: Path):
        _make_audio_file(tmp_path, "audio/tavern.ogg")

        config = AudioConfig(
            themes=[],  # no themes
            mood_tracks={
                "tavern": [MoodTrack(path="audio/tavern.ogg", title="Tavern")],
            },
        )
        backend = LibraryBackend(audio_config=config, base_path=tmp_path)
        cue = _music_cue(MoodCategory.TAVERN)

        result = backend.resolve(cue)
        assert result is not None
        assert "tavern.ogg" in result.name

    def test_fallback_when_no_themes_for_mood(self, tmp_path: Path):
        """Themes exist but not for this mood → fall back to mood_tracks."""
        _make_audio_file(tmp_path, "audio/sorrow.ogg")

        config = AudioConfig(
            themes=[
                ThemeFamily(
                    name="Battle",
                    base_prompt="Battle music",
                    mood="combat",
                    variations=[
                        Variation(type="full", path="audio/combat.ogg"),
                    ],
                )
            ],
            mood_tracks={
                "sorrow": [MoodTrack(path="audio/sorrow.ogg", title="Sad")],
            },
        )
        backend = LibraryBackend(audio_config=config, base_path=tmp_path)
        cue = _music_cue(MoodCategory.SORROW)

        result = backend.resolve(cue)
        assert result is not None
        assert "sorrow.ogg" in result.name


# ---------------------------------------------------------------------------
# AC3: Neither themes nor mood_tracks → None
# ---------------------------------------------------------------------------


class TestNoTracksReturnsNone:
    """When neither themes nor mood_tracks exist, returns None."""

    def test_no_themes_no_mood_tracks_returns_none(self, tmp_path: Path):
        config = AudioConfig(themes=[], mood_tracks={})
        backend = LibraryBackend(audio_config=config, base_path=tmp_path)
        cue = _music_cue(MoodCategory.MYSTERY)

        result = backend.resolve(cue)
        assert result is None

    def test_empty_config_returns_none(self, tmp_path: Path):
        config = AudioConfig()
        backend = LibraryBackend(audio_config=config, base_path=tmp_path)
        cue = _music_cue(MoodCategory.TENSION)

        result = backend.resolve(cue)
        assert result is None


# ---------------------------------------------------------------------------
# AC4: ThemeRotator receives correct track list
# ---------------------------------------------------------------------------


class TestRotatorReceivesCorrectTracks:
    """ThemeRotator receives the correct track list from theme family variations."""

    def test_rotator_gets_variation_objects(self, tmp_path: Path):
        _make_audio_file(tmp_path, "audio/combat_full.ogg")
        _make_audio_file(tmp_path, "audio/combat_ambient.ogg")
        _make_audio_file(tmp_path, "audio/combat_sparse.ogg")

        variations = [
            Variation(type="full", path="audio/combat_full.ogg"),
            Variation(type="ambient", path="audio/combat_ambient.ogg"),
            Variation(type="sparse", path="audio/combat_sparse.ogg"),
        ]
        config = AudioConfig(
            themes=[
                ThemeFamily(
                    name="Battle",
                    base_prompt="Battle music",
                    mood="combat",
                    variations=variations,
                )
            ],
        )
        backend = LibraryBackend(audio_config=config, base_path=tmp_path)

        with patch.object(backend._rotator, "pick", wraps=backend._rotator.pick) as mock_pick:
            cue = _music_cue(MoodCategory.COMBAT)
            backend.resolve(cue)

            mock_pick.assert_called_once()
            call_args = mock_pick.call_args
            candidates = call_args[0][0] if call_args[0] else call_args[1].get("candidates")

            # Candidates should be Variation objects with correct paths
            candidate_paths = {c.path for c in candidates}
            assert candidate_paths == {
                "audio/combat_full.ogg",
                "audio/combat_ambient.ogg",
                "audio/combat_sparse.ogg",
            }

    def test_multiple_theme_families_combined(self, tmp_path: Path):
        """When multiple ThemeFamilies match a mood, their variations are combined."""
        _make_audio_file(tmp_path, "audio/combat_a.ogg")
        _make_audio_file(tmp_path, "audio/combat_b.ogg")

        config = AudioConfig(
            themes=[
                ThemeFamily(
                    name="Battle A",
                    base_prompt="Battle music A",
                    mood="combat",
                    variations=[
                        Variation(type="full", path="audio/combat_a.ogg"),
                    ],
                ),
                ThemeFamily(
                    name="Battle B",
                    base_prompt="Battle music B",
                    mood="combat",
                    variations=[
                        Variation(type="ambient", path="audio/combat_b.ogg"),
                    ],
                ),
            ],
        )
        backend = LibraryBackend(audio_config=config, base_path=tmp_path)

        with patch.object(backend._rotator, "pick", wraps=backend._rotator.pick) as mock_pick:
            cue = _music_cue(MoodCategory.COMBAT)
            backend.resolve(cue)

            candidates = mock_pick.call_args[0][0]
            candidate_paths = {c.path for c in candidates}
            assert "audio/combat_a.ogg" in candidate_paths
            assert "audio/combat_b.ogg" in candidate_paths


# ---------------------------------------------------------------------------
# AC5: Intensity parameter passed through to ThemeRotator.pick()
# ---------------------------------------------------------------------------


class TestIntensityPassthrough:
    """Intensity parameter from AudioCue is passed through to ThemeRotator.pick()."""

    def test_low_intensity_passed(self, tmp_path: Path):
        _make_audio_file(tmp_path, "audio/explore.ogg")

        config = AudioConfig(
            themes=[
                ThemeFamily(
                    name="Explore",
                    base_prompt="Exploration",
                    mood="exploration",
                    variations=[
                        Variation(type="ambient", path="audio/explore.ogg"),
                    ],
                )
            ],
        )
        backend = LibraryBackend(audio_config=config, base_path=tmp_path)

        with patch.object(backend._rotator, "pick", wraps=backend._rotator.pick) as mock_pick:
            cue = _music_cue(MoodCategory.EXPLORATION, intensity=0.2)
            backend.resolve(cue)

            mock_pick.assert_called_once()
            call_kwargs = mock_pick.call_args
            intensity_arg = call_kwargs[1].get("intensity") if call_kwargs[1] else call_kwargs[0][1]
            assert intensity_arg == pytest.approx(0.2)

    def test_high_intensity_passed(self, tmp_path: Path):
        _make_audio_file(tmp_path, "audio/combat.ogg")

        config = AudioConfig(
            themes=[
                ThemeFamily(
                    name="Battle",
                    base_prompt="Battle",
                    mood="combat",
                    variations=[
                        Variation(type="full", path="audio/combat.ogg"),
                    ],
                )
            ],
        )
        backend = LibraryBackend(audio_config=config, base_path=tmp_path)

        with patch.object(backend._rotator, "pick", wraps=backend._rotator.pick) as mock_pick:
            cue = _music_cue(MoodCategory.COMBAT, intensity=0.9)
            backend.resolve(cue)

            call_kwargs = mock_pick.call_args
            intensity_arg = call_kwargs[1].get("intensity") if call_kwargs[1] else call_kwargs[0][1]
            assert intensity_arg == pytest.approx(0.9)
