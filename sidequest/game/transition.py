"""Film-grammar transition types for narrator scene transitions.

Story 18-9: Defines transition vocabulary and selection logic that feeds
into GamePromptComposer's narrator prompt pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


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
    time_skip: bool
    is_session_start: bool


# Threshold for tension delta to be considered a "strong signal"
_TENSION_THRESHOLD = 0.4


def compute_transition_type(ctx: SceneContext) -> TransitionType:
    """Pure function: select a transition type from scene context signals.

    Priority order:
    1. Session start → cold_open
    2. Time skip → montage
    3. High→low tension delta → dissolve
    4. Low→high tension delta → smash_cut
    5. Default → none
    """
    if ctx.is_session_start:
        return TransitionType.COLD_OPEN

    if ctx.time_skip:
        return TransitionType.MONTAGE

    if ctx.previous_tension is None:
        return TransitionType.NONE

    delta = (ctx.current_tension or 0.0) - ctx.previous_tension

    if delta <= -_TENSION_THRESHOLD:
        return TransitionType.DISSOLVE

    if delta >= _TENSION_THRESHOLD:
        return TransitionType.SMASH_CUT

    return TransitionType.NONE
