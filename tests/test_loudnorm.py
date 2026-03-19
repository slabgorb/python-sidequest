"""Tests for build-time EBU R128 loudnorm normalization.

Story 20-2: Build-time volume normalization
RED phase — these tests define the loudnorm utility and MixerSettings extension.

Tests cover:
  1. MixerSettings model has loudnorm_target_lufs field (default -16.0)
  2. MixerSettings backward compat (no loudnorm_target_lufs field loads fine)
  3. normalize_audio function exists in sidequest.audio.loudnorm
  4. normalize_audio raises FileNotFoundError for missing input
  5. normalize_audio calls FFmpeg with correct two-pass loudnorm args
  6. normalize_audio uses provided target_lufs in FFmpeg command
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from sidequest.genre.models import MixerSettings


# ---------------------------------------------------------------------------
# MixerSettings: loudnorm_target_lufs field
# ---------------------------------------------------------------------------


class TestMixerSettingsLoudnorm:
    """MixerSettings gains a loudnorm_target_lufs field."""

    def test_loudnorm_target_lufs_default(self):
        """Default loudnorm target is -16.0 LUFS."""
        settings = MixerSettings()
        assert settings.loudnorm_target_lufs == -16.0

    def test_loudnorm_target_lufs_type(self):
        """loudnorm_target_lufs is a float."""
        settings = MixerSettings()
        assert isinstance(settings.loudnorm_target_lufs, float)

    def test_loudnorm_target_lufs_custom(self):
        """Can set a custom loudnorm target as a real model field."""
        settings = MixerSettings(loudnorm_target_lufs=-14.0)
        assert settings.loudnorm_target_lufs == -14.0
        # Must be a declared field, not just extra data
        assert "loudnorm_target_lufs" in MixerSettings.model_fields

    def test_backward_compat_without_field(self):
        """MixerSettings loads from dict without loudnorm_target_lufs."""
        data = {
            "music_volume": 0.5,
            "sfx_volume": 0.8,
        }
        settings = MixerSettings(**data)
        assert settings.music_volume == 0.5
        assert settings.loudnorm_target_lufs == -16.0


# ---------------------------------------------------------------------------
# normalize_audio function
# ---------------------------------------------------------------------------


class TestNormalizeAudioExists:
    """normalize_audio is importable from sidequest.audio.loudnorm."""

    def test_import(self):
        """normalize_audio can be imported."""
        from sidequest.audio.loudnorm import normalize_audio

        assert callable(normalize_audio)

    def test_signature_accepts_required_args(self):
        """normalize_audio accepts input_path, output_path, target_lufs."""
        import inspect

        from sidequest.audio.loudnorm import normalize_audio

        sig = inspect.signature(normalize_audio)
        params = list(sig.parameters.keys())
        assert "input_path" in params
        assert "output_path" in params
        assert "target_lufs" in params

    def test_target_lufs_default(self):
        """target_lufs defaults to -16.0."""
        import inspect

        from sidequest.audio.loudnorm import normalize_audio

        sig = inspect.signature(normalize_audio)
        default = sig.parameters["target_lufs"].default
        assert default == -16.0


class TestNormalizeAudioErrors:
    """normalize_audio validates inputs."""

    def test_missing_input_file(self, tmp_path):
        """Raises FileNotFoundError when input does not exist."""
        from sidequest.audio.loudnorm import normalize_audio

        bad_input = tmp_path / "nonexistent.wav"
        output = tmp_path / "out.wav"
        with pytest.raises(FileNotFoundError):
            normalize_audio(bad_input, output)


class TestNormalizeAudioFFmpeg:
    """normalize_audio calls FFmpeg with correct two-pass loudnorm args."""

    @pytest.fixture()
    def audio_file(self, tmp_path):
        """Create a dummy input file."""
        f = tmp_path / "input.wav"
        f.write_bytes(b"\x00" * 1024)
        return f

    @patch("sidequest.audio.loudnorm.subprocess.run")
    def test_two_pass_calls(self, mock_run, audio_file, tmp_path):
        """FFmpeg is called twice (analysis pass + normalization pass)."""
        from sidequest.audio.loudnorm import normalize_audio

        # First call (analysis) returns JSON with loudnorm stats
        analysis_result = MagicMock()
        analysis_result.returncode = 0
        analysis_result.stderr = (
            '[Parsed_loudnorm_0 @ 0x0] '
            '{"input_i": "-20.0", "input_tp": "-1.0", "input_lra": "5.0", '
            '"input_thresh": "-30.0", "target_offset": "0.0"}'
        )
        # Second call (normalization)
        norm_result = MagicMock()
        norm_result.returncode = 0

        mock_run.side_effect = [analysis_result, norm_result]

        output = tmp_path / "output.wav"
        normalize_audio(audio_file, output)

        assert mock_run.call_count == 2

    @patch("sidequest.audio.loudnorm.subprocess.run")
    def test_analysis_pass_uses_loudnorm_filter(self, mock_run, audio_file, tmp_path):
        """First pass uses loudnorm filter with print_format=json."""
        from sidequest.audio.loudnorm import normalize_audio

        analysis_result = MagicMock()
        analysis_result.returncode = 0
        analysis_result.stderr = (
            '[Parsed_loudnorm_0 @ 0x0] '
            '{"input_i": "-20.0", "input_tp": "-1.0", "input_lra": "5.0", '
            '"input_thresh": "-30.0", "target_offset": "0.0"}'
        )
        norm_result = MagicMock()
        norm_result.returncode = 0
        mock_run.side_effect = [analysis_result, norm_result]

        output = tmp_path / "output.wav"
        normalize_audio(audio_file, output)

        first_call_args = mock_run.call_args_list[0]
        cmd = first_call_args[0][0] if first_call_args[0] else first_call_args[1].get("args", [])
        cmd_str = " ".join(str(c) for c in cmd)
        assert "loudnorm" in cmd_str
        assert "print_format=json" in cmd_str

    @patch("sidequest.audio.loudnorm.subprocess.run")
    def test_uses_provided_target_lufs(self, mock_run, audio_file, tmp_path):
        """The target LUFS value appears in the FFmpeg loudnorm filter args."""
        from sidequest.audio.loudnorm import normalize_audio

        analysis_result = MagicMock()
        analysis_result.returncode = 0
        analysis_result.stderr = (
            '[Parsed_loudnorm_0 @ 0x0] '
            '{"input_i": "-20.0", "input_tp": "-1.0", "input_lra": "5.0", '
            '"input_thresh": "-30.0", "target_offset": "0.0"}'
        )
        norm_result = MagicMock()
        norm_result.returncode = 0
        mock_run.side_effect = [analysis_result, norm_result]

        output = tmp_path / "output.wav"
        normalize_audio(audio_file, output, target_lufs=-14.0)

        first_call_args = mock_run.call_args_list[0]
        cmd = first_call_args[0][0] if first_call_args[0] else first_call_args[1].get("args", [])
        cmd_str = " ".join(str(c) for c in cmd)
        assert "I=-14.0" in cmd_str or "i=-14.0" in cmd_str.lower()
