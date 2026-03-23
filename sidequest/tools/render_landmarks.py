"""Render landmark art for world POIs — pre-generated cinematic images.

Reads cartography.yaml for regions, settlements, and landmarks, then generates
high-quality images using Flux dev variant. Output stored alongside genre pack
as worlds/{world}/landmarks/{slug}.png.

Usage:
    python -m sidequest.tools.render_landmarks --genre low_fantasy --world shattered_reach
    python -m sidequest.tools.render_landmarks --genre all --dry-run
    python -m sidequest.tools.render_landmarks --genre low_fantasy --world shattered_reach --type settlements
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import click
from rich.console import Console

from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import (
    CartographyConfig,
    Landmark,
    RegionDef,
    Settlement,
    VisualStyle,
)
from sidequest.media.prompt_composer import PromptComposer, ComposedPrompt
from sidequest.renderer.models import RenderTier, StageCue

console = Console()


# -- Landmark type → prompt prefix mapping ------------------------------------

LANDMARK_TYPE_PREFIX: dict[str, str] = {
    # Settlement types
    "city": "wide establishing shot, grand cityscape, architectural detail",
    "town": "wide establishing shot, small town vista, rooftops and streets",
    "village": "wide establishing shot, rustic village, pastoral setting",
    "outpost": "wide establishing shot, frontier outpost, isolated structure, rugged surroundings",
    "ruin": "atmospheric decay, crumbling architecture, overgrown ruins",
    # Landmark types
    "monument": "dramatic low-angle shot, imposing monument, grand scale",
    "shrine": "intimate sacred space, soft light, devotional atmosphere",
    "tower": "dramatic low-angle shot, tall tower, silhouetted against sky",
    "crater": "wide aerial view, dramatic geological formation, barren landscape",
    "natural": "scenic landscape, natural wonder, dramatic terrain",
    # Fallback for regions
    "region": "wide establishing shot, scenic vista, atmospheric landscape",
}

DEFAULT_PREFIX = "wide establishing shot, scenic vista"


# -- Data extraction ----------------------------------------------------------


@dataclass
class LandmarkEntry:
    """A renderable POI extracted from cartography data."""

    name: str
    description: str
    type: str  # settlement type, landmark type, or "region"
    region_name: str
    slug: str


def slugify(name: str) -> str:
    """Convert a name to a filesystem-safe slug."""
    slug = name.lower().strip()
    slug = re.sub(r"[^a-z0-9]+", "_", slug)
    slug = slug.strip("_")
    return slug


def extract_landmarks(cartography: CartographyConfig) -> list[LandmarkEntry]:
    """Extract all renderable POIs from cartography data.

    Returns regions, settlements, and landmarks as LandmarkEntry objects.
    Regions are always included. Settlements and landmarks are included
    when they have names and descriptions.
    """
    entries: list[LandmarkEntry] = []

    for region_id, region in cartography.regions.items():
        # Add the region itself
        entries.append(LandmarkEntry(
            name=region.name,
            description=region.description,
            type="region",
            region_name=region.name,
            slug=slugify(region.name),
        ))

        # Add settlements
        for settlement in region.settlements:
            if settlement.name:
                entries.append(LandmarkEntry(
                    name=settlement.name,
                    description=settlement.description or f"A {settlement.type} in {region.name}",
                    type=settlement.type,
                    region_name=region.name,
                    slug=slugify(settlement.name),
                ))

        # Add landmarks
        for landmark in region.landmarks:
            if landmark.name:
                entries.append(LandmarkEntry(
                    name=landmark.name,
                    description=landmark.description or f"A {landmark.type} in {region.name}",
                    type=landmark.type,
                    region_name=region.name,
                    slug=slugify(landmark.name),
                ))

    return entries


# -- Prompt composition -------------------------------------------------------


def compose_landmark_prompt(
    entry: LandmarkEntry,
    visual_style: VisualStyle | None = None,
) -> ComposedPrompt:
    """Compose a Flux prompt for a landmark entry using PromptComposer."""
    prefix = LANDMARK_TYPE_PREFIX.get(entry.type, DEFAULT_PREFIX)

    # Build a StageCue that PromptComposer understands
    cue = StageCue(
        tier=RenderTier.SCENE_ILLUSTRATION,
        subject=f"{prefix}, {entry.name}, {entry.description}",
        location=entry.region_name,
        mood="",
        characters=[],
        tags=[],
    )

    style = visual_style or VisualStyle()
    composer = PromptComposer(
        visual_tag_overrides=style.visual_tag_overrides if hasattr(style, "visual_tag_overrides") else {},
    )
    return composer.compose(cue, style)


def compute_landmark_seed(world_name: str, slug: str) -> int:
    """Deterministic seed from world name + landmark slug."""
    digest = hashlib.sha256(f"landmark_{world_name}_{slug}".encode()).hexdigest()
    return int(digest[:8], 16)


# -- CLI ----------------------------------------------------------------------


@click.command()
@click.option("--genre", required=True, help="Genre pack name or 'all'")
@click.option("--world", default=None, help="Specific world (default: all worlds)")
@click.option("--type", "poi_type", default=None,
              type=click.Choice(["regions", "settlements", "landmarks", "all"]),
              help="Filter by POI type (default: all)")
@click.option("--resolution", default=1024, type=int)
@click.option("--variant", default="dev", type=click.Choice(["schnell", "dev"]))
@click.option("--dry-run", is_flag=True, help="Show prompts without generating images")
def cli(
    genre: str,
    world: str | None,
    poi_type: str | None,
    resolution: int,
    variant: str,
    dry_run: bool,
):
    """Pre-generate landmark art for world POIs."""
    loader = GenrePackLoader()
    genre_names = loader.list_packs() if genre == "all" else [genre]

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

            entries = extract_landmarks(pack.cartography)

            # Filter by type if requested
            if poi_type and poi_type != "all":
                if poi_type == "regions":
                    entries = [e for e in entries if e.type == "region"]
                elif poi_type == "settlements":
                    entries = [e for e in entries if e.type not in ("region", "monument", "shrine", "tower", "crater", "natural")]
                elif poi_type == "landmarks":
                    entries = [e for e in entries if e.type not in ("region", "city", "town", "village", "outpost")]

            if not entries:
                console.print("  No landmarks to render.")
                continue

            output_dir = loader.base_dir / genre_name / "worlds" / world_name / "landmarks"

            console.print(f"  Found {len(entries)} POIs to render")
            console.print(f"  Output: {output_dir}")

            for entry in entries:
                composed = compose_landmark_prompt(entry, pack.visual_style)
                output_path = output_dir / f"{entry.slug}.png"

                console.print(f"\n    [green]{entry.name}[/green] ({entry.type})")
                console.print(f"      Slug: {entry.slug}")
                console.print(f"      Prompt: {composed.positive_prompt[:100]}...")

                if dry_run:
                    continue

                # Actual generation would happen here via Flux pipeline
                # For now, create the output directory structure
                output_dir.mkdir(parents=True, exist_ok=True)
                console.print(f"      → {output_path}")


def main():
    cli()


if __name__ == "__main__":
    main()
