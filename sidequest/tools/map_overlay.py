"""Map overlay pipeline — composites labels, routes, and fog onto base maps.

Usage:
    python -m sidequest.tools.map_overlay --genre low_fantasy --world shattered_reach
    python -m sidequest.tools.map_overlay --genre low_fantasy --world shattered_reach --fog heartland,iron_hills
    python -m sidequest.tools.map_overlay --genre low_fantasy --world shattered_reach --dry-run
"""

from __future__ import annotations

import math
from pathlib import Path

import click
from PIL import Image, ImageDraw, ImageFilter
from rich.console import Console

from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import CartographyConfig, RouteDef
from sidequest.tools.map_labels import (
    LABEL_COLORS,
    detect_terrain_type,
    draw_landmark_label,
    draw_region_label,
    draw_settlement_label,
    draw_text_with_halo,
    draw_title,
    _load_font,
    _load_italic_font,
    set_genre,
)
from sidequest.tools.map_layout import (
    compute_region_layout,
    compute_route_angle,
    compute_route_midpoint,
    compute_settlement_positions,
)

console = Console()


# ── Visibility / Fog of War ──────────────────────────────────────────

def compute_visibility(
    cartography: CartographyConfig,
    discovered_regions: list[str],
) -> dict[str, str]:
    """Compute per-region visibility.

    Returns region_id → "explored" | "rumored" | "unknown".
    """
    explored = set(discovered_regions)
    rumored: set[str] = set()
    for rid in explored:
        region = cartography.regions.get(rid)
        if region:
            for adj in region.adjacent:
                if adj not in explored:
                    rumored.add(adj)

    visibility: dict[str, str] = {}
    for rid in cartography.regions:
        if rid in explored:
            visibility[rid] = "explored"
        elif rid in rumored:
            visibility[rid] = "rumored"
        else:
            visibility[rid] = "unknown"
    return visibility


# ── Route drawing ────────────────────────────────────────────────────

def _get_danger_style(danger: str) -> dict:
    """Get route line style for the current genre."""
    from sidequest.tools.map_labels import _get_style
    style = _get_style()
    styles = {
        "safe": {"color": style.get_color("route_safe"), "width": 2, "dash": None},
        "moderate": {"color": style.get_color("route_moderate"), "width": 2, "dash": (10, 6)},
        "dangerous": {"color": style.get_color("route_dangerous"), "width": 2, "dash": (4, 4)},
        "deadly": {"color": style.get_color("route_deadly"), "width": 3, "dash": (8, 4)},
    }
    return styles.get(danger, styles["moderate"])

# Legacy — kept for backward compat but prefer _get_danger_style()
_DANGER_STYLES: dict[str, dict] = {
    "safe": {"color": LABEL_COLORS.get("route_safe", (40,120,40)), "width": 2, "dash": None},
    "moderate": {"color": LABEL_COLORS.get("route_moderate", (160,120,20)), "width": 2, "dash": (10, 6)},
    "dangerous": {"color": LABEL_COLORS.get("route_dangerous", (180,40,40)), "width": 2, "dash": (4, 4)},
    "deadly": {"color": LABEL_COLORS["route_deadly"], "width": 3, "dash": (8, 4)},
}


def _draw_dashed_line(
    draw: ImageDraw.ImageDraw,
    p1: tuple[int, int],
    p2: tuple[int, int],
    color: tuple[int, int, int],
    width: int,
    dash: tuple[int, int],
) -> None:
    """Draw a dashed line between two points."""
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    length = math.sqrt(dx * dx + dy * dy)
    if length < 1:
        return
    ux, uy = dx / length, dy / length

    on, off = dash
    pos = 0.0
    drawing = True
    while pos < length:
        seg_len = on if drawing else off
        end_pos = min(pos + seg_len, length)
        if drawing:
            x1 = int(p1[0] + ux * pos)
            y1 = int(p1[1] + uy * pos)
            x2 = int(p1[0] + ux * end_pos)
            y2 = int(p1[1] + uy * end_pos)
            draw.line([(x1, y1), (x2, y2)], fill=color, width=width)
        pos = end_pos
        drawing = not drawing


def draw_route(
    draw: ImageDraw.ImageDraw,
    layout: dict[str, tuple[int, int]],
    route: RouteDef,
    occupied: list[tuple[int, int, int, int]],
    image_size: tuple[int, int] = (1024, 1024),
) -> None:
    """Draw a route line with danger-level styling and a label."""
    p1 = layout.get(route.from_id)
    p2 = layout.get(route.to_id)
    if p1 is None or p2 is None:
        return

    style = _get_danger_style(route.danger)

    if style["dash"] is None:
        draw.line([p1, p2], fill=style["color"], width=style["width"])
    else:
        _draw_dashed_line(draw, p1, p2, style["color"], style["width"], style["dash"])

    # Route label at midpoint
    mid = compute_route_midpoint(layout, route.from_id, route.to_id)
    if mid is None:
        return

    font = _load_italic_font(9)
    angle = compute_route_angle(layout, route.from_id, route.to_id)

    # For angled text, create a small rotated image
    text_img = Image.new("RGBA", (300, 30), (0, 0, 0, 0))
    text_draw = ImageDraw.Draw(text_img)
    text_draw.text((2, 2), route.name, font=font, fill=(255, 255, 240, 200))
    text_draw.text((3, 3), route.name, font=font, fill=style["color"])
    bbox = text_draw.textbbox((3, 3), route.name, font=font)
    text_img = text_img.crop((0, 0, bbox[2] + 4, bbox[3] + 4))

    if abs(angle) > 2:
        text_img = text_img.rotate(angle, expand=True, resample=Image.BICUBIC)

    # Store reference for return — paste onto overlay later
    text_img._paste_position = (  # type: ignore[attr-defined]
        mid[0] - text_img.width // 2,
        mid[1] - text_img.height // 2,
    )
    text_img._target = "route_label"  # type: ignore[attr-defined]

    return text_img  # type: ignore[return-value]


# ── Fog of war rendering ─────────────────────────────────────────────

def apply_fog(
    base: Image.Image,
    layout: dict[str, tuple[int, int]],
    visibility: dict[str, str],
    cartography: CartographyConfig,
) -> Image.Image:
    """Apply fog of war to the base map.

    - Explored regions: full color
    - Rumored: desaturated + dimmed
    - Unknown: covered with semi-opaque fog
    """
    width, height = base.size
    result = base.copy().convert("RGBA")

    # Create fog overlay
    fog = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fog_draw = ImageDraw.Draw(fog)

    # For each region, determine approximate area and apply fog
    # Simple approach: draw circles around region centers
    # (v2 will use Voronoi cells for precise boundaries)
    region_radius = min(width, height) // (len(layout) + 1)

    for region_id, (cx, cy) in layout.items():
        vis = visibility.get(region_id, "unknown")
        if vis == "unknown":
            # Full fog — opaque parchment-colored circle
            fog_draw.ellipse(
                [cx - region_radius, cy - region_radius,
                 cx + region_radius, cy + region_radius],
                fill=(210, 195, 170, 220),
            )
        elif vis == "rumored":
            # Semi-transparent dimming
            fog_draw.ellipse(
                [cx - region_radius, cy - region_radius,
                 cx + region_radius, cy + region_radius],
                fill=(210, 195, 170, 140),
            )

    # Blur the fog for soft edges
    fog = fog.filter(ImageFilter.GaussianBlur(radius=30))
    result = Image.alpha_composite(result, fog)

    return result


# ── Main rendering pipeline ──────────────────────────────────────────

def render_map_with_overlays(
    base_map_path: Path,
    cartography: CartographyConfig,
    discovered_regions: list[str] | None = None,
    show_routes: bool = True,
    show_labels: bool = True,
    output_path: Path | None = None,
) -> Image.Image:
    """Full map rendering pipeline.

    Args:
        base_map_path: Path to the Flux-generated base map PNG.
        cartography: CartographyConfig with regions, routes, etc.
        discovered_regions: If provided, apply fog of war. None = show all.
        show_routes: Draw route lines and labels.
        show_labels: Draw region/settlement/landmark labels.
        output_path: If provided, save the result here.

    Returns:
        The composited PIL Image.
    """
    # 1. Load base map
    base = Image.open(base_map_path).convert("RGBA")
    width, height = base.size
    image_size = (width, height)

    # 2. Compute layout
    layout = compute_region_layout(cartography, width=width, height=height)
    if not layout:
        console.print("[yellow]No regions to lay out.[/yellow]")
        return base

    # 3. Compute visibility
    visibility: dict[str, str] | None = None
    if discovered_regions is not None:
        visibility = compute_visibility(cartography, discovered_regions)

    # 4. Create overlay layer
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    occupied: list[tuple[int, int, int, int]] = []
    route_text_images: list[Image.Image] = []

    # 5. Draw routes
    if show_routes:
        for route in cartography.routes:
            # Skip routes touching non-visible regions
            if visibility:
                from_vis = visibility.get(route.from_id, "unknown")
                to_vis = visibility.get(route.to_id, "unknown")
                if from_vis == "unknown" or to_vis == "unknown":
                    continue

            text_img = draw_route(draw, layout, route, occupied, image_size)
            if text_img is not None:
                route_text_images.append(text_img)

    # 6. Draw labels
    if show_labels:
        # Title
        title_bbox = draw_title(draw, cartography.world_name, image_size)
        occupied.append(title_bbox)

        # Region labels
        for region_id, (cx, cy) in layout.items():
            if visibility and visibility.get(region_id) == "unknown":
                continue

            region = cartography.regions.get(region_id)
            if region is None:
                continue

            terrain = detect_terrain_type(region.description)

            # Rumored regions get just the name, dimmed
            if visibility and visibility.get(region_id) == "rumored":
                font = _load_italic_font(16)
                color = (140, 130, 120)
                bbox = draw.textbbox((0, 0), region.name, font=font)
                tw = bbox[2] - bbox[0]
                pos = (cx - tw // 2, cy)
                draw_text_with_halo(draw, pos, region.name, font, color,
                                    halo_color=(220, 210, 195, 180))
                continue

            # Full label for explored regions
            draw_region_label(draw, (cx, cy), region.name, terrain,
                              occupied, image_size)

            # Settlements
            if region.settlements:
                s_positions = compute_settlement_positions(
                    (cx, cy), len(region.settlements))
                for settlement, s_pos in zip(region.settlements, s_positions):
                    draw_settlement_label(
                        draw, s_pos, settlement.name, settlement.type,
                        occupied, image_size)

            # Landmarks
            if region.landmarks:
                l_positions = compute_settlement_positions(
                    (cx, cy), len(region.landmarks), spread=55)
                for landmark, l_pos in zip(region.landmarks, l_positions):
                    draw_landmark_label(
                        draw, l_pos, landmark.name, occupied, image_size)

    # 7. Composite overlay onto base
    result = Image.alpha_composite(base, overlay)

    # Paste rotated route text images
    for text_img in route_text_images:
        pos = getattr(text_img, "_paste_position", None)
        if pos:
            result.paste(text_img, pos, text_img)

    # 8. Apply fog of war
    if visibility:
        result = apply_fog(result, layout, visibility, cartography)

    # 9. Convert to RGB for saving
    result_rgb = result.convert("RGB")

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        result_rgb.save(str(output_path), quality=95)
        size_kb = output_path.stat().st_size // 1024
        console.print(f"[green]Saved: {output_path} ({size_kb}KB)[/green]")

    return result_rgb


# ── CLI ──────────────────────────────────────────────────────────────

@click.command()
@click.option("--genre", required=True, help="Genre pack name")
@click.option("--world", required=True, help="World name")
@click.option("--fog", default=None, help="Comma-separated discovered region IDs (enables fog of war)")
@click.option("--no-routes", is_flag=True, help="Hide route lines")
@click.option("--no-labels", is_flag=True, help="Hide all labels")
@click.option("--dry-run", is_flag=True, help="Show layout positions without rendering")
@click.option("--output", default=None, type=click.Path(), help="Output path (default: maps/world_map_labeled.png)")
def cli(
    genre: str,
    world: str,
    fog: str | None,
    no_routes: bool,
    no_labels: bool,
    dry_run: bool,
    output: str | None,
) -> None:
    """Overlay labels, routes, and fog onto a world map."""
    loader = GenrePackLoader()

    try:
        pack = loader.load(genre, world=world)
    except Exception as e:
        console.print(f"[red]Failed to load: {e}[/red]")
        return

    if pack.cartography is None:
        console.print("[red]No cartography for this world.[/red]")
        return

    cartography = pack.cartography
    world_dir = loader.base_dir / genre / "worlds" / world
    base_map = world_dir / "maps" / "world_map.png"

    if not base_map.exists():
        console.print(f"[red]Base map not found: {base_map}[/red]")
        return

    # Compute layout
    layout = compute_region_layout(cartography, width=1024, height=1024)

    if dry_run:
        console.print(f"\n[bold]Layout for {cartography.world_name}[/bold]\n")
        for region_id, (x, y) in layout.items():
            region = cartography.regions.get(region_id)
            name = region.name if region else region_id
            terrain = detect_terrain_type(region.description) if region else "?"
            console.print(f"  {name:30s} ({x:4d}, {y:4d})  [{terrain}]")

        console.print(f"\n  Routes: {len(cartography.routes)}")
        for route in cartography.routes:
            mid = compute_route_midpoint(layout, route.from_id, route.to_id)
            mid_str = f"({mid[0]:4d}, {mid[1]:4d})" if mid else "(?)"
            console.print(f"    {route.name:30s} {route.danger:10s} mid={mid_str}")
        return

    # Parse fog
    discovered = None
    if fog is not None:
        discovered = [r.strip() for r in fog.split(",") if r.strip()]

    # Output path
    if output:
        out_path = Path(output)
    else:
        out_path = world_dir / "maps" / "world_map_labeled.png"

    # Set genre for font selection
    set_genre(genre)

    console.print(f"[bold]Overlaying {cartography.world_name}...[/bold]")
    render_map_with_overlays(
        base_map_path=base_map,
        cartography=cartography,
        discovered_regions=discovered,
        show_routes=not no_routes,
        show_labels=not no_labels,
        output_path=out_path,
    )


if __name__ == "__main__":
    cli()
