"""Narrative message widgets for the scrolling game log.

Each message type is a small widget styled via CSS classes.
NarratorMessage renders markdown; PlayerMessage and SystemMessage
use Rich markup via Static.
"""

from __future__ import annotations

from textual.widgets import Markdown, Static


class NarratorMessage(Markdown):
    """A narrator response rendered as markdown."""

    DEFAULT_CLASSES = "narrator-message"


class PlayerMessage(Static):
    """A player command echoed in the narrative."""

    DEFAULT_CLASSES = "player-message"

    def __init__(self, text: str, **kwargs) -> None:
        super().__init__(f"> {text}", **kwargs)


class SystemMessage(Static):
    """A system notice (italic, muted)."""

    DEFAULT_CLASSES = "system-message"

    def __init__(self, text: str, **kwargs) -> None:
        super().__init__(text, **kwargs)
        self.renderable: str = text


class CombatMessage(Static):
    """A combat event rendered with Rich markup."""

    DEFAULT_CLASSES = "combat-message"

    def __init__(self, text: str, **kwargs) -> None:
        super().__init__(text, **kwargs)
        self.renderable: str = text
