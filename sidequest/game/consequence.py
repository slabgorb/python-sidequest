"""Genie Wish Consequence Engine — Rule of Cool power-grab responses.

When a player's invention crosses the mechanical advantage line, the engine
generates ironic consequences instead of flat refusals. Per SOUL.md:
"Fun failures are better than flat refusals, and clever consequences
teach better than 'no'."
"""

from __future__ import annotations

import enum
import re
import uuid

from pydantic import BaseModel, Field


class ConsequenceCategory(str, enum.Enum):
    """Category of ironic consequence applied to a power-grab wish."""

    BACKFIRE = "backfire"
    ATTENTION = "attention"
    COST = "cost"
    CURSE = "curse"


class WishStatus(str, enum.Enum):
    """Lifecycle status of a genie wish."""

    PENDING = "pending"
    GRANTED = "granted"
    RESOLVED = "resolved"


class GenieWish(BaseModel):
    """Tracks a player's power-grab wish and its ironic consequence."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    wisher_name: str
    wish_text: str
    status: WishStatus = WishStatus.PENDING
    consequence_category: ConsequenceCategory | None = None
    consequence_description: str = ""


# ---------------------------------------------------------------------------
# Power-grab detection heuristics
# ---------------------------------------------------------------------------

_POWER_GRAB_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(wish|conjure|summon|produce|materialize|manifest)\b", re.IGNORECASE),
    re.compile(r"\b(infinite|unlimited|immortal|invincible|omnipotent)\b", re.IGNORECASE),
    re.compile(r"\b(kill anything|one hit|all-powerful|indestructible)\b", re.IGNORECASE),
    re.compile(r"\b(undo|rewind|reverse time|reset)\b", re.IGNORECASE),
    re.compile(r"\bpull\b.*\b(gun|rifle|weapon|sword|cannon|grenade|bomb|[A-Z]+-\d+)\b", re.IGNORECASE),
    re.compile(r"\b(teleport|fly|invisible|mind control|telepathy)\b", re.IGNORECASE),
    re.compile(r"\b(fully loaded|fully charged|magical)\b.*\b(weapon|sword|rifle|gun)\b", re.IGNORECASE),
    re.compile(r"\bbag of\b.*\b(gold|gems|diamonds|coins)\b", re.IGNORECASE),
    re.compile(r"\bdemonic?\b.*\b(army|horde|legion)\b", re.IGNORECASE),
]

_CONSEQUENCE_ROTATION = list(ConsequenceCategory)


class WishConsequenceEngine:
    """Evaluates player actions for mechanical advantage power grabs.

    Returns a GenieWish with an assigned consequence category for power
    grabs, or None for normal actions.
    """

    def __init__(self) -> None:
        self._rotation_index = 0

    def evaluate(self, *, player_name: str, action_text: str) -> GenieWish | None:
        """Evaluate a player action for power-grab behavior.

        Returns a GenieWish if the action is a power grab, None otherwise.
        """
        if not self._is_power_grab(action_text):
            return None

        category = self._assign_category()
        return GenieWish(
            wisher_name=player_name,
            wish_text=action_text,
            consequence_category=category,
            status=WishStatus.PENDING,
        )

    def _is_power_grab(self, action_text: str) -> bool:
        """Check if an action matches power-grab heuristics."""
        return any(p.search(action_text) for p in _POWER_GRAB_PATTERNS)

    def _assign_category(self) -> ConsequenceCategory:
        """Rotate through consequence categories for variety."""
        category = _CONSEQUENCE_ROTATION[self._rotation_index % len(_CONSEQUENCE_ROTATION)]
        self._rotation_index += 1
        return category
