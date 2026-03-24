"""Format helpers for scenario prompt construction."""

from __future__ import annotations

import re


def escape_xml(text: str) -> str:
    """Escape XML-special characters in user-supplied data.

    Prevents prompt injection by ensuring user data cannot close or open
    XML tags used as prompt structure boundaries.
    """
    text = text.replace("&", "&amp;")
    text = text.replace("<", "&lt;")
    text = text.replace(">", "&gt;")
    return text
