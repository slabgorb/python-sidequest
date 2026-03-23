"""Game server protocol — message types and wire format."""

import enum
import json
from dataclasses import dataclass, field
from typing import Any


class MessageType(str, enum.Enum):
    """Recognized message types for client-server communication."""

    # Client → Server
    PLAYER_ACTION = "player_action"
    SESSION_CONTROL = "session_control"
    VOICE_SIGNAL = "voice_signal"

    # Server → Client
    NARRATION = "narration"
    NARRATION_CHUNK = "NARRATION_CHUNK"
    NARRATION_END = "NARRATION_END"
    COMBAT_EVENT = "combat_event"
    MAP_UPDATE = "map_update"
    AUDIO_CUE = "audio_cue"
    IMAGE = "image"
    VOICE_TEXT = "voice_text"
    TURN_STATUS = "turn_status"
    PARTY_STATUS = "party_status"
    SESSION_EVENT = "session_event"
    CHARACTER_CREATION = "character_creation"
    SESSION_RESULT = "session_result"
    ERROR = "ERROR"


@dataclass
class GameMessage:
    """A typed message with arbitrary payload."""

    type: MessageType
    payload: dict[str, Any] = field(default_factory=dict)
    player_id: str | None = None
    timestamp: float = field(default_factory=lambda: __import__("time").time())

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a plain dict for JSON transport."""
        return {
            "type": self.type.value,
            "payload": self.payload,
            "player_id": self.player_id,
            "timestamp": self.timestamp,
        }

    def to_json(self) -> str:
        """Serialize to JSON string."""
        return json.dumps(self.to_dict())

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GameMessage":
        """Deserialize from a plain dict."""
        return cls(
            type=MessageType(data["type"]),
            payload=data.get("payload", {}),
            player_id=data.get("player_id"),
            timestamp=data.get("timestamp", __import__("time").time()),
        )

    @classmethod
    def from_json(cls, data: dict[str, Any] | str) -> "GameMessage":
        """Deserialize from JSON string or dict.
        
        Args:
            data: Either a JSON string or a dict (for flexibility in callers).
        """
        if isinstance(data, str):
            data = json.loads(data)
        return cls.from_dict(data)
