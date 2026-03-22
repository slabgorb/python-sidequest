"""Game server — aiohttp WebSocket server wrapping the Orchestrator."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from aiohttp import web, WSMsgType

from sidequest.server.protocol import GameMessage, MessageType

log = logging.getLogger(__name__)


class GameServer:
    """WebSocket game server that routes player actions to the Orchestrator."""

    def __init__(self, genre: str, save_dir: Path, world: str | None = None) -> None:
        self.genre = genre
        self.world = world
        self.save_dir = save_dir
        self.save_dir.mkdir(parents=True, exist_ok=True)

        self.clients: dict[str, web.WebSocketResponse] = {}
        self.player_names: dict[str, str] = {}
        self.orchestrator = None
        self._genre_pack = None

    async def _init_orchestrator(self) -> None:
        """Lazy-init Orchestrator on first connection."""
        if self.orchestrator is not None:
            return

        from sidequest.game.state import GameState
        from sidequest.genre.loader import GenrePackLoader
        from sidequest.orchestrator import Orchestrator

        loader = GenrePackLoader()
        self._genre_pack = loader.load(self.genre, world=self.world)

        state_path = self.save_dir / "state.json"
        if state_path.exists():
            state = GameState.load(state_path)
        else:
            state = GameState()

        self.orchestrator = Orchestrator(
            state=state,
            genre_pack=self._genre_pack,
            save_dir=self.save_dir,
        )
        log.info("Orchestrator initialized for genre=%s", self.genre)

    def create_app(self) -> web.Application:
        """Create the aiohttp application with WebSocket and static routes."""
        app = web.Application()
        app.router.add_get("/ws", self.handle_ws)

        # Serve rendered images
        renders_dir = Path(".sidequest") / "renders"
        renders_dir.mkdir(parents=True, exist_ok=True)
        app.router.add_static("/renders", renders_dir, show_index=False)

        return app

    async def handle_ws(self, request: web.Request) -> web.WebSocketResponse:
        """Handle a WebSocket connection from a game client."""
        ws = web.WebSocketResponse()
        await ws.prepare(request)

        player_id = ""
        log.info("New WebSocket connection")

        try:
            async for raw in ws:
                if raw.type == WSMsgType.TEXT:
                    try:
                        data = json.loads(raw.data)
                        msg = GameMessage.from_dict(data)
                        player_id = msg.player_id or player_id

                        if player_id and player_id not in self.clients:
                            self.clients[player_id] = ws
                            log.info("Player registered: %s", player_id)

                        await self._dispatch(player_id, msg, ws)

                    except (json.JSONDecodeError, KeyError, ValueError) as exc:
                        log.warning("Bad message: %s", exc)
                        await self._send_ws(ws, MessageType.ERROR, {
                            "message": f"Invalid message: {exc}"
                        })

                elif raw.type == WSMsgType.ERROR:
                    log.warning("WebSocket error: %s", ws.exception())

        finally:
            if player_id and player_id in self.clients:
                del self.clients[player_id]
                log.info("Player disconnected: %s", player_id)

        return ws

    async def _dispatch(
        self, player_id: str, msg: GameMessage, ws: web.WebSocketResponse
    ) -> None:
        """Route incoming message to the appropriate handler."""
        match msg.type:
            case MessageType.PLAYER_ACTION:
                await self._handle_action(player_id, msg, ws)
            case MessageType.SESSION_EVENT:
                await self._handle_session_event(player_id, msg, ws)
            case MessageType.CHARACTER_CREATION:
                await self._handle_character_event(player_id, msg, ws)
            case _:
                log.debug("Unhandled message type: %s", msg.type)

    async def _handle_action(
        self, player_id: str, msg: GameMessage, ws: web.WebSocketResponse
    ) -> None:
        """Process a player action through the Orchestrator."""
        await self._init_orchestrator()

        action = msg.payload.get("action", "")
        if not action:
            await self._send_ws(ws, MessageType.ERROR, {
                "message": "Empty action"
            })
            return

        player_name = self.player_names.get(player_id, "Adventurer")
        log.info("Action from %s: %s", player_name, action[:80])

        try:
            response = await self.orchestrator.handle_player_input(action)
            await self._send_ws(ws, MessageType.NARRATION, {
                "text": response,
                "player_id": player_id,
            })
        except Exception as exc:
            log.error("Orchestrator error: %s", exc)
            await self._send_ws(ws, MessageType.ERROR, {
                "message": "The narrator is momentarily confused. Try again."
            })

    async def _handle_session_event(
        self, player_id: str, msg: GameMessage, ws: web.WebSocketResponse
    ) -> None:
        """Handle session lifecycle events (connect, disconnect)."""
        event = msg.payload.get("event", "")
        if event == "connect":
            name = msg.payload.get("player_name", "Adventurer")
            self.player_names[player_id] = name
            log.info("Player %s connected as %s", player_id, name)

            await self._send_ws(ws, MessageType.SESSION_EVENT, {
                "event": "connected",
                "message": f"Welcome, {name}. The story awaits.",
            })

            # For now, skip character creation and go straight to play
            await self._send_ws(ws, MessageType.SESSION_EVENT, {
                "event": "ready",
                "message": "You may begin your adventure. What do you do?",
            })

    async def _handle_character_event(
        self, player_id: str, msg: GameMessage, ws: web.WebSocketResponse
    ) -> None:
        """Handle character creation/selection."""
        # Stub — character creation flow will be wired in epic 43
        await self._send_ws(ws, MessageType.SESSION_EVENT, {
            "event": "ready",
            "message": "Character ready. What do you do?",
        })

    async def _send_ws(
        self, ws: web.WebSocketResponse, msg_type: MessageType, payload: dict
    ) -> None:
        """Send a typed message to a specific WebSocket."""
        msg = GameMessage(type=msg_type, payload=payload)
        await ws.send_json(msg.to_dict())

    async def send(self, player_id: str, msg_type: MessageType, payload: dict) -> None:
        """Send a message to a specific player by ID."""
        ws = self.clients.get(player_id)
        if ws is not None and not ws.closed:
            await self._send_ws(ws, msg_type, payload)

    async def broadcast(self, msg_type: MessageType, payload: dict) -> None:
        """Send a message to all connected clients."""
        for ws in self.clients.values():
            if not ws.closed:
                await self._send_ws(ws, msg_type, payload)
