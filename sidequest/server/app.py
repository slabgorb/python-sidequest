"""Game server — aiohttp WebSocket server wrapping the Orchestrator."""

from __future__ import annotations

import json
import logging
import shutil
import uuid
from pathlib import Path
from typing import Any

from aiohttp import web, WSMsgType

from sidequest.game.narration_segment import Audience, NarrationSegment
from sidequest.server.protocol import GameMessage, MessageType

log = logging.getLogger(__name__)

RENDERS_DIR = Path(".sidequest") / "renders"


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
        self.audio_interpreter = None
        self._render_id_by_subject: dict[str, str] = {}

    async def _init_orchestrator(self) -> None:
        """Lazy-init Orchestrator on first connection."""
        if self.orchestrator is not None:
            return

        from sidequest.game.state import GameState
        from sidequest.genre.loader import GenrePackLoader
        from sidequest.media.renderer_factory import create_renderer
        from sidequest.orchestrator import Orchestrator

        loader = GenrePackLoader()
        self._genre_pack = loader.load(self.genre, world=self.world)

        state_path = self.save_dir / "state.json"
        if state_path.exists():
            state = GameState.load(state_path)
        else:
            state = GameState()

        visual_style = getattr(self._genre_pack, "visual_style", None)
        renderer = await create_renderer(visual_style)

        self.orchestrator = Orchestrator(
            state=state,
            genre_pack=self._genre_pack,
            save_dir=self.save_dir,
            renderer=renderer,
            on_render_complete=self._on_render_complete,
        )
        await self.orchestrator.start()

        # AudioInterpreter for extracting mood/SFX cues from narration
        from sidequest.audio.interpreter import AudioInterpreter
        self.audio_interpreter = AudioInterpreter()

        log.info("Orchestrator initialized for genre=%s (renderer=%s)", self.genre, type(renderer).__name__)

    async def _broadcast_audio_cue(self, narration: str) -> None:
        """Extract audio cues from narration and broadcast AUDIO_CUE to all clients."""
        if self.audio_interpreter is None or self._genre_pack is None:
            return

        from sidequest.server.audio_cue import build_audio_cue_payload

        audio_config = getattr(self._genre_pack, "audio", None)
        if audio_config is None:
            return

        cues = self.audio_interpreter.interpret(narration, audio_config)
        payload = build_audio_cue_payload(cues)
        await self.broadcast(MessageType.AUDIO_CUE, payload)

    async def _on_render_complete(self, result: Any) -> None:
        """Copy rendered image to serves dir and broadcast to all clients."""
        image_path = None
        tier = ""
        description = ""
        cue = None

        if isinstance(result, dict):
            image_path = Path(result.get("image_path", ""))
            tier = result.get("type", "")
            description = result.get("description", tier)
        else:
            image_path = getattr(result, "image_path", None)
            tier = getattr(getattr(result, "tier", ""), "value", str(getattr(result, "tier", "")))
            cue = getattr(result, "cue", None)
            description = getattr(cue, "subject", tier) if cue else tier

        if image_path is None or not Path(image_path).exists():
            log.warning("Render complete but image not found: %s", image_path)
            return

        # Copy to serves dir with unique name
        RENDERS_DIR.mkdir(parents=True, exist_ok=True)
        ext = Path(image_path).suffix or ".png"
        serve_name = f"{uuid.uuid4().hex}{ext}"
        serve_path = RENDERS_DIR / serve_name
        shutil.copy2(image_path, serve_path)

        url = f"/renders/{serve_name}"
        log.info("IMAGE broadcast: tier=%s url=%s", tier, url)

        # Extract render_id: try result dict, then cue metadata, then subject registry
        render_id = ""
        if isinstance(result, dict):
            render_id = result.get("render_id", "")
        if not render_id and cue and hasattr(cue, "metadata"):
            render_id = cue.metadata.get("render_id", "")
        if not render_id:
            # Match by subject prefix — links placeholder to render result
            subject_key = (description or "")[:40]
            render_id = self._render_id_by_subject.pop(subject_key, "")

        await self.broadcast(MessageType.IMAGE, {
            "url": url,
            "tier": tier,
            "description": description,
            "render_id": render_id,
        })

    def create_app(self) -> web.Application:
        """Create the aiohttp application with WebSocket and static routes."""
        app = web.Application()
        app.router.add_get("/ws", self.handle_ws)

        # Serve rendered images
        RENDERS_DIR.mkdir(parents=True, exist_ok=True)
        app.router.add_static("/renders", RENDERS_DIR, show_index=False)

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
            # Stream narrator response chunk-by-chunk
            seq = 0
            full_parts: list[str] = []
            try:
                async for chunk in self.orchestrator.handle_player_input_streaming(
                    action, player_id=player_id
                ):
                    full_parts.append(chunk)
                    await self._send_ws(ws, MessageType.NARRATION_CHUNK, {
                        "text": chunk,
                        "seq": seq,
                    })
                    seq += 1
            finally:
                # NARRATION_END always fires, even on exception
                await self._send_ws(ws, MessageType.NARRATION_END, {
                    "player_id": player_id,
                })

            response = "".join(full_parts)

            # Voice text for TTS — non-blocking, failure must not affect narration
            try:
                voice_segments = NarrationSegment.from_text_to_list(response)
                await self.dispatch_voice_segments(voice_segments)
            except Exception as exc:
                log.warning("Voice text dispatch failed: %s", exc)

            # Notify clients about pending renders so they can show placeholders.
            # Only send placeholders if the beat filter will actually allow the render.
            try:
                if self.orchestrator.render_queue is not None:
                    from sidequest.renderer.beat_filter import should_generate
                    if not should_generate(response, self.orchestrator.state, self.orchestrator._previous_location):
                        pass  # Beat filter will suppress — don't create orphan placeholders
                    else:
                        cues = self.orchestrator.scene_interpreter.interpret(
                            response, self.orchestrator.state
                        )
                        for cue in cues:
                            render_id = uuid.uuid4().hex[:8]
                            tier_val = cue.tier.value if hasattr(cue.tier, "value") else str(cue.tier)
                            subject_key = (cue.subject or "")[:40]
                            self._render_id_by_subject[subject_key] = render_id
                            await self.broadcast(MessageType.SESSION_EVENT, {
                                "event": "render_start",
                                "render_id": render_id,
                                "tier": tier_val,
                                "description": cue.subject[:80] if cue.subject else "",
                            })
            except Exception as exc:
                log.warning("Render placeholder broadcast failed: %s", exc)

        except Exception as exc:
            log.error("Orchestrator error: %s", exc)
            await self._send_ws(ws, MessageType.ERROR, {
                "message": "The narrator is momentarily confused. Try again."
            })
            return

        # Audio cues are non-critical — failures must not affect narration delivery
        try:
            await self._broadcast_audio_cue(response)
        except Exception as exc:
            log.warning("Audio cue broadcast failed: %s", exc)

    async def _handle_session_event(
        self, player_id: str, msg: GameMessage, ws: web.WebSocketResponse
    ) -> None:
        """Handle session lifecycle events (connect, disconnect)."""
        event = msg.payload.get("event", "")
        if event == "connect":
            name = msg.payload.get("player_name", "Adventurer")
            self.player_names[player_id] = name
            log.info("Player %s connected as %s", player_id, name)

            # Init orchestrator and bootstrap game state
            await self._init_orchestrator()

            from sidequest.game.character import Character

            state = self.orchestrator.state

            if not state.genre_slug and self._genre_pack:
                state.genre_slug = self.genre
                state.world_slug = self.world or ""

            if not state.location and self._genre_pack:
                state.location = getattr(self._genre_pack.rules, "default_location", "") or "the town square"

            existing = [c for c in state.characters if c.player_name == name]
            if not existing:
                char = Character(
                    name=name,
                    player_name=name,
                    char_class="adventurer",
                    description=f"A brave soul known as {name}.",
                )
                state.characters.append(char)
                log.info("Created default character for %s", name)

            await self._send_ws(ws, MessageType.SESSION_EVENT, {
                "event": "connected",
                "message": f"Welcome, {name}. The story awaits.",
            })

            greeting = await self.orchestrator.generate_scene_greeting(state)
            await self._send_ws(ws, MessageType.SESSION_EVENT, {
                "event": "ready",
                "message": greeting,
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

    async def broadcast_voice_text(self, segments: list[NarrationSegment]) -> None:
        """Broadcast VOICE_TEXT to all connected clients with audience='all'."""
        payload = {
            "audience": "all",
            "segments": [{"text": s.text} for s in segments],
        }
        await self.broadcast(MessageType.VOICE_TEXT, payload)

    async def send_whisper_voice_text(self, segment: NarrationSegment) -> None:
        """Send a whisper VOICE_TEXT only to the target player."""
        player_id = segment.target_player
        if not player_id:
            return
        ws = self.clients.get(player_id)
        if ws is None or ws.closed:
            return
        payload = {
            "audience": "player",
            "target_player": player_id,
            "segments": [{"text": segment.text}],
        }
        await self._send_ws(ws, MessageType.VOICE_TEXT, payload)

    async def send_voice_text_to_player(self, player_id: str, segment: NarrationSegment) -> None:
        """Send VOICE_TEXT to a specific player's WebSocket only."""
        ws = self.clients.get(player_id)
        if ws is None or ws.closed:
            return
        payload = {
            "audience": "player",
            "target_player": player_id,
            "segments": [{"text": segment.text}],
        }
        await self._send_ws(ws, MessageType.VOICE_TEXT, payload)

    async def dispatch_voice_segments(self, segments: list[NarrationSegment]) -> None:
        """Route voice segments — broadcast ALL, target SPECIFIC_PLAYER."""
        for segment in segments:
            if segment.audience == Audience.ALL:
                await self.broadcast_voice_text(segments=[segment])
            elif segment.audience == Audience.SPECIFIC_PLAYER and segment.target_player:
                await self.send_voice_text_to_player(segment.target_player, segment)
