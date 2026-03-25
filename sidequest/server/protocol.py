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
    PLAYER_ACTION = "PLAYER_ACTION"
    NARRATION = "NARRATION"
    TURN_STATUS = "TURN_STATUS"
    CHARACTER_CREATION = "CHARACTER_CREATION"
    SESSION_EVENT = "SESSION_EVENT"
    ERROR = "ERROR"
    VOICE_SIGNAL = "VOICE_SIGNAL"
    IMAGE = "IMAGE"
    AUDIO_CUE = "AUDIO_CUE"
    VOICE_TEXT = "VOICE_TEXT"
    VOICE_AUDIO = "VOICE_AUDIO"
    NARRATION_CHUNK = "NARRATION_CHUNK"
    NARRATION_END = "NARRATION_END"
    ACTION_QUEUE = "ACTION_QUEUE"
    CHAPTER_MARKER = "CHAPTER_MARKER"
    THINKING = "THINKING"
    COMBAT_EVENT = "COMBAT_EVENT"


@dataclass
class GameMessage:
    """A typed message with arbitrary payload."""

    type: MessageType
    payload: dict[str, Any] = field(default_factory=dict)
    player_id: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a plain dict for JSON transport."""
        return {
            "type": self.type.value,
            "payload": self.payload,
            "player_id": self.player_id,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GameMessage":
        """Deserialize from a plain dict."""
        return cls(
            type=MessageType(data["type"]),
            payload=data.get("payload", {}),
            player_id=data.get("player_id", ""),
        )
