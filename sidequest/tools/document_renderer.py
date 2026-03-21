"""Document renderer — in-game scrolls, letters, terminal screens.

Renders readable text onto genre-specific document templates with
perspective warping so the text follows the surface angle/curvature.
Templates are PNG + YAML pairs stored in genre_packs/{genre}/assets/documents/.

Usage:
    python -m sidequest.tools.document_renderer --genre low_fantasy --template scroll \
        --title "Royal Decree" --body "All citizens shall report to the keep at dawn."
    python -m sidequest.tools.document_renderer --genre mutant_wasteland --template terminal \
        --title "SYSTEM ALERT" --body "Radiation levels critical. Evacuate sector 7."
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import click
import numpy as np
import yaml
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from rich.console import Console

from sidequest.tools.map_labels import (
    _load_font,
    _load_italic_font,
    _load_label_font,
    _load_title_font,
    set_genre,
)

console = Console()

# ── Template discovery ──────────────────────────────────────────────

GENRE_PACKS_DIR = Path(__file__).resolve().parent.parent.parent / "genre_packs"


def _template_dir(genre: str) -> Path:
    return GENRE_PACKS_DIR / genre / "assets" / "documents"


def load_template(genre: str, template_name: str) -> tuple[Image.Image, dict]:
    """Load a document template image and its YAML metadata."""
    tdir = _template_dir(genre)
    yaml_path = tdir / f"{template_name}.yaml"
    if not yaml_path.exists():
        raise FileNotFoundError(f"Template not found: {yaml_path}")

    with open(yaml_path) as f:
        meta = yaml.safe_load(f)

    img_path = tdir / meta["image"]
    if not img_path.exists():
        raise FileNotFoundError(f"Template image not found: {img_path}")

    img = Image.open(img_path).convert("RGBA")
    return img, meta


def list_templates(genre: str) -> list[str]:
    """List available template names for a genre."""
    tdir = _template_dir(genre)
    if not tdir.exists():
        return []
    return [p.stem for p in tdir.glob("*.yaml")]


# ── Perspective warp ────────────────────────────────────────────────

def find_perspective_coeffs(
    source: list[list[int]], target: list[list[int]]
) -> list[float]:
    """Compute 8 perspective transform coefficients.

    Maps source quad (flat text) to target quad (document surface).
    Both are lists of 4 [x, y] corner points.
    """
    matrix = []
    for s, t in zip(source, target):
        matrix.append([t[0], t[1], 1, 0, 0, 0, -s[0] * t[0], -s[0] * t[1]])
        matrix.append([0, 0, 0, t[0], t[1], 1, -s[1] * t[0], -s[1] * t[1]])
    A = np.matrix(matrix, dtype=float)
    B = np.array([c for p in source for c in p], dtype=float)
    res = np.dot(np.linalg.inv(A.T * A) * A.T, B)
    return np.array(res).reshape(8).tolist()


# ── Text rendering ──────────────────────────────────────────────────

_FONT_LOADERS = {
    "title": _load_title_font,
    "label": _load_label_font,
    "body": _load_font,
    "italic": _load_italic_font,
}


def _get_font(font_role: str, size: int):
    loader = _FONT_LOADERS.get(font_role, _load_label_font)
    return loader(size)


def render_text_block(
    text: str,
    width: int,
    height: int,
    font_role: str = "label",
    font_size: int = 14,
    color: tuple[int, int, int] = (40, 30, 20),
    line_spacing: float = 1.4,
    align: str = "left",
) -> Image.Image:
    """Render wrapped text onto a transparent RGBA image."""
    font = _get_font(font_role, font_size)
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Measure a single line height
    bbox = draw.textbbox((0, 0), "Ag", font=font)
    line_h = int((bbox[3] - bbox[1]) * line_spacing)

    # Word-wrap to fit width using actual font metrics
    sample = "ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz"
    avg_bbox = draw.textbbox((0, 0), sample, font=font)
    avg_char_w = max(1, (avg_bbox[2] - avg_bbox[0]) // len(sample))
    chars_per_line = max(1, (width - 8) // avg_char_w - 1)
    lines = []
    for paragraph in text.split("\n"):
        if paragraph.strip() == "":
            lines.append("")
        else:
            lines.extend(textwrap.wrap(paragraph, width=chars_per_line))

    y = 0
    for line in lines:
        if y + line_h > height:
            break
        if align == "center":
            lbox = draw.textbbox((0, 0), line, font=font)
            lw = lbox[2] - lbox[0]
            x = (width - lw) // 2
        else:
            x = 0
        draw.text((x, y), line, font=font, fill=(*color, 255))
        y += line_h

    return img


# ── Compositing ─────────────────────────────────────────────────────

def warp_and_composite(
    template: Image.Image,
    text_img: Image.Image,
    target_corners: list[list[int]],
    blend_mode: str = "multiply",
) -> Image.Image:
    """Warp text_img to target_corners and composite onto template."""
    tw, th = text_img.size
    source_corners = [[0, 0], [tw, 0], [tw, th], [0, th]]

    coeffs = find_perspective_coeffs(source_corners, target_corners)

    # Warp the text image into template space
    warped = text_img.transform(
        template.size,
        Image.PERSPECTIVE,
        coeffs,
        Image.BICUBIC,
    )

    if blend_mode == "multiply":
        # Multiply blending: text picks up paper/screen texture
        # Convert text to RGB for multiply, preserve alpha from warp
        text_rgb = warped.convert("RGB")
        tmpl_rgb = template.convert("RGB")
        blended_rgb = ImageChops.multiply(tmpl_rgb, text_rgb)

        # Only apply where text has alpha
        alpha = warped.split()[3]
        # Strengthen alpha slightly for readability
        result = template.copy()
        blended_rgba = blended_rgb.copy()
        blended_rgba.putalpha(alpha)
        result = Image.alpha_composite(result, blended_rgba)
    else:
        # Simple alpha composite
        result = Image.alpha_composite(template, warped)

    return result


# ── High-level render ───────────────────────────────────────────────

def render_document(
    genre: str,
    template_name: str,
    texts: dict[str, str],
    output_path: Path | None = None,
) -> Image.Image:
    """Render a complete document.

    Args:
        genre: Genre pack name.
        template_name: Template name (e.g. "scroll", "terminal").
        texts: Zone name → text content mapping (e.g. {"title": "...", "body": "..."}).
        output_path: If provided, save result here.

    Returns:
        Rendered PIL Image.
    """
    set_genre(genre)
    template_img, meta = load_template(genre, template_name)
    result = template_img.copy()

    for zone in meta.get("text_zones", []):
        zone_name = zone["name"]
        text = texts.get(zone_name)
        if not text:
            continue

        corners = zone["corners"]
        font_role = zone.get("font_role", "label")
        font_size = zone.get("size", 14)
        color = tuple(zone.get("color", [40, 30, 20]))
        line_spacing = zone.get("line_spacing", 1.4)
        align = zone.get("align", "left")
        blend = zone.get("blend", "multiply")

        # Compute text block size from corner bounds
        xs = [c[0] for c in corners]
        ys = [c[1] for c in corners]
        text_w = max(xs) - min(xs)
        text_h = max(ys) - min(ys)

        text_img = render_text_block(
            text, text_w, text_h,
            font_role=font_role,
            font_size=font_size,
            color=color,
            line_spacing=line_spacing,
            align=align,
        )

        result = warp_and_composite(result, text_img, corners, blend_mode=blend)

    result_rgb = result.convert("RGB")

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        result_rgb.save(str(output_path), quality=95)
        size_kb = output_path.stat().st_size // 1024
        console.print(f"[green]Saved: {output_path} ({size_kb}KB)[/green]")

    return result_rgb


# ── Template generators (v1 — Pillow-drawn) ────────────────────────

def generate_parchment_scroll(output_dir: Path, width: int = 500, height: int = 700) -> None:
    """Generate a parchment scroll template image."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Aged parchment background
    parchment = (215, 195, 160, 255)
    edge_dark = (180, 160, 130, 255)

    # Main parchment body with rounded edges
    margin = 30
    draw.rounded_rectangle(
        [margin, margin, width - margin, height - margin],
        radius=12,
        fill=parchment,
        outline=edge_dark,
        width=2,
    )

    # Scroll roll tops and bottoms
    roll_h = 25
    draw.rounded_rectangle(
        [margin - 5, margin - 5, width - margin + 5, margin + roll_h],
        radius=8,
        fill=(190, 170, 140, 255),
        outline=(150, 130, 100, 255),
        width=2,
    )
    draw.rounded_rectangle(
        [margin - 5, height - margin - roll_h, width - margin + 5, height - margin + 5],
        radius=8,
        fill=(190, 170, 140, 255),
        outline=(150, 130, 100, 255),
        width=2,
    )

    # Texture: add noise for paper grain
    import random
    for _ in range(3000):
        x = random.randint(margin, width - margin)
        y = random.randint(margin, height - margin)
        shade = random.randint(-15, 15)
        r, g, b = parchment[0] + shade, parchment[1] + shade, parchment[2] + shade
        draw.point((x, y), fill=(r, g, b, 40))

    # Age stains
    for _ in range(5):
        cx = random.randint(margin + 40, width - margin - 40)
        cy = random.randint(margin + 40, height - margin - 40)
        r = random.randint(20, 50)
        stain = (190, 165, 120, random.randint(20, 50))
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=stain)

    # Soften
    img = img.filter(ImageFilter.GaussianBlur(radius=0.5))

    img.save(str(output_dir / "scroll.png"))


def generate_wax_letter(output_dir: Path, width: int = 460, height: int = 620) -> None:
    """Generate a wax-sealed letter template."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Cream paper
    paper = (235, 225, 205, 255)
    draw.rectangle([20, 20, width - 20, height - 20], fill=paper, outline=(200, 185, 160), width=1)

    # Fold lines
    fold_y = height // 3
    draw.line([(30, fold_y), (width - 30, fold_y)], fill=(200, 185, 160, 120), width=1)
    draw.line([(30, fold_y * 2), (width - 30, fold_y * 2)], fill=(200, 185, 160, 120), width=1)

    # Paper grain
    import random
    for _ in range(2000):
        x = random.randint(20, width - 20)
        y = random.randint(20, height - 20)
        shade = random.randint(-10, 10)
        r, g, b = paper[0] + shade, paper[1] + shade, paper[2] + shade
        draw.point((x, y), fill=(r, g, b, 30))

    # Wax seal at bottom center
    seal_cx, seal_cy = width // 2, height - 70
    seal_r = 22
    draw.ellipse(
        [seal_cx - seal_r, seal_cy - seal_r, seal_cx + seal_r, seal_cy + seal_r],
        fill=(160, 30, 30, 230),
        outline=(120, 20, 20, 255),
        width=2,
    )
    # Seal emboss lines
    for r in [8, 14]:
        draw.ellipse(
            [seal_cx - r, seal_cy - r, seal_cx + r, seal_cy + r],
            outline=(140, 25, 25, 180),
            width=1,
        )

    img.save(str(output_dir / "letter.png"))


def generate_terminal_screen(output_dir: Path, width: int = 520, height: int = 400) -> None:
    """Generate a cracked terminal screen template."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Dark screen with bezel
    bezel = (60, 55, 50, 255)
    screen = (10, 18, 12, 255)
    draw.rounded_rectangle([0, 0, width, height], radius=8, fill=bezel)
    draw.rounded_rectangle([15, 15, width - 15, height - 15], radius=4, fill=screen)

    # Scanlines
    for y in range(15, height - 15, 3):
        draw.line([(15, y), (width - 15, y)], fill=(15, 25, 18, 80), width=1)

    # Screen glow gradient (subtle green tint at center)
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    cx, cy = width // 2, height // 2
    for r in range(min(cx, cy), 0, -4):
        alpha = max(0, min(30, int(30 * (1 - r / min(cx, cy)))))
        glow_draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(0, 40, 0, alpha))
    img = Image.alpha_composite(img, glow)

    # Cracks
    import random
    crack_start = (random.randint(width // 3, width * 2 // 3), 15)
    points = [crack_start]
    for _ in range(6):
        last = points[-1]
        nx = last[0] + random.randint(-30, 30)
        ny = last[1] + random.randint(20, 50)
        if ny > height - 15:
            break
        points.append((nx, ny))
    draw = ImageDraw.Draw(img)
    for i in range(len(points) - 1):
        draw.line([points[i], points[i + 1]], fill=(40, 50, 45, 160), width=1)

    img.save(str(output_dir / "terminal.png"))


def generate_all_templates() -> None:
    """Generate all v1 template images."""
    lf_dir = _template_dir("low_fantasy")
    lf_dir.mkdir(parents=True, exist_ok=True)
    generate_parchment_scroll(lf_dir)
    generate_wax_letter(lf_dir)

    mw_dir = _template_dir("mutant_wasteland")
    mw_dir.mkdir(parents=True, exist_ok=True)
    generate_terminal_screen(mw_dir)

    console.print("[green]Generated all v1 document templates.[/green]")


# ── CLI ─────────────────────────────────────────────────────────────

@click.command()
@click.option("--genre", required=True, help="Genre pack name")
@click.option("--template", "template_name", required=True, help="Template name (e.g. scroll, letter, terminal)")
@click.option("--title", default=None, help="Title text")
@click.option("--body", default=None, help="Body text")
@click.option("--output", default=None, type=click.Path(), help="Output path")
@click.option("--generate-templates", is_flag=True, help="Generate v1 template images")
@click.option("--list", "list_only", is_flag=True, help="List available templates")
def cli(
    genre: str,
    template_name: str,
    title: str | None,
    body: str | None,
    output: str | None,
    generate_templates: bool,
    list_only: bool,
) -> None:
    """Render in-game documents with perspective-warped text."""
    if generate_templates:
        generate_all_templates()
        return

    if list_only:
        templates = list_templates(genre)
        if templates:
            console.print(f"[bold]Templates for {genre}:[/bold]")
            for t in templates:
                console.print(f"  - {t}")
        else:
            console.print(f"[yellow]No templates found for {genre}[/yellow]")
        return

    texts: dict[str, str] = {}
    if title:
        texts["title"] = title
    if body:
        texts["body"] = body

    if not texts:
        console.print("[red]Provide --title and/or --body text.[/red]")
        return

    out_path = Path(output) if output else _template_dir(genre) / f"{template_name}_rendered.png"

    try:
        render_document(genre, template_name, texts, output_path=out_path)
    except FileNotFoundError as e:
        console.print(f"[red]{e}[/red]")
        console.print("[yellow]Run with --generate-templates first to create base images.[/yellow]")


if __name__ == "__main__":
    cli()
