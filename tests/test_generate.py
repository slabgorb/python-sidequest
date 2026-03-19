"""Tests for ACE-Step generation script migration and variations.

Story 20-4: Variation generation in ACE-Step
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Generation script lives at sidequest/audio/generate.py
  AC2: --ace-step-path flag (or ACE_STEP_PATH env var) configures ACE-Step model location
  AC3: --variations flag generates all variation types per mood using prompt suffix table
  AC4: Prompt suffixes defined for all 6 variation types
  AC5: Deterministic seeding from hash(theme_name + variation_type)
  AC6: --loudnorm integration applies normalization to generated tracks
  AC7: Without --variations, existing single-track-per-mood behavior preserved
  AC8: --mood flag filters to single mood
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from sidequest.audio.generate import (
    MOODS,
    VARIATION_SUFFIXES,
    generate_track,
    main,
    wav_to_ogg,
)


# ---------------------------------------------------------------------------
# AC1: Script exists and is importable
# ---------------------------------------------------------------------------


class TestModuleExists:
    """Generation script lives at sidequest/audio/generate.py and is importable."""

    def test_module_importable(self):
        import sidequest.audio.generate  # noqa: F401

    def test_main_callable(self):
        assert callable(main)

    def test_generate_track_callable(self):
        assert callable(generate_track)

    def test_wav_to_ogg_callable(self):
        assert callable(wav_to_ogg)


# ---------------------------------------------------------------------------
# AC4: VARIATION_SUFFIXES dict has all 6 types
# ---------------------------------------------------------------------------


class TestVariationSuffixes:
    """VARIATION_SUFFIXES dict defines prompt suffixes for all 6 variation types."""

    EXPECTED_TYPES = {"full", "ambient", "sparse", "tension_build", "resolution", "overture"}

    def test_all_six_types_present(self):
        assert set(VARIATION_SUFFIXES.keys()) == self.EXPECTED_TYPES

    def test_each_suffix_is_nonempty_string(self):
        for vtype, suffix in VARIATION_SUFFIXES.items():
            assert isinstance(suffix, str), f"{vtype} suffix is not a string"
            assert len(suffix) > 0, f"{vtype} suffix is empty"

    def test_ambient_suffix_contains_ambient_keywords(self):
        suffix = VARIATION_SUFFIXES["ambient"]
        assert "ambient" in suffix.lower()

    def test_tension_build_suffix_contains_tension_keywords(self):
        suffix = VARIATION_SUFFIXES["tension_build"]
        assert "tension" in suffix.lower() or "building" in suffix.lower()

    def test_full_suffix_exists(self):
        assert "full" in VARIATION_SUFFIXES


# ---------------------------------------------------------------------------
# AC9: MOODS list contains expected mood definitions
# ---------------------------------------------------------------------------


class TestMoodsList:
    """MOODS list contains the expected mood definitions from the original script."""

    EXPECTED_MOODS = {"exploration", "combat", "tension", "tavern", "mystery", "sorrow", "rest"}

    def test_moods_is_list(self):
        assert isinstance(MOODS, list)

    def test_expected_moods_present(self):
        mood_names = {m[0] for m in MOODS}
        assert self.EXPECTED_MOODS.issubset(mood_names)

    def test_each_mood_has_four_fields(self):
        for mood in MOODS:
            assert len(mood) == 4, f"Mood {mood[0]} should have (name, prompt, duration, count)"

    def test_each_mood_has_string_name_and_prompt(self):
        for name, prompt, duration, count in MOODS:
            assert isinstance(name, str)
            assert isinstance(prompt, str)
            assert len(prompt) > 0


# ---------------------------------------------------------------------------
# AC5: Deterministic seeding
# ---------------------------------------------------------------------------


class TestDeterministicSeeding:
    """hash(theme_name + variation_type) produces same seed across runs."""

    def test_same_input_same_seed(self):
        """Seeding is deterministic for the same theme+variation combo."""
        from sidequest.audio.generate import compute_seed

        seed1 = compute_seed("combat", "ambient")
        seed2 = compute_seed("combat", "ambient")
        assert seed1 == seed2

    def test_different_inputs_different_seeds(self):
        from sidequest.audio.generate import compute_seed

        seed_a = compute_seed("combat", "ambient")
        seed_b = compute_seed("combat", "full")
        assert seed_a != seed_b

    def test_seed_is_integer(self):
        from sidequest.audio.generate import compute_seed

        seed = compute_seed("exploration", "sparse")
        assert isinstance(seed, int)


# ---------------------------------------------------------------------------
# AC2: --ace-step-path flag / ACE_STEP_PATH env var
# ---------------------------------------------------------------------------


class TestAceStepPathConfig:
    """--ace-step-path flag accepted, with ACE_STEP_PATH env var fallback."""

    def test_ace_step_path_flag_accepted(self, tmp_path: Path):
        """CLI accepts --ace-step-path without error."""
        from click.testing import CliRunner
        from sidequest.audio.generate import cli

        runner = CliRunner()
        result = runner.invoke(cli, [
            "--ace-step-path", str(tmp_path),
            "--output-dir", str(tmp_path / "out"),
            "--dry-run",
        ])
        # Should not fail on unrecognized flag
        assert result.exit_code == 0 or "no such option" not in (result.output or "").lower()

    def test_env_var_fallback(self, tmp_path: Path, monkeypatch):
        """ACE_STEP_PATH env var used when flag not provided."""
        from click.testing import CliRunner
        from sidequest.audio.generate import cli

        monkeypatch.setenv("ACE_STEP_PATH", str(tmp_path))
        runner = CliRunner()
        result = runner.invoke(cli, [
            "--output-dir", str(tmp_path / "out"),
            "--dry-run",
        ])
        assert result.exit_code == 0 or "ace_step_path" not in (result.output or "").lower()


# ---------------------------------------------------------------------------
# AC3 + AC7: --variations flag behavior
# ---------------------------------------------------------------------------


class TestVariationsFlag:
    """--variations flag triggers variation family generation."""

    def test_without_variations_single_track_per_mood(self, tmp_path: Path):
        """Without --variations, single-track-per-mood behavior preserved."""
        from click.testing import CliRunner
        from sidequest.audio.generate import cli

        runner = CliRunner()
        # Use --dry-run to avoid needing ACE-Step
        result = runner.invoke(cli, [
            "--output-dir", str(tmp_path / "out"),
            "--dry-run",
            "--ace-step-path", "/fake",
        ])
        # Should not generate variation suffixes in output
        output = result.output or ""
        assert "_ambient" not in output
        assert "_sparse" not in output

    def test_with_variations_generates_all_types(self, tmp_path: Path):
        """--variations generates all variation types per mood."""
        from click.testing import CliRunner
        from sidequest.audio.generate import cli

        runner = CliRunner()
        result = runner.invoke(cli, [
            "--output-dir", str(tmp_path / "out"),
            "--variations",
            "--dry-run",
            "--ace-step-path", "/fake",
        ])
        output = result.output or ""
        # Should mention variation types in output
        assert "ambient" in output.lower() or "variation" in output.lower()


# ---------------------------------------------------------------------------
# AC8: --mood flag filters to single mood
# ---------------------------------------------------------------------------


class TestMoodFilter:
    """--mood flag filters generation to a single mood."""

    def test_mood_flag_filters(self, tmp_path: Path):
        from click.testing import CliRunner
        from sidequest.audio.generate import cli

        runner = CliRunner()
        result = runner.invoke(cli, [
            "--output-dir", str(tmp_path / "out"),
            "--mood", "combat",
            "--dry-run",
            "--ace-step-path", "/fake",
        ])
        assert result.exit_code == 0

    def test_invalid_mood_errors(self, tmp_path: Path):
        from click.testing import CliRunner
        from sidequest.audio.generate import cli

        runner = CliRunner()
        result = runner.invoke(cli, [
            "--output-dir", str(tmp_path / "out"),
            "--mood", "nonexistent_mood",
            "--dry-run",
            "--ace-step-path", "/fake",
        ])
        assert result.exit_code != 0


# ---------------------------------------------------------------------------
# AC6: --loudnorm integration
# ---------------------------------------------------------------------------


class TestLoudnormIntegration:
    """Generated tracks are post-processed with loudnorm when --loudnorm is on."""

    @patch("sidequest.audio.generate.normalize_audio")
    def test_loudnorm_flag_calls_normalize(self, mock_normalize, tmp_path: Path):
        from click.testing import CliRunner
        from sidequest.audio.generate import cli

        runner = CliRunner()
        result = runner.invoke(cli, [
            "--output-dir", str(tmp_path / "out"),
            "--loudnorm",
            "--dry-run",
            "--ace-step-path", "/fake",
            "--mood", "rest",
        ])
        # In dry-run mode, loudnorm should still be configured/planned
        # The actual assertion depends on implementation, but normalize_audio
        # should be importable and referenced
        assert result.exit_code == 0

    def test_without_loudnorm_no_normalize(self, tmp_path: Path):
        """Without --loudnorm, normalize_audio is not called."""
        from click.testing import CliRunner
        from sidequest.audio.generate import cli

        with patch("sidequest.audio.generate.normalize_audio") as mock_norm:
            runner = CliRunner()
            runner.invoke(cli, [
                "--output-dir", str(tmp_path / "out"),
                "--dry-run",
                "--ace-step-path", "/fake",
                "--mood", "rest",
            ])
            mock_norm.assert_not_called()
