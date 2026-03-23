"""Action framing classifier — SPEECH/ACTION/EMOTE/META tags on player input.

Classifies player actions into semantic categories so the narrator can
handle each input type appropriately. Rule-based classification handles
obvious cases; LLM fallback handles ambiguous inputs.
"""

from __future__ import annotations

import asyncio
import enum
import json
import logging
import re
from dataclasses import dataclass

log = logging.getLogger(__name__)


class FrameTag(str, enum.Enum):
    """Semantic framing tags for player input."""

    SPEECH = "SPEECH"
    ACTION = "ACTION"
    EMOTE = "EMOTE"
    META = "META"


@dataclass
class FramedAction:
    """A player action with its classified framing tag."""

    action: str
    tag: FrameTag
    confidence: float


# -- Rule patterns -----------------------------------------------------------

_SPEECH_VERB_PREFIXES = re.compile(
    r"^i\s+(?:say|tell|shout|whisper|ask)\b", re.IGNORECASE
)

_META_PREFIXES = re.compile(
    r"^(?:how\s+does|what\s+is|can\s+i|is\s+it\s+possible|what\s+are\s+the\s+rules)\b",
    re.IGNORECASE,
)

_EMOTE_VERB_PREFIXES = re.compile(
    r"^i\s+(?:shrug|nod|smile|frown|laugh|wince)\b", re.IGNORECASE
)


def _classify_rules(text: str) -> FramedAction:
    """Apply rule-based classification in priority order."""
    stripped = text.strip()

    # EMOTE: asterisk-wrapped (IRC/tabletop convention)
    if stripped.startswith("*") and stripped.endswith("*") and len(stripped) > 2:
        return FramedAction(action=text, tag=FrameTag.EMOTE, confidence=0.90)

    # SPEECH: starts with quotation mark
    if stripped and stripped[0] in ('"', "'", "\u201c"):
        return FramedAction(action=text, tag=FrameTag.SPEECH, confidence=0.95)

    # SPEECH: verb prefix
    if _SPEECH_VERB_PREFIXES.search(stripped):
        return FramedAction(action=text, tag=FrameTag.SPEECH, confidence=0.95)

    # META: question mark anywhere
    if "?" in stripped:
        return FramedAction(action=text, tag=FrameTag.META, confidence=0.90)

    # META: prefix match
    if _META_PREFIXES.search(stripped):
        return FramedAction(action=text, tag=FrameTag.META, confidence=0.85)

    # EMOTE: starts or ends with asterisk (single side)
    if stripped.startswith("*") or stripped.endswith("*"):
        return FramedAction(action=text, tag=FrameTag.EMOTE, confidence=0.90)

    # EMOTE: verb prefix
    if _EMOTE_VERB_PREFIXES.search(stripped):
        return FramedAction(action=text, tag=FrameTag.EMOTE, confidence=0.90)

    # ACTION: default
    return FramedAction(action=text, tag=FrameTag.ACTION, confidence=0.75)


# -- LLM fallback -----------------------------------------------------------

async def _llm_classify(text: str) -> FramedAction:
    """Use Claude Haiku to classify ambiguous input."""
    prompt = (
        "Classify this player action into exactly one category.\n"
        "Categories: SPEECH (in-character dialogue), ACTION (physical act), "
        "EMOTE (body language/internal), META (rules/out-of-character question).\n\n"
        f"Player input: {text}\n\n"
        'Respond with only JSON: {"tag": "ACTION", "confidence": 0.85}'
    )

    try:
        proc = await asyncio.create_subprocess_exec(
            "claude", "-p", prompt,
            "--model", "claude-haiku-4-5-20251001",
            "--output-format", "text",
            "--permission-mode", "bypassPermissions",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
        raw = stdout.decode().strip()
        data = json.loads(raw)
        tag = FrameTag(data["tag"].upper())
        confidence = float(data.get("confidence", 0.8))
        return FramedAction(action=text, tag=tag, confidence=confidence)
    except Exception as exc:
        log.warning("LLM classify fallback failed: %s", exc)
        return FramedAction(action=text, tag=FrameTag.ACTION, confidence=0.5)


# -- Public classifier -------------------------------------------------------

CONFIDENCE_THRESHOLD = 0.7


class FramingClassifier:
    """Classifies player input into SPEECH/ACTION/EMOTE/META frames.

    Uses rule-based patterns first; falls back to LLM for low-confidence results.
    """

    async def classify(self, text: str) -> FramedAction:
        """Classify player input text into a framing tag."""
        result = _classify_rules(text)
        if result.confidence >= CONFIDENCE_THRESHOLD:
            return result
        return await _llm_classify(text)
