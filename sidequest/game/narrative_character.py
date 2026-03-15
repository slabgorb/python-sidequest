"""Narrative character model for collaborative storytelling."""

from pydantic import BaseModel, field_validator


class Relationship(BaseModel):
    """A connection between two characters."""

    target: str
    description: str

    @field_validator("target", "description")
    @classmethod
    def must_not_be_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be empty")
        return v


class NarrativeState(BaseModel):
    """A character's current narrative situation."""

    situation: str = ""
    emotional_state: str = ""
    goals: list[str] = []


class NarrativeCharacter(BaseModel):
    """A character in the collaborative storytelling game."""

    name: str
    description: str = ""
    backstory: str = ""
    personality: str = ""
    relationships: list[Relationship] = []
    narrative_state: NarrativeState = NarrativeState()

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("name must not be empty")
        return stripped
