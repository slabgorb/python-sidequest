"""Shared formatting helpers for agent context blocks.

Extracts common patterns (character headers, stat blocks, narrative state,
relationships, bullet lists) that were duplicated across narrator, combat,
npc, and world_state agents.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.game.character import Character
    from sidequest.game.npc import NPC


def format_character_header(
    name: str,
    race: str,
    char_class: str,
    level: int,
    *,
    heading: str = "##",
) -> str:
    """Format `## Name — Race Class (Level N)` header line."""
    return f"{heading} {name} — {race} {char_class} (Level {level})"


def format_stat_line(hp: int, max_hp: int, ac: int | None = None) -> str:
    """Format `HP: X/Y | AC: Z` stat line. Omits AC when falsy."""
    parts = [f"HP: {hp}/{max_hp}"]
    if ac:
        parts.append(f"AC: {ac}")
    return " | ".join(parts)


def format_personality(personality: str, *, label: str = "Personality") -> str | None:
    """Format a personality line, or None if empty."""
    if personality:
        return f"{label}: {personality}"
    return None


def format_backstory(backstory: str) -> str | None:
    """Format a backstory line, or None if empty."""
    if backstory:
        return f"Backstory: {backstory}"
    return None


def format_relationships(relationships: list) -> str | None:
    """Format relationships as a comma-separated line, or None if empty."""
    if not relationships:
        return None
    rels = ", ".join(f"{r.target} ({r.description})" for r in relationships)
    return f"Relationships: {rels}"


def format_narrative_state(
    narrative_state: object,
    *,
    situation_label: str = "Current situation",
) -> list[str]:
    """Format narrative state fields into lines. Returns empty list if nothing set."""
    lines: list[str] = []
    ns = narrative_state
    if ns.situation:  # type: ignore[union-attr]
        lines.append(f"{situation_label}: {ns.situation}")  # type: ignore[union-attr]
    if ns.emotional_state:  # type: ignore[union-attr]
        lines.append(f"Emotional state: {ns.emotional_state}")  # type: ignore[union-attr]
    if ns.goals:  # type: ignore[union-attr]
        lines.append(f"Goals: {', '.join(ns.goals)}")  # type: ignore[union-attr]
    return lines


def format_bullet_list(items: list[str]) -> str:
    """Format a list of strings as markdown bullet points."""
    return "\n".join(f"- {item}" for item in items)


def context_boundary(section: str, position: str) -> str:
    """Return an HTML comment boundary marker."""
    return f"<!-- {position.upper()}: {section} -->"


def append_if(lines: list[str], value: str | None) -> None:
    """Append value to lines if it's not None."""
    if value is not None:
        lines.append(value)
