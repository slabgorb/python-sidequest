"""Encounter tagging for narrative log entries.

Tags narrative log entries with encounter metadata (NPC ID, archetype,
encounter type) so entries can be filtered and queried later.
"""

from __future__ import annotations

from pydantic import BaseModel, field_validator


class EncounterTag(BaseModel):
    """Metadata tag linking a narrative log entry to an NPC encounter."""

    npc_id: str
    encounter_type: str
    archetype_id: str | None = None
    notes: str | None = None

    @field_validator("npc_id")
    @classmethod
    def npc_id_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("npc_id must not be empty")
        return v

    @field_validator("encounter_type")
    @classmethod
    def encounter_type_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("encounter_type must not be empty")
        return v


def tag_narrative_entry(entry: dict, tag: EncounterTag) -> dict:
    """Return a new dict with the tag appended to encounter_tags."""
    result = dict(entry)
    existing = list(result.get("encounter_tags", []))
    existing.append(tag.model_dump())
    result["encounter_tags"] = existing
    return result


def get_encounter_tags(entry: dict) -> list[EncounterTag]:
    """Extract all EncounterTag objects from a narrative entry."""
    raw = entry.get("encounter_tags", [])
    return [EncounterTag(**t) for t in raw]


def find_entries_by_npc(entries: list[dict], npc_id: str) -> list[dict]:
    """Return entries that have at least one tag matching the given NPC ID."""
    return [
        e
        for e in entries
        if any(t["npc_id"] == npc_id for t in e.get("encounter_tags", []))
    ]


def find_entries_by_encounter_type(
    entries: list[dict], encounter_type: str
) -> list[dict]:
    """Return entries that have at least one tag matching the encounter type."""
    return [
        e
        for e in entries
        if any(
            t["encounter_type"] == encounter_type for t in e.get("encounter_tags", [])
        )
    ]


def find_entries_by_archetype(entries: list[dict], archetype_id: str) -> list[dict]:
    """Return entries that have at least one tag matching the archetype ID."""
    return [
        e
        for e in entries
        if any(
            t.get("archetype_id") == archetype_id for t in e.get("encounter_tags", [])
        )
    ]


def get_npc_encounter_history(entries: list[dict], npc_id: str) -> list[str]:
    """Return ordered list of encounter types for a specific NPC."""
    history: list[str] = []
    for entry in entries:
        for tag in entry.get("encounter_tags", []):
            if tag["npc_id"] == npc_id:
                history.append(tag["encounter_type"])
    return history
