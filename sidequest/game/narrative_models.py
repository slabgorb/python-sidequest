"""Typed Pydantic model for narrative log entries.

Replaces list[dict] with NarrativeEntry for type safety in GameState
and NarrativeLog persistence.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from sidequest.game.encounter_tag import EncounterTag


class NarrativeEntry(BaseModel):
    """A single entry in the narrative log."""

    description: str
    encounter_tags: list[EncounterTag] = Field(default_factory=list)
    speaker: str | None = None
    entry_type: str | None = None
    timestamp: str | None = None

    @field_validator("description")
    @classmethod
    def description_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("description must not be empty")
        return v
