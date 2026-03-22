"""Game server application."""

from sidequest.server.protocol import GameMessage, MessageType


class GameServer:
    """Core game server that manages sessions and broadcasts state."""

    def __init__(self):
        self._characters: list = []
        self._broadcast = lambda msg: None

    def broadcast_party_status(self) -> None:
        """Broadcast current party status to all connected clients."""
        members = [c.to_party_status() for c in self._characters]
        msg = GameMessage(type=MessageType.PARTY_STATUS, payload={"members": members})
        self._broadcast(msg.to_dict())
