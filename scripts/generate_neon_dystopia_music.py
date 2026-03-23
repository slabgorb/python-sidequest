"""Generate Neon Dystopia mood tracks using ACE-Step daemon.

Synthwave, industrial, cyber-ambience — cyberpunk atmosphere.
Generates all variation types per mood.

Usage:
    python scripts/generate_neon_dystopia_music.py
"""
import asyncio
import hashlib
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sidequest.audio.loudnorm import normalize_audio
from sidequest.media.daemon_client import DaemonClient
from sidequest.media.protocol import WorkerRequest

DAEMON_SOCKET = Path("/tmp/sidequest-renderer.sock")

# Neon Dystopia moods: (name, prompt, duration_seconds, count)
MOODS = [
    ("exploration", "synthwave, neon, dark ambient, rain, city streets, blade runner, pulsing synth bass, atmospheric, nocturnal, cyberpunk", 60, 3),
    ("combat", "industrial, aggressive synth, distorted bass, fast tempo, combat, cyberpunk, metallic percussion, intense, electronic, dark", 60, 3),
    ("tension", "dark ambient, low drone, digital interference, suspense, hacking, cyber threat, minimal, ominous pulse, eerie, glitch", 60, 3),
    ("rest", "lo-fi synth, ambient pads, gentle, peaceful, rooftop dawn, warm synth, reflective, cyberpunk calm, slow, atmospheric", 60, 2),
    ("cyberspace", "digital, glitch, fast arpeggios, trance, virtual reality, data streams, electronic, pulsing, crystalline, matrix", 60, 3),
    ("club", "darkwave, dance, heavy bass, synth, nightclub, neon, industrial dance, electronic, 128 bpm, driving, cyberpunk club", 60, 3),
    ("chase", "high tempo synthwave, pursuit, driving bass, urgent, highway, vehicles, cyberpunk chase, fast, relentless, adrenaline", 60, 2),
    ("corporate", "cold ambient, glass and steel, corporate, elevator dystopia, clean synth, minimal, sterile, oppressive calm, boardroom", 60, 2),
]

VARIATION_SUFFIXES = {
    "full": "full arrangement, complete orchestration, all instruments, rich, layered, dynamic",
    "ambient": "ambient, reverb, pads, stripped, minimal, atmospheric, slow",
    "sparse": "sparse, minimalist, solo instrument, space, silence, delicate, bare",
    "tension_build": "building tension, rising, crescendo, layered, intensifying",
    "resolution": "resolution, release, calm after storm, settling, peaceful conclusion, exhale",
    "overture": "overture, grand opening, introduction, establishing, sweeping, cinematic",
}


def compute_seed(theme_name: str, variation_type: str) -> int:
    key = f"neon_dystopia+{theme_name}+{variation_type}"
    digest = hashlib.sha256(key.encode()).hexdigest()
    return int(digest[:8], 16)


def wav_to_ogg(wav_path: Path, ogg_path: Path):
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(wav_path), "-c:a", "libvorbis", "-q:a", "4", str(ogg_path)],
        capture_output=True,
    )
    if ogg_path.exists():
        wav_path.unlink()
        print(f"  Converted to: {ogg_path.name} ({ogg_path.stat().st_size // 1024}KB)")


async def generate_track(client, mood_name, prompt, duration, seed, output_path):
    print(f"\n  Generating: {output_path.name}")
    print(f"  Prompt: {prompt[:80]}...")
    print(f"  Duration: {duration}s, Seed: {seed}")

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


async def main():
    output = Path("genre_packs/neon_dystopia/audio/music")
    output.mkdir(parents=True, exist_ok=True)

    print("Connecting to daemon...")
    client = DaemonClient(DAEMON_SOCKET)
    await client.start()
    print("Connected.\n")

    try:
        for mood_name, prompt, duration, count in MOODS:
            print(f"\n{'=' * 60}")
            print(f"MOOD: {mood_name} (Neon Dystopia)")
            print(f"{'=' * 60}")

            for var_type, var_suffix in VARIATION_SUFFIXES.items():
                full_prompt = f"{prompt}, {var_suffix}"
                seed = compute_seed(mood_name, var_type)
                wav_path = output / f"{mood_name}_{var_type}.wav"
                ogg_path = output / f"{mood_name}_{var_type}.ogg"

                if ogg_path.exists():
                    print(f"  Skipping {ogg_path.name} (already exists)")
                    continue

                await generate_track(client, mood_name, full_prompt, duration, seed, wav_path)

                # Convert and normalize
                if wav_path.exists():
                    try:
                        normalize_audio(wav_path, wav_path)
                    except Exception as e:
                        print(f"  Loudnorm failed: {e}")
                    wav_to_ogg(wav_path, ogg_path)

    finally:
        await client.stop()

    print(f"\n{'=' * 60}")
    print(f"Done! Neon Dystopia tracks in {output}")


if __name__ == "__main__":
    asyncio.run(main())
