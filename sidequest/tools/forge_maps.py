"""Generate world maps for all worlds in a genre pack via the renderer daemon.

Usage:
    python -m sidequest.tools.forge_maps --genre low_fantasy
    python -m sidequest.tools.forge_maps --genre low_fantasy --world shattered_reach
    python -m sidequest.tools.forge_maps --genre all --resolution 2048
    python -m sidequest.tools.forge_maps --dry-run --genre elemental_harmony
"""

from __future__ import annotations

import asyncio
import hashlib
import sys
from pathlib import Path

import click
from rich.console import Console

from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import CartographyConfig, VisualStyle
from sidequest.media.daemon_client import DaemonClient
from sidequest.media.protocol import WorkerRequest

console = Console()
DAEMON_SOCKET = Path("/tmp/sidequest-renderer.sock")


def compose_map_prompt(
    cartography: CartographyConfig,
    visual_style: VisualStyle | None = None,
    legends_context: str = "",
) -> str:
    """Build a rich, detailed map generation prompt."""
    parts: list[str] = []

    # Map style from cartography or visual style
    style = cartography.map_style or "fantasy world map, detailed cartography"
    parts.append(style)

    # Add visual style hints if available
    if visual_style and visual_style.positive_suffix:
        parts.append(visual_style.positive_suffix)

    # World name
    parts.append(f"A detailed map of {cartography.world_name}.")

    # Regions with descriptions
    if cartography.regions:
        region_descs = []
        for region in cartography.regions.values():
            region_descs.append(f"{region.name}: {region.description}")
        parts.append("Regions shown: " + "; ".join(region_descs) + ".")

    # Routes
    if cartography.routes:
        route_names = [r.name for r in cartography.routes]
        parts.append("Roads and paths: " + ", ".join(route_names) + ".")

    # Legends context (terrain scars from deep history)
    if legends_context:
        parts.append(f"Notable landmarks: {legends_context}")

    # Quality hints
    parts.append(
        "Highly detailed, labeled regions, compass rose, "
        "ornate border, professional cartography, masterwork quality."
    )

    return " ".join(parts)


def compute_seed(world_name: str) -> int:
    """Deterministic seed from world name."""
    digest = hashlib.sha256(f"map_{world_name}".encode()).hexdigest()
    return int(digest[:8], 16)


async def generate_map_via_daemon(
    prompt: str,
    seed: int,
    output_path: Path,
    resolution: int = 2048,
) -> dict:
    """Generate a map image via the renderer daemon."""
    client = DaemonClient(DAEMON_SOCKET)
    await client.start()

    try:
        console.print(f"  Generating {resolution}x{resolution} map...")
        console.print(f"  Seed: {seed}")

        resp = await client.send(WorkerRequest(
            method="render",
            params={
                "tier": "cartography",
                "prompt": prompt,
                "seed": seed,
                "width": resolution,
                "height": resolution,
                "steps": 35,  # More steps for higher quality at large res
            },
            timeout=600,  # 10 minutes for high-res
        ))

        if resp.error is not None:
            raise RuntimeError(f"Map generation failed: {resp.error.message}")

        # Copy result to output path
        result_path = Path(resp.result.get("image_path", ""))
        if result_path.exists():
            output_path.parent.mkdir(parents=True, exist_ok=True)
            import shutil
            shutil.copy2(result_path, output_path)
            console.print(f"  Saved: {output_path} ({output_path.stat().st_size // 1024}KB)")

        return resp.result
    finally:
        await client.stop()


@click.command()
@click.option("--genre", required=True, help="Genre pack name or 'all'")
@click.option("--world", default=None, help="Specific world (default: all worlds)")
@click.option("--resolution", default=2048, type=int, help="Map resolution (default: 2048)")
@click.option("--dry-run", is_flag=True, help="Show prompts without generating")
def cli(genre: str, world: str | None, resolution: int, dry_run: bool):
    """Generate world maps for genre pack worlds."""
    loader = GenrePackLoader()

    if genre == "all":
        genre_names = loader.list_packs()
    else:
        genre_names = [genre]

    for genre_name in genre_names:
        console.print(f"\n[bold cyan]Genre: {genre_name}[/bold cyan]")

        worlds = loader.list_worlds(genre_name)
        if not worlds:
            console.print("  No worlds found.")
            continue

        if world:
            worlds = [w for w in worlds if w == world]

        for world_name in worlds:
            console.print(f"\n  [bold]World: {world_name}[/bold]")

            try:
                pack = loader.load(genre_name, world=world_name)
            except Exception as e:
                console.print(f"  [red]Failed to load: {e}[/red]")
                continue

            if pack.cartography is None:
                console.print("  No cartography — skipping map.")
                continue

            # Build legends context from world legends if available
            legends_context = ""
            world_dir = loader.base_dir / genre_name / "worlds" / world_name
            legends_file = world_dir / "legends.yaml"
            if legends_file.exists():
                import yaml
                legends_data = yaml.safe_load(legends_file.read_text())
                if isinstance(legends_data, list):
                    scars = []
                    for leg in legends_data:
                        for scar in leg.get("terrain_scars", []):
                            scars.append(f"{scar.get('name', '')}: {scar.get('description', '')}")
                    if scars:
                        legends_context = "; ".join(scars[:5])

            prompt = compose_map_prompt(
                pack.cartography,
                visual_style=pack.visual_style,
                legends_context=legends_context,
            )

            seed = compute_seed(world_name)
            output_path = world_dir / "maps" / "world_map.png"

            if dry_run:
                console.print(f"  Prompt: {prompt[:200]}...")
                console.print(f"  Seed: {seed}")
                console.print(f"  Output: {output_path}")
                console.print(f"  Resolution: {resolution}x{resolution}")
                continue

            try:
                asyncio.run(generate_map_via_daemon(
                    prompt, seed, output_path, resolution=resolution,
                ))
            except Exception as e:
                console.print(f"  [red]Generation failed: {e}[/red]")
                console.print("  [yellow]Ensure renderer daemon is running with Flux loaded.[/yellow]")


if __name__ == "__main__":
    cli()
