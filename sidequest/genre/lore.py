"""Lore formatting — builds [LORE], [FACTIONS], and [GEOGRAPHY] prompt sections."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.genre.models import Faction, Lore


def format_lore_context(lore: Lore) -> str:
    """Format lore into a [LORE] prompt section.

    Omits empty subsections. Always includes world_name.
    """
    lines = [f"[LORE]\nWorld: {lore.world_name}"]

    if lore.history:
        lines.append(f"History: {lore.history}")

    if lore.cosmology:
        lines.append(f"Cosmology: {lore.cosmology}")

    if lore.geography:
        lines.append(f"Geography: {lore.geography}")

    return "\n".join(lines)


def format_factions_context(factions: list[Faction]) -> str:
    """Format factions into a [FACTIONS] prompt section.

    Returns empty string if no factions.
    """
    if not factions:
        return ""

    lines = ["[FACTIONS]"]
    for f in factions:
        lines.append(f"- {f.name}: {f.description} (disposition: {f.disposition})")

    return "\n".join(lines)
