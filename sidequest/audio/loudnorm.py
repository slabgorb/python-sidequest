"""Two-pass EBU R128 loudnorm normalization via FFmpeg.

Story 20-2: Build-time volume normalization
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path


def normalize_audio(
    input_path: Path | str,
    output_path: Path | str,
    target_lufs: float = -16.0,
) -> None:
    """Normalize an audio file to a target LUFS using two-pass EBU R128 loudnorm.

    Pass 1: Analyze the input file to measure loudness stats.
    Pass 2: Apply loudnorm filter with measured values for accurate normalization.

    Args:
        input_path: Path to the input audio file.
        output_path: Path for the normalized output file.
        target_lufs: Target integrated loudness in LUFS (default -16.0).

    Raises:
        FileNotFoundError: If input_path does not exist.
        RuntimeError: If an FFmpeg pass fails.
    """
    input_path = Path(input_path)
    output_path = Path(output_path)

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    # Pass 1: Analyze loudness
    analysis_filter = (
        f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11:print_format=json"
    )
    analysis_cmd = [
        "ffmpeg", "-i", str(input_path),
        "-af", analysis_filter,
        "-f", "null", "-",
    ]
    result = subprocess.run(
        analysis_cmd, capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg analysis pass failed: {result.stderr}")

    stats = _parse_loudnorm_stats(result.stderr)

    # Pass 2: Normalize with measured values
    norm_filter = (
        f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11"
        f":measured_I={stats['input_i']}"
        f":measured_TP={stats['input_tp']}"
        f":measured_LRA={stats['input_lra']}"
        f":measured_thresh={stats['input_thresh']}"
        f":offset={stats['target_offset']}"
        f":linear=true"
    )
    norm_cmd = [
        "ffmpeg", "-i", str(input_path),
        "-af", norm_filter,
        "-y", str(output_path),
    ]
    result = subprocess.run(
        norm_cmd, capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg normalization pass failed: {result.stderr}")


def _parse_loudnorm_stats(stderr: str) -> dict[str, str]:
    """Extract loudnorm JSON stats from FFmpeg stderr output."""
    match = re.search(
        r"\[Parsed_loudnorm_0 @ 0x[0-9a-f]+\]\s*(\{.*\})",
        stderr,
        re.DOTALL,
    )
    if not match:
        raise RuntimeError("Could not parse loudnorm stats from FFmpeg output")
    return json.loads(match.group(1))
