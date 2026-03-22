"""NarrationSegment — audience-tagged narration output model.

Each segment of narrator output is tagged with who should see it:
- ALL: every connected player
- SPECIFIC_PLAYER: only the named player
- NPC_ONLY: server-side only, never sent to clients

This enables asymmetric information delivery — the narrator can whisper
secrets to one player while the rest of the party sees something different.
"""

from __future__ import annotations

import enum

from pydantic import BaseModel, field_validator

from sidequest.game.validators import validate_not_blank


class Audience(str, enum.Enum):
    """Who should receive a narration segment."""

    ALL = "all"
    SPECIFIC_PLAYER = "player"
    NPC_ONLY = "npc_only"


class NarrationSegment(BaseModel):
    """A tagged fragment of narrator output."""

    text: str
    audience: Audience
    target_player: str | None = None
    tags: set[str] = set()

    @field_validator("text")
    @classmethod
    def text_not_empty(cls, v: str) -> str:
        return validate_not_blank(v, "text")

    @classmethod
    def from_text(cls, text: str) -> NarrationSegment:
        """Create a single ALL-audience segment from flat text."""
        return cls(text=text, audience=Audience.ALL)

    @classmethod
    def from_text_to_list(cls, text: str) -> list[NarrationSegment]:
        """Create a single-element list from flat text."""
        return [cls.from_text(text)]


def filter_segments_for_player(
    segments: list[NarrationSegment], player_name: str
) -> list[NarrationSegment]:
    """Filter segments to only those visible to a specific player."""
    result = []
    for seg in segments:
        if seg.audience == Audience.ALL:
            result.append(seg)
        elif seg.audience == Audience.SPECIFIC_PLAYER and seg.target_player == player_name:
            result.append(seg)
        # NPC_ONLY segments are never included
    return result


def segments_to_text(segments: list[NarrationSegment]) -> str:
    """Join segment texts into a single narration string."""
    return "\n\n".join(seg.text for seg in segments)
