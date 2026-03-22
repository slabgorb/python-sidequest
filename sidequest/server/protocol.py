"""Game server protocol — message types and wire format."""

import enum
from dataclasses import dataclass, field
from typing import Any


class MessageType(str, enum.Enum):
    """Recognized message types for client-server communication."""

    PARTY_STATUS = "PARTY_STATUS"
    MAP_UPDATE = "MAP_UPDATE"
    CHARACTER_SHEET = "CHARACTER_SHEET"
    INVENTORY = "INVENTORY"


@dataclass
class GameMessage:
    """A typed message with arbitrary payload."""

    type: MessageType
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a plain dict for JSON transport."""
        return {"type": self.type.value, "payload": self.payload}
