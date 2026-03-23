"""Landmark lookup — check for pre-generated landmark art before runtime generation.

Used by the render pipeline to serve pre-generated landmark images instead of
generating them on the fly. Falls back to None when no pre-generated art exists.
"""

from __future__ import annotations

from pathlib import Path

from sidequest.tools.render_landmarks import slugify


def find_landmark_image(
    genre_dir: Path,
    world_name: str,
    location_name: str,
) -> Path | None:
    """Look up a pre-generated landmark image by location name.

    Args:
        genre_dir: Path to the genre pack directory (e.g., genre_packs/low_fantasy)
        world_name: World name (e.g., shattered_reach)
        location_name: Location name from game state (e.g., "The Iron Hills")

    Returns:
        Path to the PNG file if found, None otherwise.
    """
    slug = slugify(location_name)
    landmark_dir = genre_dir / "worlds" / world_name / "landmarks"
    candidate = landmark_dir / f"{slug}.png"
    if candidate.exists():
        return candidate
    return None
