"""Film-grammar transition types for narrator scene transitions.

Story 18-9: Defines transition vocabulary and selection logic that feeds
into GamePromptComposer's narrator prompt pipeline.

Story 18-6: Scene weight detection — fast travel vs full narration gating.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from sidequest.genre.models import CartographyConfig, DangerLevel, RouteDef


class TransitionType(StrEnum):
    """Cinematic transition types for scene-to-scene narration."""

    SMASH_CUT = "smash_cut"
    DISSOLVE = "dissolve"
    MATCH_CUT = "match_cut"
    FADE_TO_BLACK = "fade_to_black"
    COLD_OPEN = "cold_open"
    MONTAGE = "montage"
    NONE = "none"


@dataclass
class SceneContext:
    """Context signals used to compute the appropriate transition type."""

    previous_tension: float | None
    current_tension: float | None
    time_skip_hours: float | None
    is_session_start: bool
    last_scene_summary: str | None = None

    @property
    def time_skip(self) -> bool:
        """Backward-compat: True when a positive time skip exists."""
        return self.time_skip_hours is not None and self.time_skip_hours > 0


# Threshold for tension delta to be considered a "strong signal"
_TENSION_THRESHOLD = 0.4

# Time skip boundary between montage and fade_to_black (hours)
_FADE_THRESHOLD_HOURS = 24.0


def compute_transition_type(ctx: SceneContext) -> TransitionType:
    """Pure function: select a transition type from scene context signals.

    Priority order:
    1. Session start → cold_open
    2. time_skip_hours >= 24 → fade_to_black
    3. time_skip_hours > 0 and < 24 → montage
    4. High→low tension delta (>= 0.4) → dissolve
    5. Low→high tension delta (>= 0.4) → smash_cut
    6. Default → none
    """
    if ctx.is_session_start:
        return TransitionType.COLD_OPEN

    if ctx.time_skip_hours is not None and ctx.time_skip_hours >= _FADE_THRESHOLD_HOURS:
        return TransitionType.FADE_TO_BLACK

    if ctx.time_skip_hours is not None and ctx.time_skip_hours > 0:
        return TransitionType.MONTAGE

    if ctx.previous_tension is None:
        return TransitionType.NONE

    delta = (ctx.current_tension or 0.0) - ctx.previous_tension

    if delta <= -_TENSION_THRESHOLD:
        return TransitionType.DISSOLVE

    if delta >= _TENSION_THRESHOLD:
        return TransitionType.SMASH_CUT

    return TransitionType.NONE


# ---------------------------------------------------------------------------
# Scene weight detection (Story 18-6)
# ---------------------------------------------------------------------------

_DANGER_WEIGHT: dict[DangerLevel, float] = {
    DangerLevel.SAFE: 0.0,
    DangerLevel.MODERATE: 0.3,
    DangerLevel.DANGEROUS: 0.7,
    DangerLevel.DEADLY: 0.9,
}


def compute_scene_weight(
    route_danger: DangerLevel | None,
    tension: float | None,
    faction_flag: bool,
) -> float:
    """Pure function: compute scene weight from danger, tension, and faction signals.

    Returns max(danger_value, tension or 0.0, 0.3 if faction_flag else 0.0).
    Result is clamped to [0.0, 1.0].
    """
    danger_value = _DANGER_WEIGHT.get(route_danger, 0.0) if route_danger is not None else 0.0
    tension_value = tension if tension is not None else 0.0
    faction_value = 0.3 if faction_flag else 0.0
    return min(1.0, max(danger_value, tension_value, faction_value))


def find_route(
    cartography: CartographyConfig,
    from_id: str,
    to_id: str,
) -> RouteDef | None:
    """Bidirectional route lookup between two regions."""
    if from_id == to_id:
        return None
    for route in cartography.routes:
        if (route.from_id == from_id and route.to_id == to_id) or (
            route.from_id == to_id and route.to_id == from_id
        ):
            return route
    return None


def detect_faction_territory(description: str, faction_keywords: list[str]) -> bool:
    """Case-insensitive keyword match for faction presence in a region description."""
    if not description or not faction_keywords:
        return False
    desc_lower = description.lower()
    return any(kw.lower() in desc_lower for kw in faction_keywords)
