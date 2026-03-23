"""Typed Pydantic models for combat collections.

Replaces list[dict] with Enemy and ActiveEffect models for type safety
in CombatState and CombatPatch.
"""

from __future__ import annotations

from pydantic import BaseModel, field_validator, model_validator


class Enemy(BaseModel):
    """A combat enemy with validated stats."""

    name: str
    hp: int
    max_hp: int
    ac: int | None = None
    level: int | None = None

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name must not be empty")
        return v

    @field_validator("hp", "max_hp")
    @classmethod
    def hp_must_not_be_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("hp must not be negative")
        return v

    @model_validator(mode="after")
    def hp_must_not_exceed_max(self) -> Enemy:
        if self.hp > self.max_hp:
            raise ValueError("hp cannot exceed max_hp")
        return self


class ActiveEffect(BaseModel):
    """A combat status effect with duration tracking."""

    name: str
    duration: int
    source: str
    target: str | None = None

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name must not be empty")
        return v

    @field_validator("duration")
    @classmethod
    def duration_must_not_be_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("duration must not be negative")
        return v
