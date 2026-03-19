"""Tests for DiscordVoiceAdapter runtime loudnorm.

Story 20-6: Runtime loudnorm and configurable target.

Acceptance criteria:
  AC1: FFmpeg pipeline includes -af loudnorm=I=-16:TP=-1.5
  AC2: Genre pack with loudnorm_target_lufs: -14 uses -14 LUFS
  AC3: Default -16 LUFS when not configured
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from sidequest.comms.discord_voice import DiscordVoiceAdapter
from sidequest.genre.models import MixerSettings


# ---------------------------------------------------------------------------
# AC1: FFmpeg pipeline includes loudnorm filter
# ---------------------------------------------------------------------------


class TestLoudnormInPipeline:
    """FFmpeg pipeline includes -af loudnorm filter."""

    def test_ffmpeg_args_contain_loudnorm(self):
        adapter = DiscordVoiceAdapter()
        args = adapter.build_ffmpeg_args(Path("in.ogg"), Path("out.opus"))
        assert "-af" in args
        af_idx = args.index("-af")
        assert "loudnorm" in args[af_idx + 1]

    def test_loudnorm_filter_has_target_and_tp(self):
        adapter = DiscordVoiceAdapter()
        args = adapter.build_ffmpeg_args(Path("in.ogg"), Path("out.opus"))
        af_idx = args.index("-af")
        loudnorm = args[af_idx + 1]
        assert "I=-16" in loudnorm
        assert "TP=-1.5" in loudnorm

    def test_encodes_to_opus(self):
        adapter = DiscordVoiceAdapter()
        args = adapter.build_ffmpeg_args(Path("in.ogg"), Path("out.opus"))
        assert "libopus" in args

    @patch("subprocess.run")
    def test_encode_opus_calls_ffmpeg(self, mock_run, tmp_path: Path):
        adapter = DiscordVoiceAdapter()
        in_path = tmp_path / "in.ogg"
        out_path = tmp_path / "out.opus"
        in_path.write_bytes(b"\x00")

        adapter._encode_opus(in_path, out_path)

        mock_run.assert_called_once()
        cmd = mock_run.call_args[0][0]
        assert cmd[0] == "ffmpeg"
        assert "loudnorm" in " ".join(cmd)


# ---------------------------------------------------------------------------
# AC2: Configurable LUFS target from MixerSettings
# ---------------------------------------------------------------------------


class TestConfigurableLufs:
    """Genre pack with loudnorm_target_lufs uses configured value."""

    def test_custom_lufs_in_ffmpeg_args(self):
        settings = MixerSettings(loudnorm_target_lufs=-14.0)
        adapter = DiscordVoiceAdapter(mixer_settings=settings)
        args = adapter.build_ffmpeg_args(Path("in.ogg"), Path("out.opus"))
        af_idx = args.index("-af")
        loudnorm = args[af_idx + 1]
        assert "I=-14" in loudnorm

    def test_target_lufs_property(self):
        settings = MixerSettings(loudnorm_target_lufs=-14.0)
        adapter = DiscordVoiceAdapter(mixer_settings=settings)
        assert adapter.target_lufs == -14.0

    def test_different_lufs_values(self):
        for lufs in [-12.0, -14.0, -18.0, -23.0]:
            settings = MixerSettings(loudnorm_target_lufs=lufs)
            adapter = DiscordVoiceAdapter(mixer_settings=settings)
            args = adapter.build_ffmpeg_args(Path("in.ogg"), Path("out.opus"))
            af_idx = args.index("-af")
            assert f"I={lufs}" in args[af_idx + 1]


# ---------------------------------------------------------------------------
# AC3: Default -16 LUFS when not configured
# ---------------------------------------------------------------------------


class TestDefaultLufs:
    """Default -16 LUFS when MixerSettings not provided."""

    def test_default_target_lufs(self):
        adapter = DiscordVoiceAdapter()
        assert adapter.target_lufs == -16.0

    def test_default_lufs_in_ffmpeg_args(self):
        adapter = DiscordVoiceAdapter()
        args = adapter.build_ffmpeg_args(Path("in.ogg"), Path("out.opus"))
        af_idx = args.index("-af")
        assert "I=-16" in args[af_idx + 1]

    def test_default_mixer_settings_used(self):
        adapter = DiscordVoiceAdapter(mixer_settings=None)
        assert adapter.target_lufs == -16.0
