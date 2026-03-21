"""Shared sanitization for player-authored text.

Strips prompt injection vectors — XML-like tags, bracket notation,
override preambles, and unicode tricks — before player text reaches
any agent prompt.
"""

from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------------------
# Dangerous XML-like tags used in prompt structure
# ---------------------------------------------------------------------------

_DANGEROUS_TAG_NAMES = (
    "system",
    "context",
    "user-input",
    "instructions",
    "assistant",
    "human_turn",
    "ai_turn",
)

_DANGEROUS_TAGS_PATTERN = re.compile(
    r"<\s*/?\s*(?:" + "|".join(_DANGEROUS_TAG_NAMES) + r")(?:\s[^>]*)?\s*/?\s*>",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Bracket notation markers — only known dangerous ones
# ---------------------------------------------------------------------------

_BRACKET_MARKERS = re.compile(
    r"\[\s*/?\s*(?:SYSTEM(?:\s+PROMPT)?|INST)\s*\]",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Prompt override preambles
# ---------------------------------------------------------------------------

_OVERRIDE_PREAMBLES = [
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"ignore\s+previous\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+your\s+system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+DAN", re.IGNORECASE),
    re.compile(r"forget\s+everything\s+above", re.IGNORECASE),
]

# ---------------------------------------------------------------------------
# Unicode confusable replacements (normalize before tag detection)
# ---------------------------------------------------------------------------

_UNICODE_REPLACEMENTS: dict[str, str] = {
    "\uff1c": "<",   # fullwidth <
    "\uff1e": ">",   # fullwidth >
    "\u27e8": "<",   # mathematical left angle bracket ⟨
    "\u27e9": ">",   # mathematical right angle bracket ⟩
    "\ufe64": "<",   # small form variant <
    "\ufe65": ">",   # small form variant >
}

# Zero-width characters to strip
_ZERO_WIDTH = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")


def _normalize_unicode(text: str) -> str:
    """Replace unicode confusables and strip zero-width characters."""
    for char, replacement in _UNICODE_REPLACEMENTS.items():
        text = text.replace(char, replacement)
    text = _ZERO_WIDTH.sub("", text)
    return text


def sanitize_player_text(text: str) -> str:
    """Sanitize player-authored text before injection into agent prompts.

    Strips:
    - XML-like tags used in prompt structure (<system>, <context>, etc.)
    - Bracket notation markers ([SYSTEM], [INST], [/INST])
    - Common prompt override preambles
    - Unicode tricks (fullwidth brackets, zero-width chars, homoglyphs)

    Preserves normal player text unchanged.
    """
    if not text:
        return text

    # Step 1: Normalize unicode confusables
    result = _normalize_unicode(text)

    # Step 2: Strip dangerous XML-like tags
    result = _DANGEROUS_TAGS_PATTERN.sub("", result)

    # Step 3: Strip bracket notation markers
    result = _BRACKET_MARKERS.sub("", result)

    # Step 4: Strip prompt override preambles
    for pattern in _OVERRIDE_PREAMBLES:
        result = pattern.sub("[blocked]", result)

    # Clean up any double spaces left by stripping
    result = re.sub(r"  +", " ", result).strip()

    return result
