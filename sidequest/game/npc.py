"""NPC model and registry for game NPCs."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from pydantic import BaseModel, field_validator

if TYPE_CHECKING:
    from sidequest.genre.models import NpcArchetype


class NPC(BaseModel):
    """A non-player character with narrative identity and mechanical stats."""

    # Identity
    id: str = ""
    name: str
    role: str

    # Narrative
    description: str = ""
    personality: str = ""
    backstory: str = ""
    dialogue_quirks: list[str] = []

    # Mechanical
    disposition: int = 0
    level: int = 1
    hp: int = 10
    max_hp: int = 10
    ac: int = 10
    stats: dict[str, int] = {}
    inventory: list[str] = []

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("name must not be empty")
        return stripped

    @field_validator("role")
    @classmethod
    def role_must_not_be_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("role must not be empty")
        return stripped

    def model_post_init(self, __context: object) -> None:
        if not self.id:
            self.id = str(uuid.uuid4())


class NPCRegistry(BaseModel):
    """Registry of NPCs and archetypes with CRUD operations and lookup."""

    npcs: list[NPC] = []
    archetypes: list = []  # list[NpcArchetype] — untyped to avoid circular Pydantic resolution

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
