"""Genre theme to Textual CSS conversion."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.genre.models import GenreTheme


def generate_theme_css(theme: GenreTheme) -> str:
    """Convert a GenreTheme into Textual CSS rules for the SidequestApp."""
    lines: list[str] = []

    # Screen-level background and text color
    lines.append("Screen {")
    lines.append(f"    background: {theme.background};")
    lines.append(f"    color: {theme.text};")
    lines.append("}")

    # Panel definitions: (selector, default_border_color)
    panels = [
        ("#narrative", theme.primary),
        ("#party-status", theme.secondary),
        ("#image-panel", theme.secondary),
        ("#info-bar", theme.accent),
    ]

    for selector, default_border in panels:
        panel_name = selector.lstrip("#")
        override = theme.panel_overrides.get(panel_name, {})
        border_color = override.get("border_color", default_border)

        lines.append(f"{selector} {{")
        lines.append(f"    border: {theme.border_style} {border_color};")
        lines.append(f"    background: {theme.surface};")
        lines.append(f"    color: {theme.text};")
        lines.append("}")

    # Character sheet overlay
    lines.append("#character-sheet {")
    lines.append(f"    border: {theme.border_style} {theme.primary};")
    lines.append(f"    background: {theme.surface};")
    lines.append(f"    color: {theme.text};")
    lines.append("}")

    # Character creation screen
    lines.append("#creation-container {")
    lines.append(f"    border: {theme.border_style} {theme.primary};")
    lines.append(f"    background: {theme.surface};")
    lines.append(f"    color: {theme.text};")
    lines.append("}")

    return "\n".join(lines) + "\n"
