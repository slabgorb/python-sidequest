"""NPC model and registry for game NPCs."""

from __future__ import annotations

import uuid
from enum import Enum
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field, field_validator

from sidequest.game.item import Inventory
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.game.validators import migrate_inventory, validate_not_blank

if TYPE_CHECKING:
    from sidequest.genre.models import NpcArchetype


_ATTITUDE_VALUES = {"friendly", "neutral", "hostile"}


class Attitude(str, Enum):
    """NPC attitude toward the player party."""

    FRIENDLY = "friendly"
    NEUTRAL = "neutral"
    HOSTILE = "hostile"


def derive_attitude(disposition: int) -> str:
    """Map a numeric disposition score to an attitude string.

    Thresholds: > 10 → friendly, < -10 → hostile, else neutral.
    """
    if disposition > 10:
        return Attitude.FRIENDLY.value
    if disposition < -10:
        return Attitude.HOSTILE.value
    return Attitude.NEUTRAL.value


class NPC(BaseModel):
    """A non-player character with narrative identity and mechanical stats."""

    # Identity
    id: str = ""
    name: str
    role: str
    location: str = ""

    # Locked identity — set once on first encounter, never overwritten
    pronouns: str = ""
    appearance: str = ""

    # Narrative
    description: str = ""
    personality: str = ""
    backstory: str = ""
    dialogue_quirks: list[str] = []
    relationships: list[Relationship] = []
    narrative_state: NarrativeState = Field(default_factory=NarrativeState)

    # Voice
    voice_id: int | None = None

    # Mechanical
    disposition: int = 0
    attitude: str = "neutral"
    level: int = 1
    hp: int = 10
    max_hp: int = 10
    ac: int = 10
    stats: dict[str, int] = {}
    inventory: Inventory = Field(default_factory=Inventory)

    @field_validator("inventory", mode="before")
    @classmethod
    def _migrate_inventory(cls, v: object) -> object:
        return migrate_inventory(v)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, v: str) -> str:
        return validate_not_blank(v, "name")

    @field_validator("role")
    @classmethod
    def role_must_not_be_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("role must not be empty")
        return stripped

    @field_validator("attitude")
    @classmethod
    def attitude_must_be_valid(cls, v: str) -> str:
        if v not in _ATTITUDE_VALUES:
            raise ValueError(f"attitude must be one of {_ATTITUDE_VALUES}, got '{v}'")
        return v

    def model_post_init(self, __context: object) -> None:
        if not self.id:
            self.id = str(uuid.uuid4())


class NPCRegistry(BaseModel):
    """Registry of NPCs and archetypes with CRUD operations and lookup."""

    npcs: list[NPC] = []
    # untyped to avoid circular Pydantic resolution
    archetypes: list = []  # list[NpcArchetype]

    def add(self, npc: NPC) -> NPC:
        if any(n.id == npc.id for n in self.npcs):
            raise ValueError(f"NPC with id '{npc.id}' already exists")
        self.npcs.append(npc)
        return npc

    def get(self, npc_id: str) -> NPC:
        for npc in self.npcs:
            if npc.id == npc_id:
                return npc
        raise KeyError(npc_id)

    def update(self, npc: NPC) -> NPC:
        for i, existing in enumerate(self.npcs):
            if existing.id == npc.id:
                self.npcs[i] = npc
                return npc
        raise KeyError(npc.id)

    def remove(self, npc_id: str) -> NPC:
        for i, npc in enumerate(self.npcs):
            if npc.id == npc_id:
                return self.npcs.pop(i)
        raise KeyError(npc_id)

    def find_by_role(self, role: str) -> list[NPC]:
        return [npc for npc in self.npcs if npc.role.lower() == role.lower()]

    def get_npcs_by_attitude(self, attitude: str) -> list[NPC]:
        return [npc for npc in self.npcs if npc.attitude == attitude]

    # Archetype management

    def add_archetype(self, archetype: NpcArchetype) -> None:
        if any(a.id == archetype.id for a in self.archetypes):
            raise ValueError(f"Archetype with id '{archetype.id}' already exists")
        self.archetypes.append(archetype)

    def get_archetype(self, archetype_id: str) -> NpcArchetype:
        for arch in self.archetypes:
            if arch.id == archetype_id:
                return arch
        raise KeyError(archetype_id)

    def find_archetypes_by_name(self, name: str) -> list[NpcArchetype]:
        return [a for a in self.archetypes if a.name.lower() == name.lower()]

    def list_archetypes(self) -> list[NpcArchetype]:
        return list(self.archetypes)

    def remove_archetype(self, archetype_id: str) -> NpcArchetype:
        for i, arch in enumerate(self.archetypes):
            if arch.id == archetype_id:
                return self.archetypes.pop(i)
        raise KeyError(archetype_id)

    def load_archetypes(self, archetypes: list[NpcArchetype]) -> None:
        for arch in archetypes:
            self.add_archetype(arch)

    def __len__(self) -> int:
        return len(self.npcs)

    def __iter__(self):
        return iter(self.npcs)

    def __contains__(self, npc_id: str) -> bool:
        return any(npc.id == npc_id for npc in self.npcs)
