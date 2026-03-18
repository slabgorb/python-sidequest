"""Disposition-aware NPC dialogue system.

Maps NPC disposition integers to dialogue tones, willingness to help,
and available dialogue options. Provides context building for the NPC agent.
"""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.game.npc import NPC
    from sidequest.genre.models import NpcArchetype

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DISPOSITION_FRIENDLY_THRESHOLD: int = 25
DISPOSITION_HOSTILE_THRESHOLD: int = -25


# ---------------------------------------------------------------------------
# DispositionLevel enum
# ---------------------------------------------------------------------------


class DispositionLevel(str, Enum):
    FRIENDLY = "friendly"
    NEUTRAL = "neutral"
    HOSTILE = "hostile"


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------


def classify_disposition(value: int) -> DispositionLevel:
    """Map an integer disposition to a DispositionLevel."""
    if value >= DISPOSITION_FRIENDLY_THRESHOLD:
        return DispositionLevel.FRIENDLY
    if value <= DISPOSITION_HOSTILE_THRESHOLD:
        return DispositionLevel.HOSTILE
    return DispositionLevel.NEUTRAL


# ---------------------------------------------------------------------------
# Tone
# ---------------------------------------------------------------------------

_TONES: dict[DispositionLevel, str] = {
    DispositionLevel.FRIENDLY: "warm and welcoming",
    DispositionLevel.NEUTRAL: "measured and cautious",
    DispositionLevel.HOSTILE: "cold and threatening",
}


def get_disposition_tone(level: DispositionLevel) -> str:
    """Return a tone descriptor for the given disposition level."""
    return _TONES[level]


# ---------------------------------------------------------------------------
# Willingness to help
# ---------------------------------------------------------------------------


def get_willingness_to_help(level: DispositionLevel) -> bool:
    """Return whether the NPC is willing to help at this disposition level."""
    if level == DispositionLevel.FRIENDLY:
        return True
    if level == DispositionLevel.HOSTILE:
        return False
    # Neutral — conditionally willing (not fully willing)
    return False


# ---------------------------------------------------------------------------
# Dialogue options
# ---------------------------------------------------------------------------

_FRIENDLY_OPTIONS: list[str] = [
    "Share rumors",
    "Share secrets",
    "Offer a quest",
    "Trade at a discount",
    "Ask for help",
]

_NEUTRAL_OPTIONS: list[str] = [
    "Ask for directions",
    "Trade at standard price",
    "Inquire cautiously",
]

_HOSTILE_OPTIONS: list[str] = [
    "Threaten",
    "Demand answers",
]

_DIALOGUE_OPTIONS: dict[DispositionLevel, list[str]] = {
    DispositionLevel.FRIENDLY: _FRIENDLY_OPTIONS,
    DispositionLevel.NEUTRAL: _NEUTRAL_OPTIONS,
    DispositionLevel.HOSTILE: _HOSTILE_OPTIONS,
}


def get_dialogue_options(level: DispositionLevel) -> list[str]:
    """Return available dialogue options for the given disposition level."""
    return list(_DIALOGUE_OPTIONS[level])


# ---------------------------------------------------------------------------
# Disposition modification
# ---------------------------------------------------------------------------


def modify_disposition(npc: NPC, *, delta: int) -> NPC:
    """Adjust NPC disposition by *delta*, clamping to [-100, 100]. Mutates and returns *npc*."""
    npc.disposition = max(-100, min(100, npc.disposition + delta))
    return npc


# ---------------------------------------------------------------------------
# Dialogue context builder
# ---------------------------------------------------------------------------


def build_dialogue_context(
    npc: NPC,
    *,
    archetype: NpcArchetype | None = None,
) -> str:
    """Build a disposition-aware dialogue context string for the NPC agent."""
    level = classify_disposition(npc.disposition)
    tone = get_disposition_tone(level)

    lines: list[str] = [f"## {npc.name} — Dialogue Context"]
    lines.append(f"Disposition: {level.value} (tone: {tone})")

    if npc.personality:
        lines.append(f"Personality: {npc.personality}")

    if npc.dialogue_quirks:
        lines.append(f"Dialogue quirks: {', '.join(npc.dialogue_quirks)}")

    if archetype is not None:
        if archetype.dialogue_quirks:
            arch_quirks = [
                q for q in archetype.dialogue_quirks if q not in npc.dialogue_quirks
            ]
            if arch_quirks:
                lines.append(f"Archetype quirks: {', '.join(arch_quirks)}")

    options = get_dialogue_options(level)
    lines.append(f"Available options: {', '.join(options)}")

    return "\n".join(lines)
