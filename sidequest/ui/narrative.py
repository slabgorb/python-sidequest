"""Narrative message widgets for the scrolling game log.

Each message type is a small widget styled via CSS classes.
NarratorMessage renders markdown; PlayerMessage and SystemMessage
use Rich markup via Static. InlineImage renders scene illustrations
directly within the narrative scroll like book illustrations.
"""

from __future__ import annotations

from pathlib import Path

from textual.widget import Widget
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


class InlineImage(Widget):
    """A scene illustration rendered inline within the narrative scroll.

    Uses the same terminal graphics protocol detection as ImagePanel
    to display images directly between narrative paragraphs, like
    illustrations in a book.
    """

    DEFAULT_CSS = """
    InlineImage {
        height: auto;
        max-height: 16;
        margin: 1 2;
    }

    InlineImage .inline-scene-image {
        width: 32;
        height: auto;
    }

    InlineImage .inline-image-caption {
        text-style: italic;
        color: $text-muted;
        margin: 0 0 0 2;
    }
    """

    def __init__(self, image_path: Path, description: str = "", **kwargs) -> None:
        super().__init__(**kwargs)
        self._image_path = image_path
        self._description = description
        self._image_widget = None

    def compose(self):
        from sidequest.ui.image_panel import detect_image_protocol, _make_image_widget

        protocol = detect_image_protocol()
        if protocol:
            self._image_widget = _make_image_widget(protocol, str(self._image_path))
            self._image_widget.add_class("inline-scene-image")
            yield self._image_widget
        if self._description:
            yield Static(
                f"[italic]{self._description}[/italic]",
                classes="inline-image-caption",
            )
