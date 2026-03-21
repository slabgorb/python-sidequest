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
    """Build a cartographic map prompt.

    Deliberately does NOT blend visual_style — that produces landscape
    paintings. Maps need top-down cartographic framing.
    """
    parts: list[str] = []

    # Map style FIRST — T5 encoder weights early tokens more heavily
    style = cartography.map_style or ""
    if style:
        parts.append(style)

    # Cartographic framing
    parts.append(
        "Top-down birds-eye view cartography, viewed from directly above, "
        "hand-drawn map illustration, no 3D perspective, no horizon line"
    )

    # Terrain zones (no text/labels — those are added via Pillow overlay)
    if cartography.regions:
        terrain_hints = []
        for region in cartography.regions.values():
            desc = region.description.lower()
            if any(w in desc for w in ["mountain", "peak", "highland", "ridge"]):
                terrain_hints.append("mountain ranges")
            elif any(w in desc for w in ["coast", "sea", "port", "island", "shore"]):
                terrain_hints.append("coastline and ocean")
            elif any(w in desc for w in ["forest", "wood", "jungle", "grove"]):
                terrain_hints.append("dense forests")
            elif any(w in desc for w in ["marsh", "swamp", "wetland", "bog"]):
                terrain_hints.append("marshland and wetlands")
            elif any(w in desc for w in ["desert", "waste", "sand", "dust"]):
                terrain_hints.append("desert wasteland")
            elif any(w in desc for w in ["river", "valley", "plain", "farm"]):
                terrain_hints.append("river valleys and plains")
        # Deduplicate
        seen = set()
        unique_hints = []
        for h in terrain_hints:
            if h not in seen:
                seen.add(h)
                unique_hints.append(h)
        if unique_hints:
            parts.append(
                f"Distinct terrain zones: {', '.join(unique_hints[:6])}."
            )
        parts.append(
            f"{len(cartography.regions)} distinct geographic regions "
            "with varied terrain."
        )

    # Paths between regions (visual only, no labels)
    if cartography.routes:
        parts.append("Winding paths and roads visible between regions.")

    # Terrain scars from legends
    if legends_context:
        parts.append(f"Notable terrain features: {legends_context}")

    # Reinforce: NO TEXT on the map
    parts.append(
        "Compass rose in corner, decorative border, "
        "terrain symbols for mountains forests and water. "
        "NO text, NO writing, NO labels, NO letters, NO words on the map. "
        "NOT a landscape painting, NOT a scene illustration."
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
                "steps": 35,
            },
            timeout=600,
        ))

        if resp.error is not None:
            raise RuntimeError(f"Map generation failed: {resp.error.message}")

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
@click.option("--resolution", default=1024, type=int, help="Map resolution (default: 1024)")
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

            # Build legends context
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
                            scars.append(f"{scar.get('name', '')}")
                    if scars:
                        legends_context = ", ".join(scars[:5])

            prompt = compose_map_prompt(
                pack.cartography,
                legends_context=legends_context,
            )

            seed = compute_seed(world_name)
            output_path = world_dir / "maps" / "world_map.png"

            if dry_run:
                console.print(f"  Prompt: {prompt[:300]}...")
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


if __name__ == "__main__":
    cli()
