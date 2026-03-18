"""Responsive layout — breakpoint constants and panel visibility logic.

Story 4-11: Defines width breakpoints and computes which panels
should be visible at a given terminal width.
"""

from __future__ import annotations

# Breakpoint thresholds (minimum column counts)
WIDE_MIN: int = 120
MEDIUM_MIN: int = 80
NARROW_MIN: int = 60

# Panels that are always visible regardless of terminal width
_PRIORITY_PANELS: set[str] = {"narrative", "input-widget"}


def get_visible_panels(width: int) -> set[str]:
    """Return the set of panel IDs that should be visible at the given width.

    Panel IDs are returned without the '#' prefix.
    Priority panels (narrative, input-widget) are always included.
    """
    visible = set(_PRIORITY_PANELS)

    if width >= WIDE_MIN:
        visible |= {
            "image-panel",
            "quest-log",
            "party-status",
            "info-bar",
            "turn-order",
        }
    elif width >= MEDIUM_MIN:
        visible |= {"party-status", "info-bar", "turn-order"}
    elif width >= NARROW_MIN:
        visible |= {"info-bar", "turn-order"}
    # Tiny (<NARROW_MIN): only priority panels

    return visible
