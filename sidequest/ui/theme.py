"""CSS theme generation for the PySide6 game client."""

from pathlib import Path

from sidequest.genre.models import GenreTheme

_DEFAULT_FONT = "Georgia, 'Times New Roman', serif"


def generate_web_theme_css(theme: GenreTheme, *, pack_dir: Path | None = None) -> str:
    """Generate CSS for the NarrativeView from a GenreTheme."""
    font = getattr(theme, "web_font_family", None) or _DEFAULT_FONT
    if font != _DEFAULT_FONT and "," not in font:
        font = f"'{font}', {_DEFAULT_FONT}"

    css = f""":root {{
  --primary: {theme.primary};
  --secondary: {theme.secondary};
  --accent: {theme.accent};
  --background: {theme.background};
  --surface: {theme.surface};
  --text: {theme.text};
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
"""

    if pack_dir is not None:
        override = pack_dir / "client_theme.css"
        if override.exists():
            css += "\n" + override.read_text()

    return css
