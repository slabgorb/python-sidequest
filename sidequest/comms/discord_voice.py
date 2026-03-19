"""DiscordVoiceAdapter — encodes audio to Opus for Discord voice channels.

Story 20-6: Runtime loudnorm as safety net for un-normalized tracks.
Applies EBU R128 loudnorm filter in the FFmpeg encoding pipeline,
using loudnorm_target_lufs from genre pack MixerSettings.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from sidequest.genre.models import MixerSettings


class DiscordVoiceAdapter:
    """Encodes audio files to Opus with runtime loudnorm normalization."""

    def __init__(self, mixer_settings: MixerSettings | None = None) -> None:
        self._settings = mixer_settings or MixerSettings()

    @property
    def target_lufs(self) -> float:
        return self._settings.loudnorm_target_lufs

    def _encode_opus(self, input_path: Path, output_path: Path) -> Path:
        """Encode audio to Opus with loudnorm filter applied via FFmpeg."""
        lufs = self.target_lufs
        loudnorm_filter = f"loudnorm=I={lufs}:TP=-1.5"

        cmd = [
            "ffmpeg", "-y",
            "-i", str(input_path),
            "-af", loudnorm_filter,
            "-c:a", "libopus",
            "-b:a", "96k",
            str(output_path),
        ]
        subprocess.run(cmd, capture_output=True, text=True, check=True)
        return output_path

    def build_ffmpeg_args(self, input_path: Path, output_path: Path) -> list[str]:
        """Build the FFmpeg command args (useful for testing without running FFmpeg)."""
        lufs = self.target_lufs
        loudnorm_filter = f"loudnorm=I={lufs}:TP=-1.5"

        return [
            "ffmpeg", "-y",
            "-i", str(input_path),
            "-af", loudnorm_filter,
            "-c:a", "libopus",
            "-b:a", "96k",
            str(output_path),
        ]
