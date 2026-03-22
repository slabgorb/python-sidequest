"""Geometry engine: convert cartography adjacency into pixel coordinates.

Uses NetworkX spring_layout to produce force-directed positions from
the region adjacency graph, then scales to pixel space. Applies
directional hints from region names/descriptions to fix positions
(e.g., "Eastern Coast" should be on the east side of the map).
"""

from __future__ import annotations

import math

import networkx as nx

from sidequest.genre.models import CartographyConfig


# ── Directional hints ────────────────────────────────────────────────

_DIRECTION_KEYWORDS: dict[str, tuple[float, float]] = {
    # keyword → (x_bias, y_bias) where 0,0 = center, -1=west/north, +1=east/south
    "eastern": (0.8, 0.0),
    "western": (-0.8, 0.0),
    "northern": (0.0, -0.8),
    "southern": (0.0, 0.8),
    "east": (0.7, 0.0),
    "west": (-0.7, 0.0),
    "north": (0.0, -0.7),
    "south": (0.0, 0.7),
    "central": (0.0, 0.0),
    "heartland": (0.0, 0.0),
    "coast": (0.6, 0.0),  # coasts tend toward edges
}


def _detect_direction_bias(name: str, description: str) -> tuple[float, float] | None:
    """Detect directional bias from region name and description."""
    text = f"{name} {description}".lower()
    x_bias = 0.0
    y_bias = 0.0
    found = False
    for keyword, (kx, ky) in _DIRECTION_KEYWORDS.items():
        if keyword in text:
            x_bias += kx
            y_bias += ky
            found = True
    if not found:
        return None
    # Clamp to [-1, 1]
    x_bias = max(-1.0, min(1.0, x_bias))
    y_bias = max(-1.0, min(1.0, y_bias))
    return (x_bias, y_bias)


def compute_region_layout(
    cartography: CartographyConfig,
    width: int = 1024,
    height: int = 1024,
    margin: int = 120,
) -> dict[str, tuple[int, int]]:
    """Convert adjacency topology into pixel positions.

    Uses spring_layout for force-directed placement, then applies
    directional hints from region names (e.g., "Eastern Coast" biased east).

    Returns a dict mapping region_id → (x_pixel, y_pixel).
    Positions are deterministic per world_name.
    """
    G = nx.Graph()
    for region_id, region in cartography.regions.items():
        G.add_node(region_id)
        for adj in region.adjacent:
            if adj in cartography.regions:
                G.add_edge(region_id, adj)

    if not G.nodes:
        return {}

    # Build fixed positions for regions with directional hints
    fixed_pos: dict[str, tuple[float, float]] = {}
    for region_id, region in cartography.regions.items():
        bias = _detect_direction_bias(region.name, region.description)
        if bias is not None:
            fixed_pos[region_id] = bias

    # Deterministic seed from world name
    seed = hash(cartography.world_name) % (2**31)

    # Use directional hints as initial positions, let spring_layout refine
    # with adjacency constraints
    init_pos: dict[str, tuple[float, float]] = {}
    for region_id in G.nodes:
        if region_id in fixed_pos:
            init_pos[region_id] = fixed_pos[region_id]

    if init_pos:
        # Run spring_layout with initial positions from directional hints
        # Use moderate iterations so it respects hints but resolves overlaps
        positions = nx.spring_layout(
            G, pos=init_pos, seed=seed,
            k=1.5 / math.sqrt(len(G.nodes)),
            iterations=30,
        )
    else:
        positions = nx.spring_layout(
            G, seed=seed, k=1.5 / math.sqrt(len(G.nodes)),
        )

    # Normalize to [0, 1] then scale to pixel space with margin.
    xs = [p[0] for p in positions.values()]
    ys = [p[1] for p in positions.values()]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    x_range = x_max - x_min or 1.0
    y_range = y_max - y_min or 1.0

    usable_w = width - 2 * margin
    usable_h = height - 2 * margin

    result: dict[str, tuple[int, int]] = {}
    for region_id, (x, y) in positions.items():
        nx_ = (x - x_min) / x_range
        ny_ = (y - y_min) / y_range
        px = int(margin + nx_ * usable_w)
        py = int(margin + ny_ * usable_h)
        result[region_id] = (px, py)

    return result


def compute_route_midpoint(
    layout: dict[str, tuple[int, int]],
    from_id: str,
    to_id: str,
) -> tuple[int, int] | None:
    """Compute the midpoint of a route between two regions."""
    p1 = layout.get(from_id)
    p2 = layout.get(to_id)
    if p1 is None or p2 is None:
        return None
    return ((p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2)


def compute_route_angle(
    layout: dict[str, tuple[int, int]],
    from_id: str,
    to_id: str,
) -> float:
    """Compute the angle (degrees) of a route line for label rotation."""
    p1 = layout.get(from_id)
    p2 = layout.get(to_id)
    if p1 is None or p2 is None:
        return 0.0
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    angle = math.degrees(math.atan2(-dy, dx))  # negative dy for screen coords
    # Keep angle readable (not upside down)
    if angle > 90:
        angle -= 180
    elif angle < -90:
        angle += 180
    return angle


def compute_settlement_positions(
    region_center: tuple[int, int],
    count: int,
    spread: int = 40,
) -> list[tuple[int, int]]:
    """Distribute settlement points around a region center.

    Places settlements in a small ring around the region centroid
    so they don't overlap the region label at center.
    """
    if count == 0:
        return []
    if count == 1:
        return [(region_center[0] + spread, region_center[1] + spread // 2)]

    positions = []
    for i in range(count):
        angle = 2 * math.pi * i / count + math.pi / 4  # offset from 0
        x = int(region_center[0] + spread * math.cos(angle))
        y = int(region_center[1] + spread * math.sin(angle))
        positions.append((x, y))
    return positions
