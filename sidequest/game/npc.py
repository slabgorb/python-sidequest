"""NPC model and registry — narrative identity + mechanical stats."""

from __future__ import annotations

import uuid
from typing import Iterator

from pydantic import BaseModel, field_validator


class NPC(BaseModel):
    """A non-player character combining narrative identity and mechanical stats."""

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
            self.id = f"npc-{uuid.uuid4().hex[:12]}"


class NPCRegistry(BaseModel):
    """Registry of all NPCs in the game world."""

    npcs: list[NPC] = []

    def add(self, npc: NPC) -> NPC:
        """Add an NPC to the registry. Raises ValueError if ID already exists."""
        if npc.id in self:
            raise ValueError(f"NPC with id '{npc.id}' already exists")
        self.npcs.append(npc)
        return npc

    def get(self, npc_id: str) -> NPC:
        """Get an NPC by ID. Raises KeyError if not found."""
        for npc in self.npcs:
            if npc.id == npc_id:
                return npc
        raise KeyError(npc_id)

    def update(self, npc: NPC) -> NPC:
        """Replace an NPC by ID. Raises KeyError if not found."""
        for i, existing in enumerate(self.npcs):
            if existing.id == npc.id:
                self.npcs[i] = npc
                return npc
        raise KeyError(npc.id)

    def remove(self, npc_id: str) -> NPC:
        """Remove an NPC by ID. Returns the removed NPC. Raises KeyError if not found."""
        for i, npc in enumerate(self.npcs):
            if npc.id == npc_id:
                return self.npcs.pop(i)
        raise KeyError(npc_id)

    def find_by_role(self, role: str) -> list[NPC]:
        """Find all NPCs with the given role (case-insensitive)."""
        role_lower = role.lower()
        return [npc for npc in self.npcs if npc.role.lower() == role_lower]

    def __len__(self) -> int:
        return len(self.npcs)

    def __iter__(self) -> Iterator[NPC]:
        return iter(self.npcs)

    def __contains__(self, npc_id: object) -> bool:
        if not isinstance(npc_id, str):
            return False
        return any(npc.id == npc_id for npc in self.npcs)
