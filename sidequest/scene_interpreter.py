"""SceneInterpreter — rules-based narrative to StageCue extraction.

Applies pattern-matching rules to narrative text and game state to produce
structured StageCue objects that the Renderer can consume.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from sidequest.renderer.models import RenderTier, StageCue

if TYPE_CHECKING:
    from sidequest.game.state import GameState
    from sidequest.genre.models import GenrePack

_MAX_CUES = 2

# Rules are checked in priority order — highest priority first.
# Each rule returns a StageCue or None.

_LOCATION_PATTERNS = re.compile(
    r"\b(?:enters?|arrives?|step\s+into|emerges?|come[s]?\s+upon)\b",
    re.IGNORECASE,
)

_COMBAT_PATTERNS = re.compile(
    r"\b(?:attacks?|lunges?|charges?|draws?\s+(?:her|his|their|its)?\s*(?:weapon|sword|dagger|blade)|"
    r"swings?|spell\s+crackles?|initiative)\b",
    re.IGNORECASE,
)

_PORTRAIT_INDICATORS = re.compile(
    r"\b(?:woman|man|figure|person|stranger|elf|dwarf|orc)\b.*"
    r"\b(?:wear|cloak|armor|scar|eye|face|pendant|tall|short)\b",
    re.IGNORECASE | re.DOTALL,
)

_ATMOSPHERE_PATTERNS = re.compile(
    r"\b(?:fog|mist|darkness|shadow|torchlight|flicker|gloom|fades|rolls?\s+in)\b",
    re.IGNORECASE,
)

_MAGIC_PATTERNS = re.compile(
    r"\b(?:arcane|magic|spell|shimmer|portal|divine|radiance|glyph|explosion|enchant)\b",
    re.IGNORECASE,
)


def _truncate(text: str, max_len: int) -> str:
    """Truncate text at a word boundary, avoiding mid-word splits."""
    if len(text) <= max_len:
        return text
    truncated = text[:max_len]
    # Find the last space to avoid cutting mid-word
    last_space = truncated.rfind(" ")
    if last_space > max_len // 2:
        return truncated[:last_space]
    return truncated


def _is_dialogue_only(text: str) -> bool:
    """Return True if the narrative is purely dialogue with no visual action."""
    stripped = text.strip()
    if not stripped:
        return True
    # Check if the text is primarily quoted speech
    lines = [line.strip() for line in stripped.split("\n") if line.strip()]
    for line in lines:
        if not re.match(
            r'^["\u201c\u2018].*["\u201d\u2019][,.]?\s*(?:\w+\s+)*(?:says?|said|mutter|mutters|whisper|whispers|shout|shouts|ask|asks|replie[sd]?|grumble[sd]?|growl[sd]?|laugh[sed]*)\w*\.?$',
            line,
            re.IGNORECASE,
        ):
            return False
    return True


def _extract_location_subject(narrative: str) -> str:
    """Pull out the location noun phrase from a location-change sentence."""
    # Try to grab the last noun phrase after location keywords
    match = re.search(
        r"\b(?:enters?|arrives?\s+at|step\s+into|emerges?\s+into|come[s]?\s+upon)\s+(?:the\s+|a\s+|an\s+)?([\w\s]+?)(?:\.|,|!|\Z)",
        narrative,
        re.IGNORECASE,
    )
    if match:
        return match.group(1).strip()
    return narrative[:80]


class SceneInterpreter:
    """Extract StageCue objects from narrative text using pattern-matching rules."""

    def __init__(self, genre_pack: GenrePack | None = None) -> None:
        self._genre_pack = genre_pack

    def _substitute_vars(self, narrative: str, state: GameState) -> str:
        """Replace template variables with values from game state."""
        player_name = state.characters[0].name if state.characters else "Adventurer"
        replacements = {
            "player_name": player_name,
            "location": state.location,
            "time_of_day": state.time_of_day,
        }
        for key, value in replacements.items():
            narrative = narrative.replace(f"{{{key}}}", value)
        return narrative

    def interpret(self, narrative: str, state: GameState) -> list[StageCue]:
        """Interpret narrative text and return up to _MAX_CUES StageCue objects.

        Rules are evaluated in priority order:
        1. Location change → LANDSCAPE
        2. Combat initiation → TACTICAL_SKETCH
        3. Character introduction → PORTRAIT
        4. Special effects → SCENE_ILLUSTRATION (tagged)
        5. Mood/atmosphere → SCENE_ILLUSTRATION

        Pure dialogue and empty text produce no cues.
        """
        if not narrative.strip():
            return []

        narrative = self._substitute_vars(narrative, state)

        if _is_dialogue_only(narrative):
            return []

        character_names = [c.name for c in state.characters]
        cues: list[StageCue] = []

        # Rule 1: Location change → LANDSCAPE
        if _LOCATION_PATTERNS.search(narrative):
            subject = _extract_location_subject(narrative)
            mood = f"{state.time_of_day}, {_detect_mood(narrative)}"
            cues.append(
                StageCue(
                    tier=RenderTier.LANDSCAPE,
                    subject=subject,
                    mood=mood,
                    location=state.location,
                    characters=character_names,
                )
            )

        # Rule 2: Combat → TACTICAL_SKETCH
        if _COMBAT_PATTERNS.search(narrative):
            cues.append(
                StageCue(
                    tier=RenderTier.TACTICAL_SKETCH,
                    subject=_truncate(narrative, 120),
                    tags=["combat"],
                    characters=character_names,
                    location=state.location,
                )
            )

        # Rule 3: Character introduction → PORTRAIT
        if _PORTRAIT_INDICATORS.search(narrative) and len(narrative) > 60:
            cues.append(
                StageCue(
                    tier=RenderTier.PORTRAIT,
                    subject=_truncate(narrative, 200),
                    characters=character_names,
                    location=state.location,
                )
            )

        # Rule 4: Special effects → SCENE_ILLUSTRATION (tagged)
        if _MAGIC_PATTERNS.search(narrative):
            tags = []
            if re.search(
                r"\b(?:arcane|magic|spell|shimmer|divine|radiance|glyph|enchant)\b",
                narrative,
                re.IGNORECASE,
            ):
                tags.append("magic")
            if re.search(r"\b(?:explosion|portal)\b", narrative, re.IGNORECASE):
                tags.append("special_effect")
            if not tags:
                tags.append("special_effect")
            cues.append(
                StageCue(
                    tier=RenderTier.SCENE_ILLUSTRATION,
                    subject=_truncate(narrative, 120),
                    tags=tags,
                    mood=_detect_mood(narrative),
                    location=state.location,
                )
            )

        # Rule 5: Atmosphere → SCENE_ILLUSTRATION (only if no special effect already)
        if (
            _ATMOSPHERE_PATTERNS.search(narrative)
            and not _LOCATION_PATTERNS.search(narrative)
            and not any(c.tier == RenderTier.SCENE_ILLUSTRATION for c in cues)
        ):
            mood = _detect_mood(narrative)
            cues.append(
                StageCue(
                    tier=RenderTier.SCENE_ILLUSTRATION,
                    subject=_truncate(narrative, 120),
                    mood=mood,
                    location=state.location,
                    characters=character_names,
                )
            )

        return cues[:_MAX_CUES]


def _detect_mood(narrative: str) -> str:
    """Infer a mood string from narrative atmosphere keywords."""
    lower = narrative.lower()
    if any(w in lower for w in ("fog", "mist", "shadow", "gloom", "dark")):
        return "ominous"
    if any(w in lower for w in ("torch", "flicker", "dim", "candle")):
        return "tense"
    if any(w in lower for w in ("radiance", "divine", "light", "shimmer", "arcane")):
        return "mystical"
    if any(w in lower for w in ("explosion", "crack", "burst")):
        return "dramatic"
    if "fade" in lower:
        return "melancholic"
    return "atmospheric"
