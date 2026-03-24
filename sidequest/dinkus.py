"""Typographical dinkus — genre-styled scene-break glyphs via CSS.

No images, no asset discovery. The glyph is configured in theme.yaml
and rendered as a styled <div class="dinkus"> in the narrative view.
"""

from __future__ import annotations

_DEFAULT_GLYPH = "\u2014 * \u2014"


def render_dinkus_html(glyph: str | None = None) -> str:
    """Render a dinkus scene-break element. Pure CSS, no images."""
    display_glyph = glyph if glyph else _DEFAULT_GLYPH
    return f'<div class="dinkus"><span>{display_glyph}</span></div>'
