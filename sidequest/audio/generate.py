"""Generate fantasy RPG mood tracks for SideQuest using ACE-Step.

Story 20-4: Variation generation in ACE-Step
Story 23-13: Default path now uses daemon_client for music generation.

Uses the unified renderer daemon by default. Falls back to direct ACE-Step
pipeline loading with --local flag for offline/standalone generation.

Usage:
    python -m sidequest.audio.generate --output-dir /path/to/output
    python -m sidequest.audio.generate --output-dir /path/to/output --local --ace-step-path /path/to/ACE-Step
    python -m sidequest.audio.generate --output-dir /path/to/output --variations --loudnorm
"""

from __future__ import annotations

import asyncio
import hashlib
import subprocess
import sys
from pathlib import Path

import click

from sidequest.audio.loudnorm import normalize_audio
from sidequest.media.daemon_client import DaemonClient
from sidequest.media.protocol import WorkerRequest

# Default daemon socket path
DAEMON_SOCKET = Path("/tmp/sidequest-renderer.sock")

# Mood definitions: (filename_prefix, prompt, duration_seconds, count)
MOODS = [
    ("exploration", "medieval fantasy, orchestral, ambient, lute, flute, gentle, wandering, open world, adventure, warm", 60, 3),
    ("combat", "epic battle music, orchestral, drums, brass, intense, fast tempo, war, swords, heroic, dramatic", 60, 3),
    ("tension", "dark ambient, suspense, low strings, ominous, dungeon, creeping, minor key, foreboding, quiet menace", 60, 3),
    ("tavern", "medieval tavern, lute, fiddle, acoustic, folk, cheerful, drinking song, warm, cozy, lively", 60, 2),
    ("mystery", "mysterious, ethereal, harp, bells, curious, magical, wonder, puzzle, enchanted, atmospheric", 60, 2),
    ("sorrow", "melancholic, cello, piano, slow, sad, loss, funeral, somber, gentle, reflective", 60, 1),
    ("rest", "peaceful, calm, acoustic guitar, night, campfire, stars, gentle, sleep, lullaby, soft", 60, 2),
]

# Prompt suffixes for each variation type
VARIATION_SUFFIXES = {
    "full": "full arrangement, complete orchestration, all instruments, rich, layered, dynamic",
    "ambient": "ambient, reverb, pads, stripped, minimal, atmospheric, slow",
    "sparse": "sparse, minimalist, solo instrument, space, silence, delicate, bare",
    "tension_build": "building tension, rising, crescendo, layered, intensifying",
    "resolution": "resolution, release, calm after storm, settling, peaceful conclusion, exhale",
    "overture": "overture, grand opening, introduction, establishing, sweeping, cinematic",
}


def compute_seed(theme_name: str, variation_type: str) -> int:
    """Deterministic seed from theme name and variation type.

    Uses SHA-256 hash for cross-run reproducibility (Python's built-in hash()
    is randomized by default via PYTHONHASHSEED).
    """
    key = f"{theme_name}+{variation_type}"
    digest = hashlib.sha256(key.encode()).hexdigest()
    return int(digest[:8], 16)


# Production quality settings
PRODUCTION_INFER_STEP = 100
PRODUCTION_DURATION = 120
DEFAULT_INFER_STEP = 60
DEFAULT_DURATION = 60


def generate_track(
    pipeline,
    mood_name: str,
    prompt: str,
    duration: float,
    seed: int,
    output_path: Path,
    *,
    infer_step: int = DEFAULT_INFER_STEP,
):
    """Generate a single track via direct pipeline and save as WAV."""
    click.echo(f"\n  Generating: {output_path.name}")
    click.echo(f"  Prompt: {prompt}")
    click.echo(f"  Duration: {duration}s, Seed: {seed}, Steps: {infer_step}")

    result = pipeline(
        audio_duration=duration,
        prompt=prompt,
        lyrics="[inst]",
        infer_step=infer_step,
        guidance_scale=15,
        scheduler_type="euler",
        cfg_type="apg",
        omega_scale=10,
        manual_seeds=str(seed),
        guidance_interval=0.5,
        guidance_interval_decay=0,
        min_guidance_scale=3,
        use_erg_tag=True,
        use_erg_lyric=False,
        use_erg_diffusion=True,
        oss_steps="",
        guidance_scale_text=0.0,
        guidance_scale_lyric=0.0,
        save_path=str(output_path),
    )
    return result


async def generate_track_via_daemon(
    client: DaemonClient,
    mood_name: str,
    prompt: str,
    duration: float,
    seed: int,
    output_path: Path,
) -> dict:
    """Generate a single track via the unified daemon."""
    click.echo(f"\n  Generating (daemon): {output_path.name}")
    click.echo(f"  Prompt: {prompt}")
    click.echo(f"  Duration: {duration}s, Seed: {seed}")

    resp = await client.send(WorkerRequest(
        method="render",
        params={
            "tier": "music",
            "prompt": prompt,
            "duration": int(duration),
            "seed": seed,
        },
        timeout=900,
    ))

    if resp.error is not None:
        raise RuntimeError(f"Daemon music generation failed: {resp.error.message}")

    return resp.result


def wav_to_ogg(wav_path: Path, ogg_path: Path):
    """Convert WAV to OGG using ffmpeg."""
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(wav_path), "-c:a", "libvorbis", "-q:a", "4", str(ogg_path)],
        capture_output=True,
    )
    if ogg_path.exists():
        wav_path.unlink()
        click.echo(f"  Converted to: {ogg_path.name} ({ogg_path.stat().st_size // 1024}KB)")


@click.command()
@click.option("--ace-step-path", type=str, default=None, envvar="ACE_STEP_PATH",
              help="Path to ACE-Step installation (or set ACE_STEP_PATH env var)")
@click.option("--output-dir", type=str, required=True, help="Output directory for OGG files")
@click.option("--mood", type=str, default=None, help="Generate only this mood (default: all)")
@click.option("--variations", is_flag=True, default=False,
              help="Generate all variation types per mood")
@click.option("--loudnorm", "apply_loudnorm", is_flag=True, default=False,
              help="Apply EBU R128 loudnorm normalization to generated tracks")
@click.option("--dry-run", is_flag=True, default=False,
              help="Print what would be generated without running ACE-Step")
@click.option("--cpu-offload", is_flag=True, default=False,
              help="Use CPU offloading for low VRAM")
@click.option("--local", is_flag=True, default=False,
              help="Load ACE-Step pipeline directly instead of using daemon")
@click.option("--production", is_flag=True, default=False,
              help="Production quality: infer_step=100, duration=120s (slower, higher quality)")
def cli(ace_step_path, output_dir, mood, variations, apply_loudnorm, dry_run, cpu_offload, local, production):
    """Generate fantasy RPG mood tracks for SideQuest using ACE-Step."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    # Filter moods
    moods_to_generate = MOODS
    if mood:
        moods_to_generate = [m for m in MOODS if m[0] == mood]
        if not moods_to_generate:
            available = [m[0] for m in MOODS]
            raise click.ClickException(f"Unknown mood: {mood}. Available: {available}")

    # Apply production quality overrides
    if production:
        click.echo("[bold magenta]Production mode: infer_step=100, duration=120s[/bold magenta]")
        moods_to_generate = [
            (name, prompt, PRODUCTION_DURATION, count)
            for name, prompt, _dur, count in moods_to_generate
        ]

    if dry_run:
        _dry_run(moods_to_generate, variations, apply_loudnorm, output, production=production)
        return

    if local:
        _run_local(ace_step_path, moods_to_generate, variations, apply_loudnorm, cpu_offload, output, production=production)
    else:
        asyncio.run(_run_daemon(moods_to_generate, variations, apply_loudnorm, output, production=production))


def _run_local(ace_step_path, moods_to_generate, variations, apply_loudnorm, cpu_offload, output, *, production=False):
    """Generate tracks using direct ACE-Step pipeline (--local mode)."""
    if ace_step_path:
        sys.path.insert(0, ace_step_path)

    from acestep.pipeline_ace_step import ACEStepPipeline

    click.echo("Loading ACE-Step pipeline (local mode)...")
    pipeline = ACEStepPipeline(
        checkpoint_dir=ace_step_path or "",
        dtype="float32",
        torch_compile=False,
        cpu_offload=cpu_offload,
        overlapped_decode=False,
    )
    click.echo("Pipeline ready.\n")

    base_seed = 42
    for mood_name, prompt, duration, count in moods_to_generate:
        click.echo(f"\n{'=' * 60}")
        click.echo(f"MOOD: {mood_name}")
        click.echo(f"{'=' * 60}")

        if variations:
            _generate_variations(pipeline, mood_name, prompt, duration, output, apply_loudnorm)
        else:
            _generate_standard(pipeline, mood_name, prompt, duration, count, base_seed, output, apply_loudnorm)

    click.echo(f"\n{'=' * 60}")
    click.echo(f"Done! Generated tracks in {output}")


async def _run_daemon(moods_to_generate, variations, apply_loudnorm, output, *, production=False):
    """Generate tracks using the unified renderer daemon (default mode)."""
    click.echo("Connecting to daemon for music generation...")
    client = DaemonClient(DAEMON_SOCKET)
    await client.start()
    click.echo("Connected to daemon.\n")

    try:
        base_seed = 42
        for mood_name, prompt, duration, count in moods_to_generate:
            click.echo(f"\n{'=' * 60}")
            click.echo(f"MOOD: {mood_name}")
            click.echo(f"{'=' * 60}")

            if variations:
                await _generate_variations_daemon(client, mood_name, prompt, duration, output, apply_loudnorm)
            else:
                await _generate_standard_daemon(client, mood_name, prompt, duration, count, base_seed, output, apply_loudnorm)
    finally:
        await client.stop()

    click.echo(f"\n{'=' * 60}")
    click.echo(f"Done! Generated tracks in {output}")


async def _generate_variations_daemon(client, mood_name, base_prompt, duration, output, apply_loudnorm):
    """Generate all variation types for a mood via daemon."""
    for vtype, suffix in VARIATION_SUFFIXES.items():
        seed = compute_seed(mood_name, vtype)
        prompt = f"{base_prompt}, {suffix}"
        ogg_name = f"{mood_name}_{vtype}.ogg"
        ogg_path = output / ogg_name

        result = await generate_track_via_daemon(client, mood_name, prompt, duration, seed, ogg_path)
        # Daemon returns the audio_path — copy/convert if needed
        audio_path = Path(result.get("audio_path", ""))
        if audio_path.exists() and audio_path.suffix == ".wav":
            wav_to_ogg(audio_path, ogg_path)
        elif audio_path.exists():
            import shutil
            shutil.copy2(audio_path, ogg_path)

        if apply_loudnorm and ogg_path.exists():
            norm_path = output / f"{mood_name}_{vtype}_norm.ogg"
            normalize_audio(ogg_path, norm_path)
            norm_path.replace(ogg_path)


async def _generate_standard_daemon(client, mood_name, prompt, duration, count, base_seed, output, apply_loudnorm):
    """Generate standard (non-variation) tracks for a mood via daemon."""
    for i in range(count):
        seed = base_seed + int(hashlib.sha256(f"{mood_name}_{i}".encode()).hexdigest()[:8], 16) % 10000
        suffix = f"_{i + 2}" if i > 0 else ""
        ogg_name = f"{mood_name}{suffix}.ogg"
        ogg_path = output / ogg_name

        result = await generate_track_via_daemon(client, mood_name, prompt, duration, seed, ogg_path)
        audio_path = Path(result.get("audio_path", ""))
        if audio_path.exists() and audio_path.suffix == ".wav":
            wav_to_ogg(audio_path, ogg_path)
        elif audio_path.exists():
            import shutil
            shutil.copy2(audio_path, ogg_path)

        if apply_loudnorm and ogg_path.exists():
            norm_path = output / f"{mood_name}{suffix}_norm.ogg"
            normalize_audio(ogg_path, norm_path)
            norm_path.replace(ogg_path)


def _dry_run(moods, variations_flag, apply_loudnorm, output, *, production=False):
    """Print generation plan without running ACE-Step."""
    mode = "PRODUCTION" if production else "STANDARD"
    click.echo(f"DRY RUN ({mode}) — no tracks will be generated\n")
    for mood_name, prompt, duration, count in moods:
        click.echo(f"MOOD: {mood_name}")
        if variations_flag:
            for vtype, suffix in VARIATION_SUFFIXES.items():
                seed = compute_seed(mood_name, vtype)
                fname = f"{mood_name}_{vtype}.ogg"
                click.echo(f"  variation: {vtype} → {fname} (seed={seed})")
                click.echo(f"    prompt: {prompt}, {suffix}")
        else:
            for i in range(count):
                suffix = f"_{i + 2}" if i > 0 else ""
                fname = f"{mood_name}{suffix}.ogg"
                click.echo(f"  track: {fname}")
        if apply_loudnorm:
            click.echo("  loudnorm: enabled")
    click.echo(f"\nOutput: {output}")


def _generate_variations(pipeline, mood_name, base_prompt, duration, output, apply_loudnorm):
    """Generate all variation types for a mood."""
    for vtype, suffix in VARIATION_SUFFIXES.items():
        seed = compute_seed(mood_name, vtype)
        prompt = f"{base_prompt}, {suffix}"
        wav_name = f"{mood_name}_{vtype}.wav"
        ogg_name = f"{mood_name}_{vtype}.ogg"
        wav_path = output / wav_name
        ogg_path = output / ogg_name

        generate_track(pipeline, mood_name, prompt, duration, seed, wav_path)
        wav_to_ogg(wav_path, ogg_path)

        if apply_loudnorm and ogg_path.exists():
            norm_path = output / f"{mood_name}_{vtype}_norm.ogg"
            normalize_audio(ogg_path, norm_path)
            norm_path.replace(ogg_path)


def _generate_standard(pipeline, mood_name, prompt, duration, count, base_seed, output, apply_loudnorm):
    """Generate standard (non-variation) tracks for a mood."""
    for i in range(count):
        seed = base_seed + int(hashlib.sha256(f"{mood_name}_{i}".encode()).hexdigest()[:8], 16) % 10000
        suffix = f"_{i + 2}" if i > 0 else ""
        wav_name = f"{mood_name}{suffix}.wav"
        ogg_name = f"{mood_name}{suffix}.ogg"
        wav_path = output / wav_name
        ogg_path = output / ogg_name

        generate_track(pipeline, mood_name, prompt, duration, seed, wav_path)
        wav_to_ogg(wav_path, ogg_path)

        if apply_loudnorm and ogg_path.exists():
            norm_path = output / f"{mood_name}{suffix}_norm.ogg"
            normalize_audio(ogg_path, norm_path)
            norm_path.replace(ogg_path)


def main():
    """Entry point for the generation script."""
    cli()


if __name__ == "__main__":
    main()
