"""Map label rendering — text placement, halos, color coding.

Implements Tufte-inspired cartographic labeling:
- Color = meaning (blue for water, brown for mountains, etc.)
- Contrast halos for readability over any terrain
- Greedy 8-position placement to avoid overlaps
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


# ── Genre-specific label styles (Tufte: color links meaning) ─────────

class GenreLabelStyle:
    """Genre-specific label styling — colors, halos, markers."""

    def __init__(
        self,
        terrain_colors: dict[str, tuple[int, int, int]],
        halo_color: tuple[int, int, int, int],
        halo_width_label: int,
        halo_width_region: int,
        halo_width_title: int,
        marker_settlement: tuple[int, int, int],
        marker_landmark: tuple[int, int, int],
        dynamic_glow: bool = False,
        glow_alpha: int = 70,
    ):
        self.terrain_colors = terrain_colors
        self.halo_color = halo_color
        self.halo_width_label = halo_width_label
        self.halo_width_region = halo_width_region
        self.halo_width_title = halo_width_title
        self.marker_settlement = marker_settlement
        self.marker_landmark = marker_landmark
        self.dynamic_glow = dynamic_glow
        self.glow_alpha = glow_alpha

    def get_color(self, terrain_type: str) -> tuple[int, int, int]:
        return self.terrain_colors.get(terrain_type, self.terrain_colors.get("default", (40, 30, 20)))

    def get_halo(self, fill: tuple[int, int, int] | tuple[int, int, int, int]) -> tuple[int, int, int, int]:
        if self.dynamic_glow:
            return (fill[0], fill[1], fill[2], self.glow_alpha)
        return self.halo_color


_GENRE_STYLES: dict[str, GenreLabelStyle] = {
    "low_fantasy": GenreLabelStyle(
        terrain_colors={
            "water": (30, 80, 140),
            "mountain": (100, 70, 40),
            "forest": (30, 80, 30),
            "marsh": (60, 80, 50),
            "desert": (140, 100, 40),
            "plains": (60, 50, 30),
            "settlement": (35, 25, 15),
            "landmark": (120, 40, 40),
            "default": (40, 30, 20),
            "route_safe": (40, 120, 40),
            "route_moderate": (160, 120, 20),
            "route_dangerous": (180, 40, 40),
            "route_deadly": (140, 0, 0),
            "title": (50, 30, 10),
            "river": (30, 70, 140),
        },
        halo_color=(235, 220, 190, 140),
        halo_width_label=1,
        halo_width_region=2,
        halo_width_title=2,
        marker_settlement=(35, 25, 15),
        marker_landmark=(120, 40, 40),
    ),
    "mutant_wasteland": GenreLabelStyle(
        terrain_colors={
            "water": (40, 180, 200),
            "mountain": (100, 220, 80),
            "forest": (60, 180, 60),
            "marsh": (80, 160, 100),
            "desert": (200, 180, 40),
            "plains": (80, 200, 80),
            "settlement": (220, 200, 60),
            "landmark": (255, 80, 60),
            "default": (80, 200, 80),
            "route_safe": (60, 200, 60),
            "route_moderate": (200, 200, 40),
            "route_dangerous": (255, 80, 40),
            "route_deadly": (255, 40, 40),
            "title": (60, 255, 80),
            "river": (40, 180, 200),
        },
        halo_color=(0, 0, 0, 0),  # unused — dynamic_glow computes it
        halo_width_label=2,
        halo_width_region=3,
        halo_width_title=4,
        marker_settlement=(220, 200, 60),
        marker_landmark=(255, 80, 60),
        dynamic_glow=True,
        glow_alpha=70,
    ),
    "elemental_harmony": GenreLabelStyle(
        terrain_colors={
            "water": (50, 100, 160),
            "mountain": (90, 75, 65),
            "forest": (50, 100, 55),
            "marsh": (70, 90, 75),
            "desert": (160, 120, 70),
            "plains": (80, 70, 55),
            "settlement": (60, 45, 35),
            "landmark": (140, 50, 50),
            "default": (70, 60, 50),
            "route_safe": (50, 100, 55),
            "route_moderate": (160, 120, 70),
            "route_dangerous": (140, 50, 50),
            "route_deadly": (120, 30, 30),
            "title": (45, 35, 30),
            "river": (50, 100, 160),
        },
        halo_color=(250, 245, 235, 100),
        halo_width_label=1,
        halo_width_region=1,
        halo_width_title=1,
        marker_settlement=(60, 45, 35),
        marker_landmark=(140, 50, 50),
    ),
}


def _get_style() -> GenreLabelStyle:
    """Get the label style for the current genre."""
    return _GENRE_STYLES.get(_current_genre, _GENRE_STYLES["low_fantasy"])


# Legacy compat — still used by route drawing in map_overlay.py
LABEL_COLORS: dict[str, tuple[int, int, int]] = _GENRE_STYLES["low_fantasy"].terrain_colors

# ── Terrain type detection ───────────────────────────────────────────

_TERRAIN_KEYWORDS: dict[str, list[str]] = {
    "mountain": ["mountain", "peak", "highland", "ridge", "cliff"],
    "water": ["coast", "sea", "port", "island", "shore", "lake", "ocean"],
    "forest": ["forest", "wood", "jungle", "grove", "timber"],
    "marsh": ["marsh", "swamp", "wetland", "bog", "fen"],
    "desert": ["desert", "waste", "sand", "dust", "arid"],
    "plains": ["river", "valley", "plain", "farm", "fertile", "meadow"],
}


def detect_terrain_type(description: str) -> str:
    """Detect terrain type from a region description."""
    desc = description.lower()
    for terrain, keywords in _TERRAIN_KEYWORDS.items():
        if any(w in desc for w in keywords):
            return terrain
    return "default"


# ── Font loading (genre-aware) ───────────────────────────────────────

# Genre → font stack for different label roles
_GENRE_FONTS: dict[str, dict[str, list[str]]] = {
    "low_fantasy": {
        "title": [
            "/Users/keithavery/Library/Fonts/BlackSamsGold-ej5e.ttf",
            "/System/Library/Fonts/Supplemental/Trattatello.ttf",
        ],
        "region": [
            "/Users/keithavery/Library/Fonts/TreasureMapDeadhand-yLA3.ttf",
            "/System/Library/Fonts/Supplemental/Copperplate.ttc",
        ],
        "label": [
            "/Users/keithavery/Library/Fonts/TreasureMapDeadhand-yLA3.ttf",
            "/System/Library/Fonts/Supplemental/Baskerville.ttc",
        ],
        "italic": [
            "/Users/keithavery/Library/Fonts/BlackSamsGold-ej5e.ttf",
            "/System/Library/Fonts/Supplemental/SnellRoundhand.ttc",
        ],
    },
    "mutant_wasteland": {
        "title": [
            "/Users/keithavery/Library/Fonts/MesloLGMNerdFont-Bold.ttf",
            "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf",
        ],
        "region": [
            "/Users/keithavery/Library/Fonts/MesloLGMNerdFont-Bold.ttf",
            "/Users/keithavery/Library/Fonts/MesloLGMNerdFont-Regular.ttf",
        ],
        "label": [
            "/Users/keithavery/Library/Fonts/MesloLGMNerdFont-Regular.ttf",
            "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
        ],
        "italic": [
            "/Users/keithavery/Library/Fonts/MesloLGMNerdFont-Italic.ttf",
            "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
        ],
    },
    "elemental_harmony": {
        "title": [
            "/System/Library/Fonts/Supplemental/Zapfino.ttf",
            "/System/Library/Fonts/Supplemental/Luminari.ttf",
        ],
        "region": [
            "/System/Library/Fonts/Supplemental/Didot.ttc",
            "/System/Library/Fonts/Supplemental/Baskerville.ttc",
        ],
        "label": [
            "/System/Library/Fonts/Supplemental/Didot.ttc",
            "/System/Library/Fonts/Supplemental/Baskerville.ttc",
        ],
        "italic": [
            "/System/Library/Fonts/Supplemental/SnellRoundhand.ttc",
            "/System/Library/Fonts/Supplemental/Baskerville.ttc",
        ],
    },
}

# Current genre context — set by the overlay pipeline before rendering
_current_genre: str = "low_fantasy"


def set_genre(genre: str) -> None:
    """Set the current genre for font selection."""
    global _current_genre
    _current_genre = genre


def _try_load_font(candidates: list[str], size: int, index: int = 0) -> ImageFont.FreeTypeFont:
    """Try loading from a list of font paths."""
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size, index=index)
            except Exception:
                try:
                    return ImageFont.truetype(path, size)
                except Exception:
                    continue
    return ImageFont.load_default(size)


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Load a region label font for the current genre."""
    fonts = _GENRE_FONTS.get(_current_genre, _GENRE_FONTS["low_fantasy"])
    return _try_load_font(fonts["region"], size)


def _load_title_font(size: int) -> ImageFont.FreeTypeFont:
    """Load a decorative title font for the current genre."""
    fonts = _GENRE_FONTS.get(_current_genre, _GENRE_FONTS["low_fantasy"])
    return _try_load_font(fonts["title"], size)


def _load_italic_font(size: int) -> ImageFont.FreeTypeFont:
    """Load an italic/route label font for the current genre."""
    fonts = _GENRE_FONTS.get(_current_genre, _GENRE_FONTS["low_fantasy"])
    return _try_load_font(fonts["italic"], size, index=1)


def _load_label_font(size: int) -> ImageFont.FreeTypeFont:
    """Load a small label font (settlements, landmarks) for the current genre."""
    fonts = _GENRE_FONTS.get(_current_genre, _GENRE_FONTS["low_fantasy"])
    return _try_load_font(fonts["label"], size)


# ── Halo rendering ───────────────────────────────────────────────────

def draw_text_with_halo(
    draw: ImageDraw.ImageDraw,
    position: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int] | tuple[int, int, int, int],
    halo_color: tuple[int, int, int, int] = (255, 255, 240, 220),
    halo_width: int = 2,
) -> tuple[int, int, int, int]:
    """Draw text with a readability halo. Returns the text bounding box."""
    x, y = position
    # Draw halo by offsetting in surrounding positions
    for dx in range(-halo_width, halo_width + 1):
        for dy in range(-halo_width, halo_width + 1):
            if dx != 0 or dy != 0:
                draw.text((x + dx, y + dy), text, font=font, fill=halo_color)
    # Draw main text
    draw.text((x, y), text, font=font, fill=fill)
    bbox = draw.textbbox((x, y), text, font=font)
    return bbox


# ── Label placement (greedy 8-position) ──────────────────────────────

_OFFSETS = [
    (1, -1),   # NE (preferred default)
    (1, 1),    # SE
    (-1, -1),  # NW
    (-1, 1),   # SW
    (1, 0),    # E
    (-1, 0),   # W
    (0, -1),   # N
    (0, 1),    # S
]


def _rect_overlap(
    r1: tuple[int, int, int, int],
    r2: tuple[int, int, int, int],
) -> int:
    """Compute overlap area between two rectangles (x1, y1, x2, y2)."""
    dx = max(0, min(r1[2], r2[2]) - max(r1[0], r2[0]))
    dy = max(0, min(r1[3], r2[3]) - max(r1[1], r2[1]))
    return dx * dy


def best_label_position(
    point: tuple[int, int],
    text_size: tuple[int, int],
    occupied_rects: list[tuple[int, int, int, int]],
    offset_distance: int = 20,
    image_size: tuple[int, int] = (1024, 1024),
) -> tuple[int, int]:
    """Find the best non-overlapping label position around a point."""
    best_pos = (point[0] + offset_distance, point[1] - offset_distance)
    best_score = float("inf")

    for dx, dy in _OFFSETS:
        cx = point[0] + dx * offset_distance
        cy = point[1] + dy * offset_distance
        rect = (cx, cy, cx + text_size[0], cy + text_size[1])

        # Penalize out-of-bounds
        oob = 0
        if rect[0] < 0:
            oob += abs(rect[0])
        if rect[1] < 0:
            oob += abs(rect[1])
        if rect[2] > image_size[0]:
            oob += rect[2] - image_size[0]
        if rect[3] > image_size[1]:
            oob += rect[3] - image_size[1]

        overlap = sum(_rect_overlap(rect, r) for r in occupied_rects)
        score = overlap + oob * 10  # heavily penalize out-of-bounds

        if score < best_score:
            best_score = score
            best_pos = (cx, cy)

    return best_pos


# ── High-level label drawing functions ───────────────────────────────

def draw_region_label(
    draw: ImageDraw.ImageDraw,
    position: tuple[int, int],
    name: str,
    terrain_type: str,
    occupied: list[tuple[int, int, int, int]],
    image_size: tuple[int, int] = (1024, 1024),
) -> tuple[int, int, int, int]:
    """Draw a region name label with genre-appropriate styling."""
    style = _get_style()
    font = _load_font(18, bold=True)
    color = style.get_color(terrain_type)
    halo = style.get_halo(color)
    # Small caps for fantasy, mixed case for sci-fi/anime
    display_name = name.upper() if _current_genre == "low_fantasy" else name

    # Measure and center on position
    bbox = draw.textbbox((0, 0), display_name, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    pos = (position[0] - tw // 2, position[1] - th // 2)

    result_bbox = draw_text_with_halo(
        draw, pos, display_name, font, color,
        halo_color=halo, halo_width=style.halo_width_region,
    )
    occupied.append(result_bbox)
    return result_bbox


def draw_settlement_label(
    draw: ImageDraw.ImageDraw,
    position: tuple[int, int],
    name: str,
    settlement_type: str,
    occupied: list[tuple[int, int, int, int]],
    image_size: tuple[int, int] = (1024, 1024),
) -> tuple[int, int, int, int]:
    """Draw a settlement point marker + label."""
    style = _get_style()
    # Draw marker dot
    r = 4 if settlement_type in ("city", "town") else 3
    draw.ellipse(
        [position[0] - r, position[1] - r, position[0] + r, position[1] + r],
        fill=style.marker_settlement,
    )

    # Label
    size = 12 if settlement_type in ("city", "town") else 10
    bold = settlement_type in ("city",)
    font = _load_font(size, bold=bold)
    color = style.get_color("settlement")
    halo = style.get_halo(color)

    bbox = draw.textbbox((0, 0), name, font=font)
    text_size = (bbox[2] - bbox[0], bbox[3] - bbox[1])
    pos = best_label_position(position, text_size, occupied, image_size=image_size)

    result_bbox = draw_text_with_halo(
        draw, pos, name, font, color,
        halo_color=halo, halo_width=style.halo_width_label,
    )
    occupied.append(result_bbox)
    return result_bbox


def draw_landmark_label(
    draw: ImageDraw.ImageDraw,
    position: tuple[int, int],
    name: str,
    occupied: list[tuple[int, int, int, int]],
    image_size: tuple[int, int] = (1024, 1024),
) -> tuple[int, int, int, int]:
    """Draw a landmark marker + italic label."""
    style = _get_style()
    # Draw small diamond marker
    r = 3
    draw.polygon([
        (position[0], position[1] - r),
        (position[0] + r, position[1]),
        (position[0], position[1] + r),
        (position[0] - r, position[1]),
    ], fill=style.marker_landmark)

    font = _load_italic_font(10)
    color = style.get_color("landmark")
    halo = style.get_halo(color)

    bbox = draw.textbbox((0, 0), name, font=font)
    text_size = (bbox[2] - bbox[0], bbox[3] - bbox[1])
    pos = best_label_position(position, text_size, occupied, image_size=image_size)

    result_bbox = draw_text_with_halo(
        draw, pos, name, font, color,
        halo_color=halo, halo_width=style.halo_width_label,
    )
    occupied.append(result_bbox)
    return result_bbox


def draw_title(
    draw: ImageDraw.ImageDraw,
    title: str,
    image_size: tuple[int, int] = (1024, 1024),
) -> tuple[int, int, int, int]:
    """Draw the world title at top center."""
    style = _get_style()
    font = _load_title_font(30)
    color = style.get_color("title")
    halo = style.get_halo(color)

    bbox = draw.textbbox((0, 0), title, font=font)
    tw = bbox[2] - bbox[0]
    x = (image_size[0] - tw) // 2
    y = 30

    return draw_text_with_halo(
        draw, (x, y), title, font, color,
        halo_color=halo, halo_width=style.halo_width_title,
    )
