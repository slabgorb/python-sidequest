"""WebSocket actor — send player actions to the game server.

Connects to the game server's WebSocket endpoint, sends PLAYER_ACTION
messages, and collects NARRATION responses for automated playtesting.
"""

from __future__ import annotations

from aiohttp import ClientSession as aiohttp_ClientSession


class WSConnectionError(Exception):
    """Raised when WebSocket connection fails or is not established."""


class WSActor:
    """Sends player actions to the game server via WebSocket."""

    def __init__(
        self,
        url: str = "ws://localhost:8765/ws",
        player_id: str = "playtest-agent",
    ) -> None:
        self.url = url
        self.player_id = player_id
        self._ws = None
        self._session = None
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    async def connect(self) -> None:
        """Connect to the game server's WebSocket endpoint."""
        try:
            self._session = aiohttp_ClientSession()
            self._ws = await self._session.ws_connect(self.url)
            self._connected = True
        except Exception as e:
            if self._session:
                await self._session.close()
                self._session = None
            raise WSConnectionError(f"Failed to connect to {self.url}: {e}") from e

    async def disconnect(self) -> None:
        """Disconnect from the game server."""
        if self._ws:
            try:
                await self._ws.close()
            except Exception:
                pass
        if self._session:
            try:
                await self._session.close()
            except Exception:
                pass
        self._ws = None
        self._session = None
        self._connected = False

    async def send_action(self, action: str) -> str:
        """Send a player action and return the collected narration response."""
        if not self._connected:
            raise WSConnectionError("Not connected to game server")

        await self._ws.send_json({
            "type": "PLAYER_ACTION",
            "payload": {"action": action},
            "player_id": self.player_id,
        })

        return await self._collect_narration()

    async def _collect_narration(self) -> str:
        """Read messages until NARRATION_END, collecting narration text."""
        parts: list[str] = []

        while True:
            msg = await self._ws.receive_json()
            msg_type = msg.get("type", "")

            if msg_type == "NARRATION_END":
                break
            elif msg_type in ("NARRATION", "NARRATION_CHUNK"):
                text = msg.get("payload", {}).get("text", "")
                if text:
                    parts.append(text)
            # Skip other message types (IMAGE, AUDIO_CUE, ERROR, etc.)

        return "".join(parts)

    async def __aenter__(self) -> WSActor:
        await self.connect()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.disconnect()
