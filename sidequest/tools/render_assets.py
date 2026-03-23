"""Render dinkus and drop cap assets for genre packs — pre-generated decorations.

Reads prompts.yaml from each genre pack's assets/dinkus/ and assets/drop_caps/
directories, then generates images via the running sidequest-renderer daemon.
Uses scene_illustration tier and crops/resizes to target dimensions.

Usage:
    python -m sidequest.tools.render_assets --genre mutant_wasteland
    python -m sidequest.tools.render_assets --genre all --dry-run
    python -m sidequest.tools.render_assets --genre low_fantasy --type dinkus
    python -m sidequest.tools.render_assets --genre mutant_wasteland --type drop_caps --letters A,M,T
    python -m sidequest.tools.render_assets --genre all --force
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

import click
import yaml
from PIL import Image
from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)

from sidequest.media.daemon import SOCKET_PATH

console = Console()

# Render at cartography size (1024x1024 dev) then crop/resize to target.
# The worker's TIER_CONFIGS only has text_overlay, cartography, tactical_sketch.
RENDER_TIER = "cartography"


@dataclass
class AssetJob:
    """A single image to render."""

    genre: str
    asset_type: str  # "dinkus" or "drop_cap"
    name: str  # e.g. "medium" or "A"
    prompt: str
    negative_prompt: str
    target_width: int
    target_height: int
    output_path: Path
    seed: int


def compute_asset_seed(genre: str, asset_type: str, name: str) -> int:
    """Deterministic seed from genre + asset type + name."""
    digest = hashlib.sha256(f"asset_{genre}_{asset_type}_{name}".encode()).hexdigest()
    return int(digest[:8], 16)


def load_dinkus_jobs(genre: str, pack_dir: Path) -> list[AssetJob]:
    """Load dinkus render jobs from prompts.yaml."""
    prompts_path = pack_dir / "assets" / "dinkus" / "prompts.yaml"
    if not prompts_path.exists():
        return []

    data = yaml.safe_load(prompts_path.read_text())
    if not data:
        return []

    jobs: list[AssetJob] = []
    for weight in ("light", "medium", "heavy"):
        spec = data.get(weight)
        if not spec:
            continue

        size = spec.get("size", [512, 128])
        jobs.append(AssetJob(
            genre=genre,
            asset_type="dinkus",
            name=weight,
            prompt=spec["prompt"],
            negative_prompt=data.get("common", {}).get("negative_prompt", ""),
            target_width=size[0],
            target_height=size[1],
            output_path=pack_dir / "assets" / "dinkus" / f"{weight}.png",
            seed=compute_asset_seed(genre, "dinkus", weight),
        ))

    return jobs


def load_drop_cap_jobs(genre: str, pack_dir: Path) -> list[AssetJob]:
    """Load drop cap render jobs from prompts.yaml."""
    prompts_path = pack_dir / "assets" / "drop_caps" / "prompts.yaml"
    if not prompts_path.exists():
        return []

    data = yaml.safe_load(prompts_path.read_text())
    if not data:
        return []

    common = data.get("common", {})
    template = data.get("template", "")
    letters = data.get("letters", [])
    negative = common.get("negative_prompt", "")
    size = common.get("size", [256, 256])

    jobs: list[AssetJob] = []
    for letter in letters:
        prompt = template.replace("{letter}", letter)
        jobs.append(AssetJob(
            genre=genre,
            asset_type="drop_cap",
            name=letter,
            prompt=prompt,
            negative_prompt=negative,
            target_width=size[0],
            target_height=size[1],
            output_path=pack_dir / "assets" / "drop_caps" / f"{letter}.png",
            seed=compute_asset_seed(genre, "drop_cap", letter),
        ))

    return jobs


def crop_and_resize(source: Path, target: Path, width: int, height: int) -> None:
    """Center-crop source to target aspect ratio then resize to target dims."""
    img = Image.open(source)

    # Compute crop box for target aspect ratio
    target_ratio = width / height
    src_w, src_h = img.size
    src_ratio = src_w / src_h

    if src_ratio > target_ratio:
        # Source is wider — crop sides
        new_w = int(src_h * target_ratio)
        left = (src_w - new_w) // 2
        img = img.crop((left, 0, left + new_w, src_h))
    elif src_ratio < target_ratio:
        # Source is taller — crop top/bottom
        new_h = int(src_w / target_ratio)
        top = (src_h - new_h) // 2
        img = img.crop((0, top, src_w, top + new_h))

    img = img.resize((width, height), Image.LANCZOS)
    img.save(str(target))


async def send_render(prompt: str, seed: int) -> Path | None:
    """Send a render request to the daemon and return the output image path."""
    if not SOCKET_PATH.exists():
        console.print("[red]Renderer daemon not running. Start with: just renderer[/red]")
        return None

    reader, writer = await asyncio.open_unix_connection(str(SOCKET_PATH))

    request = {
        "id": hashlib.sha256(prompt[:50].encode()).hexdigest()[:12],
        "method": "render",
        "params": {
            "tier": RENDER_TIER,
            "subject": prompt,
            "seed": seed,
        },
    }

    writer.write((json.dumps(request) + "\n").encode())
    await writer.drain()

    raw = await asyncio.wait_for(reader.readline(), timeout=600.0)
    writer.close()

    if not raw:
        return None

    resp = json.loads(raw.decode())
    if resp.get("error"):
        console.print(f"  [red]Render error: {resp['error']}[/red]")
        return None

    result = resp.get("result", {})
    return Path(result["image_path"]) if "image_path" in result else None


async def render_jobs(jobs: list[AssetJob]) -> int:
    """Render all jobs via daemon, crop/resize to target dims. Returns count rendered."""
    rendered = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Rendering assets", total=len(jobs))

        for job in jobs:
            label = f"{job.genre}/{job.asset_type}/{job.name}"
            progress.update(task, description=label)

            raw_path = await send_render(job.prompt, job.seed)
            if raw_path is None or not raw_path.exists():
                console.print(f"  [red]Failed: {label}[/red]")
                progress.advance(task)
                continue

            # Crop and resize to target dimensions
            job.output_path.parent.mkdir(parents=True, exist_ok=True)
            crop_and_resize(raw_path, job.output_path, job.target_width, job.target_height)

            # Clean up the daemon's temp render
            raw_path.unlink(missing_ok=True)

            rendered += 1
            progress.advance(task)

    return rendered


@click.command()
@click.option("--genre", required=True, help="Genre pack name or 'all'")
@click.option("--type", "asset_type", default="all",
              type=click.Choice(["dinkus", "drop_caps", "all"]),
              help="Asset type to render (default: all)")
@click.option("--letters", default=None, help="Comma-separated letters to render (e.g. A,M,T)")
@click.option("--force", is_flag=True, help="Re-render even if output exists")
@click.option("--dry-run", is_flag=True, help="Show prompts without generating images")
def cli(
    genre: str,
    asset_type: str,
    letters: str | None,
    force: bool,
    dry_run: bool,
):
    """Pre-generate dinkus and drop cap assets for genre packs."""
    from sidequest.genre.loader import GenrePackLoader

    loader = GenrePackLoader()
    genre_names = loader.list_packs() if genre == "all" else [genre]

    letter_set: set[str] | None = None
    if letters:
        letter_set = {l.strip().upper() for l in letters.split(",")}

    all_jobs: list[AssetJob] = []

    for genre_name in genre_names:
        pack_dir = loader.base_dir / genre_name
        if not pack_dir.is_dir():
            console.print(f"[red]Genre pack not found: {genre_name}[/red]")
            continue

        console.print(f"\n[bold cyan]Genre: {genre_name}[/bold cyan]")

        jobs: list[AssetJob] = []

        if asset_type in ("dinkus", "all"):
            jobs.extend(load_dinkus_jobs(genre_name, pack_dir))

        if asset_type in ("drop_caps", "all"):
            caps = load_drop_cap_jobs(genre_name, pack_dir)
            if letter_set:
                caps = [j for j in caps if j.name in letter_set]
            jobs.extend(caps)

        # Filter already-rendered (unless --force)
        if not force:
            before = len(jobs)
            jobs = [j for j in jobs if not j.output_path.exists()]
            skipped = before - len(jobs)
            if skipped:
                console.print(f"  Skipping {skipped} existing assets (use --force to re-render)")

        if not jobs:
            console.print("  Nothing to render.")
            continue

        # Summary
        dinkus_count = sum(1 for j in jobs if j.asset_type == "dinkus")
        cap_count = sum(1 for j in jobs if j.asset_type == "drop_cap")
        console.print(f"  Dinkus: {dinkus_count}  Drop caps: {cap_count}")

        if dry_run:
            for job in jobs:
                console.print(f"\n  [green]{job.asset_type}/{job.name}[/green] "
                              f"({job.target_width}x{job.target_height})")
                console.print(f"    Prompt: {job.prompt[:120]}...")
                if job.negative_prompt:
                    console.print(f"    Negative: {job.negative_prompt[:80]}...")
                console.print(f"    Output: {job.output_path}")
                console.print(f"    Seed: {job.seed}")
        else:
            all_jobs.extend(jobs)

    if dry_run:
        console.print(f"\n[yellow]Dry run complete.[/yellow] Use without --dry-run to generate.")
        return

    if not all_jobs:
        console.print("\n[yellow]No assets to render.[/yellow]")
        return

    console.print(f"\n[bold]Total: {len(all_jobs)} images to render[/bold]")

    rendered = asyncio.run(render_jobs(all_jobs))
    console.print(f"\n[bold green]Done![/bold green] {rendered}/{len(all_jobs)} images rendered.")


def main():
    cli()


if __name__ == "__main__":
    main()
