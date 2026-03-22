"""DocumentEvent — in-game document rendering events.

Tracks when documents (scrolls, letters, terminal screens) should be rendered
during gameplay. Used by the orchestrator to call the document renderer and
attach rendered output to messages sent to clients.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, field_validator


class DocumentPayload(BaseModel):
    """Reference to a rendered document image, carried in messages to clients."""

    path: Path
    template_name: str
    title: str


class DocumentEvent(BaseModel):
    """Event requesting an in-game document be rendered.

    Created when the narrator mentions a document (scroll, letter, terminal)
    that should be visually rendered for the player.
    """

    genre: str
    template_name: str
    title: str
    body_text: str
    extra_metadata: dict[str, Any] = {}
    source_agent: str | None = None

    @field_validator("genre")
    @classmethod
    def genre_not_empty(cls, v: str) -> str:
        if not v:
            raise ValueError("genre must not be empty")
        return v

    @field_validator("template_name")
    @classmethod
    def template_name_not_empty(cls, v: str) -> str:
        if not v:
            raise ValueError("template_name must not be empty")
        return v

    def to_render_texts(self) -> dict[str, str]:
        """Build the texts dict expected by render_document()."""
        return {"title": self.title, "body": self.body_text}

    def to_payload(self, rendered_path: Path) -> DocumentPayload:
        """Create a DocumentPayload after rendering completes."""
        return DocumentPayload(
            path=rendered_path,
            template_name=self.template_name,
            title=self.title,
        )
