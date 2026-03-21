"""Beat filtering — decide whether a narrative beat warrants image generation."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.game.state import GameState


# Keywords that suggest a significant NPC introduction
_INTRO_PATTERNS = re.compile(
    r"\b(emerges?|appears?|introduces?|announces?|steps? (forward|out|into)|"
    r"a (\w+ )?figure|stranger|cloaked|mysterious)\b",
    re.IGNORECASE,
)

# Keywords that indicate inventory/mundane/meta actions (skip these)
_SKIP_PATTERNS = re.compile(
    r"\b(inventory|add(ed|s)? .* to (your|the) inventory|picks? up|"
    r"puts? (away|down)|stores?|equips?|orders? another|"
    r"save point|current scene state|resume from|stopping point|"
    r"your character|your stats|game saved|progress saved)\b",
    re.IGNORECASE,
)

# Dialogue-heavy text: mostly quoted speech with little action
_DIALOGUE_RATIO_THRESHOLD = 0.5


def should_generate(
    text: str,
    state: GameState,
    previous_location: str | None,
) -> bool:
    """Decide whether a narrative beat should trigger image generation.

    Returns True for: location changes, combat initiation, significant NPC
    introductions, dramatic moments.

    Returns False for: minor dialogue, inventory management, repeated actions
    in the same scene.
    """
    # Location change — always generate
    if previous_location is not None and state.location != previous_location:
        return True

    # Combat initiation — always generate
    if state.combat.in_combat:
        return True

    # Skip inventory management
    if _SKIP_PATTERNS.search(text):
        return False

    # Skip dialogue-heavy beats (more than half the text is quoted speech)
    quoted = sum(len(m.group()) for m in re.finditer(r'"[^"]*"', text))
    if len(text) > 0 and quoted / len(text) > _DIALOGUE_RATIO_THRESHOLD:
        return False

    # Significant NPC introduction
    if _INTRO_PATTERNS.search(text):
        return True

    # Default: generate for any non-trivial narrative
    # The skip patterns above filter out mundane actions
    return True
