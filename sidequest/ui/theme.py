"""CSS theme generation for the game client (served via WebSocket)."""

from pathlib import Path

from sidequest.genre.models import GenreTheme

_DEFAULT_FONT = "Georgia, 'Times New Roman', serif"


def _find_font_files(fonts_dir: Path) -> list[Path]:
    """Return .woff2 font files from a directory, sorted by name."""
    if not fonts_dir.is_dir():
        return []
    return sorted(fonts_dir.glob("*.woff2"))


def _generate_font_face_css(
    font_family: str, font_files: list[Path], *, pack_dir: Path | None = None,
) -> str:
    """Generate @font-face declarations for font files.

    Uses server-relative URLs (/genre/...) so the browser can load them
    without cross-origin restrictions.
    """
    if not font_files:
        return ""
    blocks = []
    for font_file in font_files:
        if pack_dir is not None:
            try:
                rel = font_file.relative_to(pack_dir)
                url = f"/genre/{rel}"
            except ValueError:
                url = font_file.as_uri()
        else:
            url = font_file.as_uri()
        blocks.append(
            f"@font-face {{\n"
            f"  font-family: '{font_family}';\n"
            f"  src: url('{url}') format('woff2');\n"
            f"  font-display: swap;\n"
            f"}}"
        )
    return "\n\n".join(blocks)


def _extract_dinkus_glyph(theme: GenreTheme) -> str:
    """Extract the light dinkus glyph from theme extras, or default to ◇."""
    dinkus = getattr(theme, "dinkus", None)
    if isinstance(dinkus, dict):
        glyph = dinkus.get("glyph")
        if isinstance(glyph, dict):
            return glyph.get("light", "◇")
    return "◇"


def generate_web_theme_css(theme: GenreTheme, *, pack_dir: Path | None = None) -> str:
    """Generate CSS for the NarrativeView from a GenreTheme."""
    font_family = getattr(theme, "web_font_family", None)
    font = font_family or _DEFAULT_FONT
    if font != _DEFAULT_FONT and "," not in font:
        font = f"'{font}', {_DEFAULT_FONT}"

    # Generate @font-face if genre pack ships font files
    font_face_css = ""
    if font_family and pack_dir is not None:
        font_files = _find_font_files(pack_dir / "assets" / "fonts")
        font_face_css = _generate_font_face_css(font_family, font_files, pack_dir=pack_dir)

    css = ""
    if font_face_css:
        css += font_face_css + "\n\n"

    dinkus_glyph = _extract_dinkus_glyph(theme)

    css += f""":root {{
  --primary: {theme.primary};
  --secondary: {theme.secondary};
  --accent: {theme.accent};
  --background: {theme.background};
  --surface: {theme.surface};
  --text: {theme.text};
  --dinkus-glyph: '{dinkus_glyph}';
}}

body {{
  background-color: var(--background);
  color: var(--text);
  font-family: {font};
  margin: 0 auto;
  padding: 16px;
  max-width: 720px;
  line-height: 1.6;
}}

.narration-block {{
  margin-bottom: 1em;
}}

.whisper {{
  border-left: 3px solid var(--accent);
  padding-left: 12px;
  font-style: italic;
  opacity: 0.85;
}}

.scene-image {{
  max-width: 100%;
  border-radius: 4px;
  margin: 8px 0;
}}

.drop-cap-block img {{
  float: left;
  width: 80px;
  height: 80px;
  margin: 0 12px 4px 0;
}}

.visually-hidden {{
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
}}

.dinkus {{
  text-align: center;
  margin: 24px 0;
  opacity: 0.6;
  letter-spacing: 0.3em;
  font-size: 1.2em;
  user-select: none;
}}

.pull-quote {{
  text-align: center;
  font-size: 1.2em;
  font-style: italic;
  border-left: 4px solid var(--accent);
  margin: 1.5em auto;
  padding: 0.8em 1.2em;
  max-width: 85%;
}}

.session-opener {{
  font-size: 1.15em;
  border-bottom: 2px solid var(--accent);
  margin: 0 0 32px 0;
  padding: 16px 0 24px 0;
}}
"""

    if pack_dir is not None:
        override = pack_dir / "client_theme.css"
        if override.exists():
            css += "\n" + override.read_text()

    return css
