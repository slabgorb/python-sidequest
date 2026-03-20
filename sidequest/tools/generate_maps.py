"""World map generation — compose prompts and build StageCues from cartography data.

Reads CartographyConfig to produce Flux-compatible prompts and render cues.
Supports --dry-run for plan inspection without calling the renderer.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from sidequest.genre.models import CartographyConfig
from sidequest.renderer.models import RenderTier, StageCue


def compose_map_prompt(cartography: CartographyConfig | None) -> str:
    """Compose a Flux image-generation prompt from cartography config.

    Raises ValueError/TypeError when cartography is None or has no regions.
    """
    if cartography is None:
        raise TypeError("cartography must not be None")

    if not cartography.regions:
        raise ValueError("cartography must have at least one region")

    parts: list[str] = []

    # Map style
    style = cartography.map_style or "fantasy map, parchment style, hand-drawn"
    parts.append(style)

    # World name
    parts.append(f"Map of {cartography.world_name}.")

    # Regions
    region_lines: list[str] = []
    for region in cartography.regions.values():
        region_lines.append(f"{region.name}: {region.description}")
    parts.append("Regions: " + "; ".join(region_lines) + ".")

    # Routes
    if cartography.routes:
        route_lines: list[str] = []
        for route in cartography.routes:
            danger = route.danger if route.danger else "unknown"
            route_lines.append(f"{route.name} ({danger})")
        parts.append("Routes: " + ", ".join(route_lines) + ".")

    return " ".join(parts)


def compute_seed(pack_name: str) -> int:
    """Deterministic seed from pack name using SHA-256."""
    key = f"{pack_name}+world_map"
    digest = hashlib.sha256(key.encode()).hexdigest()
    return int(digest[:8], 16)


def build_map_cue(
    cartography: CartographyConfig,
    *,
    pack_name: str,
) -> StageCue:
    """Build a StageCue for world map generation."""
    prompt = compose_map_prompt(cartography)
    seed = compute_seed(pack_name)

    return StageCue(
        tier=RenderTier.CARTOGRAPHY,
        subject=f"World map of {cartography.world_name}",
        location=cartography.world_name,
        tags=["world_map", pack_name],
        seed=seed,
        metadata={
            "prompt": prompt,
            "pack_name": pack_name,
        },
    )


def resolve_output_path(
    *,
    pack_name: str,
    output_dir: Path | None,
    pack_dir: Path,
) -> Path:
    """Resolve where the world map PNG should be written."""
    if output_dir is not None:
        return output_dir / "world_map.png"
    return pack_dir / "maps" / "world_map.png"


def generate_world_map(
    *,
    cartography: CartographyConfig,
    pack_name: str,
    output_dir: Path,
    dry_run: bool = False,
) -> dict[str, Any] | None:
    """Generate a world map image (or return plan in dry-run mode)."""
    prompt = compose_map_prompt(cartography)
    seed = compute_seed(pack_name)
    output_path = resolve_output_path(
        pack_name=pack_name, output_dir=output_dir, pack_dir=output_dir,
    )

    if dry_run:
        return {
            "prompt": prompt,
            "seed": seed,
            "output_path": str(output_path),
        }

    raise NotImplementedError("Flux Dev API generation not yet wired")


def format_map_description(world_name: str) -> str:
    """Format the description shown alongside the world map at session start."""
    return f"{world_name} — your world awaits"


def display_world_map_at_start(
    panel: Any,
    map_path: Path | None,
    world_name: str,
) -> None:
    """Wire world map display at session start."""
    if map_path is None:
        return
    description = format_map_description(world_name)
    panel.display_image(map_path, description=description)
