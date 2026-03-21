"""Render world maps directly via Flux — no daemon needed.

Usage:
    python -m sidequest.tools.render_map --genre low_fantasy --world shattered_reach
    python -m sidequest.tools.render_map --genre low_fantasy --world shattered_reach --resolution 2048
    python -m sidequest.tools.render_map --genre all
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import click
import torch
from diffusers import FluxPipeline
from rich.console import Console

from sidequest.genre.loader import GenrePackLoader
from sidequest.tools.forge_maps import compose_map_prompt

console = Console()


def compute_seed(world_name: str) -> int:
    digest = hashlib.sha256(f"map_{world_name}".encode()).hexdigest()
    return int(digest[:8], 16)


@click.command()
@click.option("--genre", required=True, help="Genre pack or 'all'")
@click.option("--world", default=None, help="Specific world")
@click.option("--resolution", default=1024, type=int)
@click.option("--variant", default="dev", type=click.Choice(["schnell", "dev"]))
@click.option("--dry-run", is_flag=True)
def cli(genre: str, world: str | None, resolution: int, variant: str, dry_run: bool):
    """Render world maps directly via Flux on MPS."""
    loader = GenrePackLoader()
    genre_names = loader.list_packs() if genre == "all" else [genre]

    pipe = None  # lazy load

    for genre_name in genre_names:
        console.print(f"\n[bold cyan]Genre: {genre_name}[/bold cyan]")
        worlds = loader.list_worlds(genre_name)
        if not worlds:
            console.print("  No worlds.")
            continue
        if world:
            worlds = [w for w in worlds if w == world]

        for world_name in worlds:
            console.print(f"\n  [bold]World: {world_name}[/bold]")
            try:
                pack = loader.load(genre_name, world=world_name)
            except Exception as e:
                console.print(f"  [red]Load failed: {e}[/red]")
                continue

            if pack.cartography is None:
                console.print("  No cartography — skipping.")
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
                            scars.append(scar.get("name", ""))
                    if scars:
                        legends_context = ", ".join(scars[:5])

            prompt = compose_map_prompt(pack.cartography, legends_context=legends_context)
            seed = compute_seed(world_name)
            output_path = world_dir / "maps" / "world_map.png"

            if dry_run:
                console.print(f"  Prompt: {prompt[:200]}...")
                console.print(f"  Seed: {seed}, Resolution: {resolution}x{resolution}")
                continue

            # Lazy load pipeline
            if pipe is None:
                model_id = f"black-forest-labs/FLUX.1-{variant}"
                console.print(f"  Loading {model_id}...")
                pipe = FluxPipeline.from_pretrained(
                    model_id, torch_dtype=torch.float16,
                ).to("mps")
                console.print("  Pipeline ready.")

            steps = 28 if variant == "dev" else 4
            guidance = 3.5 if variant == "dev" else 0.0

            console.print(f"  Rendering {resolution}x{resolution} ({variant}, {steps} steps)...")
            generator = torch.Generator("mps").manual_seed(seed)
            result = pipe(
                prompt=prompt,
                num_inference_steps=steps,
                guidance_scale=guidance,
                width=resolution,
                height=resolution,
                generator=generator,
            )

            output_path.parent.mkdir(parents=True, exist_ok=True)
            result.images[0].save(str(output_path))
            size_kb = output_path.stat().st_size // 1024
            console.print(f"  [green]Saved: {output_path} ({size_kb}KB)[/green]")

            torch.mps.empty_cache()

    console.print("\n[bold green]Done![/bold green]")


if __name__ == "__main__":
    cli()
