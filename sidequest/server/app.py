"""Game server — aiohttp WebSocket server wrapping the Orchestrator."""

from __future__ import annotations

import json
import logging
import re
import shutil
import struct
import uuid
from pathlib import Path
from typing import Any

from aiohttp import web, WSMsgType

from sidequest.game.narration_segment import Audience, NarrationSegment
from sidequest.game.state_delta import compute_state_delta, snapshot_state
from sidequest.server.protocol import GameMessage, MessageType

log = logging.getLogger(__name__)

RENDERS_DIR = Path(".sidequest") / "renders"


class GameServer:
    """WebSocket game server that routes player actions to the Orchestrator."""

    def __init__(self, genre: str | None, save_dir: Path | None, world: str | None = None, *,
                 enable_tts: bool = True, scenario: str | None = None) -> None:
        self.genre = genre
        self.world = world
        self.enable_tts = enable_tts
        self.scenario = scenario
        self._explicit_save_dir = save_dir
        self.save_dir = save_dir or Path(".sidequest") / "saves"
        self.save_dir.mkdir(parents=True, exist_ok=True)

        self.clients: dict[str, web.WebSocketResponse] = {}
        self.player_names: dict[str, str] = {}
        self.orchestrator = None
        self._genre_pack = None
        self.audio_interpreter = None
        self._builders: dict[str, Any] = {}  # player_id → CharacterBuilder
        self._recent_render_hashes: set[str] = set()
        self._processing: set[str] = set()  # player_ids currently being processed

        from sidequest.server.tts_service import TTSService
        self.tts_service = TTSService(enable=enable_tts)

    async def _init_orchestrator(self) -> None:
        """Lazy-init Orchestrator on first connection.

        Genre and world may come from CLI flags or the client connect message.
        save_dir is resolved here so it reflects the actual genre, not a startup default.
        """
        if self.orchestrator is not None:
            return

        if not self.genre:
            log.error("Cannot init orchestrator — no genre set (client must send genre in connect message)")
            return

        from sidequest.game.state import GameState
        from sidequest.genre.loader import GenrePackLoader
        from sidequest.media.renderer_factory import create_renderer
        from sidequest.orchestrator import Orchestrator

        # Resolve save_dir from genre if not explicitly set
        if self._explicit_save_dir is None:
            self.save_dir = Path(".sidequest") / "saves" / self.genre
            self.save_dir.mkdir(parents=True, exist_ok=True)

        loader = GenrePackLoader()
        self._genre_pack = loader.load(self.genre, world=self.world)

        state_path = self.save_dir / "state.json"
        if state_path.exists():
            state = GameState.load(state_path)
            # Validate genre slug matches — prevent silent mismatch on resume
            if state.genre_slug and state.genre_slug != self.genre:
                log.warning(
                    "FALLBACK: save genre '%s' != requested '%s'; starting fresh state",
                    state.genre_slug, self.genre,
                )
                state = GameState()
        else:
            state = GameState()

        visual_style = getattr(self._genre_pack, "visual_style", None)
        renderer = await create_renderer(visual_style)

        log.info("Creating orchestrator...")
        try:
            self.orchestrator = Orchestrator(
                state=state,
                genre_pack=self._genre_pack,
                save_dir=self.save_dir,
                renderer=renderer,
                on_render_complete=self._on_render_complete,
                enable_tts=self.enable_tts,
                scenario_name=self.scenario,
            )
            log.info("Orchestrator created, starting...")
            await self.orchestrator.start()
        except Exception as exc:
            log.error("Orchestrator init FAILED: %s", exc, exc_info=True)
            raise

        # AudioInterpreter for extracting mood/SFX cues from narration
        from sidequest.audio.interpreter import AudioInterpreter
        self.audio_interpreter = AudioInterpreter()

        log.info("Orchestrator initialized for genre=%s (renderer=%s)", self.genre, type(renderer).__name__)

        # Restore any in-progress character builders
        self._load_builders()

    async def _broadcast_audio_cue(self, narration: str) -> None:
        """Extract audio cues from narration and broadcast AUDIO_CUE to all clients."""
        if self.audio_interpreter is None or self._genre_pack is None:
            log.warning("AUDIO_CUE: skipped — interpreter=%s genre_pack=%s",
                        self.audio_interpreter is not None, self._genre_pack is not None)
            return

        from sidequest.audio.library_backend import LibraryBackend
        from sidequest.server.audio_cue import build_audio_cue_payload

        audio_config = getattr(self._genre_pack, "audio", None)
        if audio_config is None:
            log.warning("AUDIO_CUE: skipped — genre_pack has no audio config")
            return

        log.info("AudioInterpreter input: %d chars, text=%s", len(narration), repr(narration[:100]) if narration else "EMPTY")
        cues = self.audio_interpreter.interpret(narration, audio_config)
        log.info("AudioInterpreter output: %d cues", len(cues))

        # Construct backend to resolve mood→track
        pack_dir = getattr(self._genre_pack, "pack_dir", None)
        backend = None
        if pack_dir is not None:
            backend = LibraryBackend(audio_config=audio_config, base_path=pack_dir)

        payload = build_audio_cue_payload(cues, audio_backend=backend)

        # Prefix relative paths with genre static URL so client can fetch directly.
        # The /genre route mounts the genre-specific dir (e.g. genre_packs/neon_dystopia/),
        # so paths are relative to that — no genre name in the URL.
        genre_prefix = "/genre"
        if payload.get("music_track") and not payload["music_track"].startswith("/"):
            payload["music_track"] = f"{genre_prefix}/{payload['music_track']}"
        if payload.get("sfx_triggers"):
            payload["sfx_triggers"] = [
                f"{genre_prefix}/{t}" if not t.startswith("/") else t
                for t in payload["sfx_triggers"]
            ]

        log.info(
            "AUDIO_CUE: mood=%s, track=%s, sfx=%d triggers",
            payload.get("mood"),
            payload.get("music_track"),
            len(payload.get("sfx_triggers", [])),
        )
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

        if image_path is None or not Path(image_path).exists() or Path(image_path).stat().st_size == 0:
            log.warning("DEGRADED: render complete but image missing or empty: %s", image_path)
            return

        # Dedup: skip if we recently broadcast an image with the same tier + description
        import hashlib
        dedup_key = hashlib.md5(f"{tier}:{description[:80]}".encode()).hexdigest()
        if dedup_key in self._recent_render_hashes:
            log.info("SKIP: duplicate render suppressed (tier=%s desc=%s)", tier, description[:40])
            return
        self._recent_render_hashes.add(dedup_key)
        # Cap the set size to prevent unbounded growth
        if len(self._recent_render_hashes) > 50:
            self._recent_render_hashes.clear()

        # Copy to serves dir with unique name
        RENDERS_DIR.mkdir(parents=True, exist_ok=True)
        ext = Path(image_path).suffix or ".png"
        serve_name = f"{uuid.uuid4().hex}{ext}"
        serve_path = RENDERS_DIR / serve_name
        shutil.copy2(image_path, serve_path)

        url = f"/renders/{serve_name}"
        log.info("IMAGE broadcast: tier=%s url=%s", tier, url)

        # Extract render_id: prefer cue metadata (set by server before submission),
        # fall back to result dict for document renders
        render_id = ""
        if cue and hasattr(cue, "metadata"):
            render_id = cue.metadata.get("render_id", "")
        if not render_id and isinstance(result, dict):
            render_id = result.get("render_id", "")
        log.info("IMAGE render_id=%s, description=%r", render_id or "NONE", description[:60])

        # Extract dimensions for client placeholder sizing
        width = 0
        height = 0
        if isinstance(result, dict):
            width = result.get("width", 0)
            height = result.get("height", 0)
        else:
            width = getattr(result, "width", 0)
            height = getattr(result, "height", 0)

        await self.broadcast(MessageType.IMAGE, {
            "url": url,
            "tier": tier,
            "description": description,
            "render_id": render_id,
            "width": width,
            "height": height,
        })

    async def broadcast_party_status(self) -> None:
        """Build and broadcast PARTY_STATUS to all clients."""
        characters = getattr(self, "_characters", None)
        if characters is None and self.orchestrator is not None:
            characters = self.orchestrator.state.characters
        if characters is None:
            characters = []

        members = []
        for char in characters:
            members.append({
                "name": char.name,
                "current_hp": char.hp,
                "max_hp": char.max_hp,
                "statuses": [
                    s.value if hasattr(s, "value") else str(s)
                    for s in getattr(char, "statuses", [])
                ],
                "portrait_url": getattr(char, "portrait_url", ""),
            })

        await self.broadcast(MessageType.PARTY_STATUS, {"members": members})

    def _save_builders(self) -> None:
        """Persist in-progress character builders to disk."""
        if not self._builders:
            builders_path = self.save_dir / "builders.json"
            if builders_path.exists():
                builders_path.unlink()
            return
        data = {}
        for pid, builder in self._builders.items():
            try:
                data[pid] = builder.to_dict()
            except Exception:
                log.warning("Failed to serialize builder for %s", pid)
        (self.save_dir / "builders.json").write_text(json.dumps(data))

    def _load_builders(self) -> None:
        """Restore in-progress character builders from disk."""
        builders_path = self.save_dir / "builders.json"
        if not builders_path.exists() or self._genre_pack is None:
            return
        try:
            from sidequest.game.character_builder import CharacterBuilder

            data = json.loads(builders_path.read_text())
            for pid, bdict in data.items():
                self._builders[pid] = CharacterBuilder.from_dict(bdict, self._genre_pack)
            if self._builders:
                log.info("Restored %d in-progress character builders", len(self._builders))
        except Exception as exc:
            log.error("Failed to restore character builders: %s", exc, exc_info=True)

    async def handle_genres(self, request: web.Request) -> web.Response:
        """Return available genres and their worlds."""
        from sidequest.genre.loader import GenrePackLoader
        loader = GenrePackLoader()
        genres = loader.list_packs()
        result = {}
        for g in genres:
            worlds = loader.list_worlds(g)
            result[g] = {"worlds": worlds}
        return web.json_response(result)

    def create_app(self) -> web.Application:
        """Create the aiohttp application with WebSocket and static routes."""
        app = web.Application()
        app.router.add_get("/ws", self.handle_ws)
        app.router.add_get("/api/genres", self.handle_genres)

        # Serve rendered images
        RENDERS_DIR.mkdir(parents=True, exist_ok=True)
        app.router.add_static("/renders", RENDERS_DIR, show_index=False)

        # Serve genre pack assets (fonts, audio, images) — available at startup if genre known
        genre_packs_dir = Path("genre_packs")
        if self.genre and genre_packs_dir.is_dir():
            genre_dir = genre_packs_dir / self.genre
            if genre_dir.is_dir():
                app.router.add_static("/genre", genre_dir, show_index=False)
                log.info("Serving genre assets from %s at /genre/", genre_dir)

        # Static asset serving: client build + genre images + SPA fallback
        from sidequest.server.static import setup_static_routes

        client_dir = Path("client/dist")
        genre_packs_dir = Path("genre_packs")
        if client_dir.is_dir():
            setup_static_routes(app, client_dir=client_dir, genre_packs_dir=genre_packs_dir)
            log.info("Static asset serving enabled (client=%s)", client_dir)

        return app

    async def handle_ws(self, request: web.Request) -> web.WebSocketResponse:
        """Handle a WebSocket connection from a game client."""
        ws = web.WebSocketResponse()
        await ws.prepare(request)

        import uuid
        player_id = str(uuid.uuid4())
        log.info("New WebSocket connection — assigned player_id=%s", player_id)

        try:
            async for raw in ws:
                if raw.type == WSMsgType.TEXT:
                    try:
                        data = json.loads(raw.data)
                        msg = GameMessage.from_dict(data)
                        # Use client-provided player_id if non-empty, else keep server-assigned
                        if msg.player_id:
                            player_id = msg.player_id

                        if player_id not in self.clients:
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
            case MessageType.VOICE_SIGNAL:
                await self._handle_voice_signal(player_id, msg, ws)
            case _:
                log.debug("Unhandled message type: %s", msg.type)

    async def _handle_voice_signal(
        self, player_id: str, msg: GameMessage, ws: web.WebSocketResponse
    ) -> None:
        """Relay WebRTC signaling to the target peer."""
        target = msg.payload.get("target")
        if not target:
            return
        target_ws = self.clients.get(target)
        if target_ws and not target_ws.closed:
            await self._send_ws(target_ws, MessageType.VOICE_SIGNAL, {
                "from": player_id,
                "signal": msg.payload.get("signal", {}),
            })

    async def _handle_action(
        self, player_id: str, msg: GameMessage, ws: web.WebSocketResponse
    ) -> None:
        """Process a player action through the Orchestrator."""
        await self._init_orchestrator()

        action = msg.payload.get("action", "")
        aside = msg.payload.get("aside", False)
        if not action:
            await self._send_ws(ws, MessageType.ERROR, {
                "message": "Empty action"
            })
            return

        # Input gating: reject if already processing for this player
        if player_id in self._processing:
            log.info("GATE: rejecting input from %s — still processing", player_id)
            await self._send_ws(ws, MessageType.ERROR, {
                "message": "Please wait for the narrator to finish."
            })
            return

        player_name = self.player_names.get(player_id, "Adventurer")
        # Prefix aside messages so narrator treats them as out-of-character
        if aside:
            action = f"[OOC] {action}"
            log.info("Aside from %s: %s", player_name, action[:80])
        else:
            log.info("Action from %s: %s", player_name, action[:80])

        # Gate: if player is in character creation, route to builder instead of narrator
        builder = self._builders.get(player_id)
        if builder is not None:
            log.info("Routing input to character builder for %s (scene %d/%d)",
                     player_name, builder.current_scene_index + 1, len(builder.scenes))
            await self._route_action_to_builder(player_id, builder, action, ws)
            return

        is_slash_command = action.strip().startswith("/")

        # Emit THINKING status and set processing gate
        self._processing.add(player_id)
        await self._send_ws(ws, MessageType.THINKING, {"thinking": True})

        # Snapshot combat state before narration for combat event detection
        combat_before = self.orchestrator.state.combat.in_combat if self.orchestrator else False

        # Snapshot state before narration for state_delta computation
        snap_before = snapshot_state(self.orchestrator.state) if self.orchestrator else {}

        # Pre-set render flag so orchestrator's _bg_render skips — server handles renders
        if self.orchestrator is not None:
            self.orchestrator._server_submitted_render = True
        try:
            # Stream narrator response chunk-by-chunk
            seq = 0
            full_parts: list[str] = []
            try:
                async for chunk in self.orchestrator.handle_player_input_streaming(
                    action, player_id=player_id
                ):
                    full_parts.append(chunk)
                    payload = {"text": chunk, "seq": seq}
                    if is_slash_command:
                        payload["format"] = "preformatted"
                    await self._send_ws(ws, MessageType.NARRATION_CHUNK, payload)
                    seq += 1
            finally:
                # NARRATION_END always fires, even on exception
                narration_end_payload: dict[str, Any] = {"player_id": player_id}
                # Attach state_delta so client mirror stays in sync
                if self.orchestrator:
                    snap_after = snapshot_state(self.orchestrator.state)
                    delta = compute_state_delta(snap_before, snap_after)
                    if delta:
                        narration_end_payload["state_delta"] = delta
                await self._send_ws(ws, MessageType.NARRATION_END, narration_end_payload)

            response = "".join(full_parts)
            log.info("Narration complete: %d chunks, %d chars, response=%s",
                     seq, len(response), repr(response[:120]) if response else "EMPTY")

            # Voice text for TTS — skip for slash commands (structured data, not narration)
            try:
                if response.strip() and not is_slash_command:
                    voice_segments = NarrationSegment.from_text_to_list(response)
                    await self.dispatch_voice_segments(voice_segments)
                else:
                    log.warning("SKIP: voice text — empty response from narrator")
            except Exception as exc:
                log.warning("DEGRADED: voice text dispatch failed: %s", exc)

            # Render pipeline: interpret cues, broadcast placeholders, and submit
            # to the render queue in one place.  This eliminates the double-interpret
            # that caused render_id mismatches (server interpreted for placeholders,
            # orchestrator interpreted again for submission — different cue objects).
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
                            cue.metadata["render_id"] = render_id
                            cue.turn_id = self.orchestrator.turn_count
                            tier_val = cue.tier.value if hasattr(cue.tier, "value") else str(cue.tier)
                            await self.broadcast(MessageType.SESSION_EVENT, {
                                "event": "render_start",
                                "render_id": render_id,
                                "tier": tier_val,
                                "description": cue.subject[:80] if cue.subject else "",
                            })
                            await self.orchestrator.render_queue.submit(cue)
                        # Tell orchestrator not to re-interpret for this response
                        self.orchestrator._server_submitted_render = True
                        self.orchestrator._previous_location = self.orchestrator.state.location
            except Exception as exc:
                log.warning("DEGRADED: render placeholder broadcast failed: %s", exc)

        except Exception as exc:
            log.error("Orchestrator error: %s", exc)
            await self._send_ws(ws, MessageType.ERROR, {
                "message": "The narrator is momentarily confused. Try again."
            })
            self._processing.discard(player_id)
            return

        # Combat event — broadcast when combat state changes or is active
        try:
            if self.orchestrator:
                combat = self.orchestrator.state.combat
                combat_after = combat.in_combat
                if combat_after or combat_after != combat_before:
                    enemies_data = []
                    for e in (combat.enemies or []):
                        enemies_data.append({
                            "name": e.name,
                            "hp": e.hp,
                            "max_hp": e.max_hp,
                            "ac": getattr(e, "ac", 10),
                        })
                    await self.broadcast(MessageType.COMBAT_EVENT, {
                        "in_combat": combat_after,
                        "enemies": enemies_data,
                        "turn_order": combat.turn_order or [],
                        "current_turn": combat.current_turn or "",
                    })
        except Exception as exc:
            log.warning("DEGRADED: combat event broadcast failed: %s", exc)

        # Chapter marker on location change
        try:
            current_location = self.orchestrator.state.location if self.orchestrator else ""
            prev_location = getattr(self, "_last_narrated_location", "")
            if current_location and current_location != prev_location:
                await self.broadcast(MessageType.CHAPTER_MARKER, {
                    "location": current_location,
                })
                log.info("CHAPTER: location changed %r → %r", prev_location, current_location)
            self._last_narrated_location = current_location
        except Exception as exc:
            log.warning("DEGRADED: chapter marker broadcast failed: %s", exc)

        # Audio cues are non-critical — failures must not affect narration delivery
        try:
            await self._broadcast_audio_cue(response)
        except Exception as exc:
            log.warning("DEGRADED: audio cue broadcast failed: %s", exc)

        # Broadcast character sheet and inventory updates after state changes
        try:
            await self._broadcast_game_views(player_id)
        except Exception as exc:
            log.warning("DEGRADED: game view broadcast failed: %s", exc)

        # Broadcast party status (HP, statuses, portraits) to all clients
        try:
            await self.broadcast_party_status()
        except Exception as exc:
            log.warning("DEGRADED: party status broadcast failed: %s", exc)

        # Clear processing gate — player can send again
        self._processing.discard(player_id)

    async def _broadcast_game_views(self, player_id: str) -> None:
        """Broadcast CHARACTER_SHEET and INVENTORY to the requesting player."""
        if self.orchestrator is None:
            log.warning("GAME_VIEWS: skipped — orchestrator not initialized")
            return
        state = self.orchestrator.state
        ws = self.clients.get(player_id)
        if ws is None:
            log.warning("GAME_VIEWS: no websocket for player %s", player_id)
            return

        # Find this player's character
        player_name = self.player_names.get(player_id)
        char = next(
            (c for c in state.characters if c.player_name == player_name),
            None,
        )
        if char is None:
            log.warning("GAME_VIEWS: character not found for player %s (name=%r, %d chars in state)",
                        player_id, player_name, len(state.characters))
            return

        # Character sheet data
        await self._send_ws(ws, MessageType.CHARACTER_SHEET, {
            "name": char.name,
            "char_class": char.char_class,
            "race": getattr(char, "race", ""),
            "hp": char.hp,
            "max_hp": char.max_hp,
            "ac": getattr(char, "ac", 10),
            "abilities": getattr(char, "known_abilities", []),
            "statuses": [s.value if hasattr(s, "value") else str(s) for s in getattr(char, "statuses", [])],
            "affinities": [
                {"name": a.name, "tier": a.tier, "progress": a.progress}
                for a in getattr(char, "affinities", [])
            ] if hasattr(char, "affinities") else [],
        })

        # Inventory data
        inv = getattr(char, "inventory", None)
        if inv is not None:
            await self._send_ws(ws, MessageType.INVENTORY, {
                "equipped": [
                    {"name": it.name, "description": getattr(it, "description", "")}
                    for it in getattr(inv, "equipped", [])
                ],
                "backpack": [
                    {"name": it.name, "description": getattr(it, "description", ""),
                     "weight": getattr(it, "weight", 0)}
                    for it in getattr(inv, "items", [])
                ],
                "gold": getattr(inv, "gold", 0),
            })

        # Map update if location is known
        if state.location:
            await self._send_ws(ws, MessageType.MAP_UPDATE, {
                "region_name": state.location,
                "discovered_regions": list(getattr(state, "discovered_regions", [])),
            })

    async def _handle_session_event(
        self, player_id: str, msg: GameMessage, ws: web.WebSocketResponse
    ) -> None:
        """Handle session lifecycle events (connect, disconnect)."""
        event = msg.payload.get("event", "")
        if event == "connect":
            name = msg.payload.get("player_name", "Adventurer")
            genre = msg.payload.get("genre", "")
            world = msg.payload.get("world", "")
            self.player_names[player_id] = name

            # Evict stale connections for the same player name (browser refresh)
            stale_ids = [
                pid for pid, pname in self.player_names.items()
                if pname == name and pid != player_id
            ]
            for pid in stale_ids:
                old_ws = self.clients.pop(pid, None)
                self.player_names.pop(pid, None)
                if old_ws and not old_ws.closed:
                    await old_ws.close()
                log.info("CLEANUP: evicted stale connection %s for player %s", pid, name)

            # Apply genre/world from connect message
            if genre:
                self.genre = genre
            if world:
                self.world = world
            log.info("Player %s connected as %s (genre=%s, world=%s)", player_id, name, self.genre, self.world)

            # Init orchestrator and bootstrap game state
            await self._init_orchestrator()

            from sidequest.game.character import Character

            state = self.orchestrator.state

            if not state.genre_slug:
                state.genre_slug = self.genre

            # World is REQUIRED — no silent fallbacks
            if not state.world_slug:
                if not self.world:
                    from sidequest.genre.loader import GenrePackLoader
                    available = GenrePackLoader().list_worlds(self.genre)
                    raise RuntimeError(
                        f"HARD ERROR: No world specified for genre '{self.genre}'. "
                        f"Available worlds: {available}. "
                        f"Pass --world <name> to select one."
                    )
                state.world_slug = self.world

            if not state.location:
                # Read starting_location from world.yaml
                import yaml
                world_yaml = Path("genre_packs") / self.genre / "worlds" / state.world_slug / "world.yaml"
                if not world_yaml.exists():
                    raise RuntimeError(
                        f"HARD ERROR: world.yaml not found at {world_yaml}"
                    )
                with open(world_yaml) as f:
                    world_data = yaml.safe_load(f)
                default_loc = world_data.get("starting_location", "")
                if not default_loc:
                    raise RuntimeError(
                        f"HARD ERROR: No starting_location in {world_yaml}. "
                        f"Every world must define starting_location."
                    )
                state.location = default_loc
                log.info("Starting location: %s (from %s)", default_loc, world_yaml)

            existing = [c for c in state.characters if c.player_name == name]

            # Send genre theme CSS so the client styles the narrative view
            await self._send_theme_css(ws)

            # Include pack_dir so client can resolve audio files locally
            _pack_dir = str(getattr(self._genre_pack, "pack_dir", "")) if self._genre_pack else ""

            if existing:
                # Returning player — skip creation, go straight to greeting
                await self._send_ws(ws, MessageType.SESSION_EVENT, {
                    "event": "connected",
                    "has_character": True,
                    "message": f"Welcome back, {name}. The story continues.",
                    "pack_dir": _pack_dir,
                })
                if state.location:
                    await self._send_ws(ws, MessageType.CHAPTER_MARKER, {
                        "location": state.location,
                    })
                greeting = await self.orchestrator.generate_scene_greeting(state)
                await self._send_ws(ws, MessageType.NARRATION, {
                    "text": greeting,
                })
                await self._send_ws(ws, MessageType.SESSION_EVENT, {
                    "event": "ready",
                    "message": greeting,
                })
                # Send full game state so reconnecting players don't see blank panels
                try:
                    await self._broadcast_game_views(player_id)
                    await self.broadcast_party_status()
                except Exception as exc:
                    log.warning("DEGRADED: reconnect game view broadcast failed: %s", exc)
            elif player_id in self._builders:
                # Resume in-progress character creation
                builder = self._builders[player_id]
                await self._send_ws(ws, MessageType.SESSION_EVENT, {
                    "event": "connected",
                    "message": f"Welcome back, {name}. Let's finish creating your character.",
                    "pack_dir": _pack_dir,
                })
                await self._send_builder_scene(player_id, builder, ws)
            else:
                # New player — start character creation
                await self._send_ws(ws, MessageType.SESSION_EVENT, {
                    "event": "connected",
                    "message": f"Welcome, {name}. Let's create your character.",
                    "pack_dir": _pack_dir,
                })
                if self._genre_pack and self._genre_pack.char_creation:
                    from sidequest.game.character_builder import CharacterBuilder

                    builder = CharacterBuilder(self._genre_pack)
                    self._builders[player_id] = builder
                    builder.start()
                    await self._send_builder_scene(player_id, builder, ws)
                else:
                    # No char creation scenes — fallback to default character
                    char = Character(
                        name=name,
                        player_name=name,
                        char_class="adventurer",
                        description=f"A brave soul known as {name}.",
                    )
                    state.characters.append(char)
                    log.info("Created default character for %s (no char_creation scenes)", name)
                    if state.location:
                        await self._send_ws(ws, MessageType.CHAPTER_MARKER, {
                            "location": state.location,
                        })
                    greeting = await self.orchestrator.generate_scene_greeting(state)
                    await self._send_ws(ws, MessageType.SESSION_EVENT, {
                        "event": "ready",
                        "message": greeting,
                    })

    async def _send_theme_css(self, ws: web.WebSocketResponse) -> None:
        """Generate genre theme CSS and send it to the client."""
        if self._genre_pack is None:
            log.warning("SKIP: _send_theme_css — no genre pack loaded")
            return
        theme = getattr(self._genre_pack, "theme", None)
        if theme is None:
            log.warning("SKIP: _send_theme_css — genre pack has no 'theme' attribute")
            return
        try:
            from sidequest.ui.theme import generate_web_theme_css

            pack_dir = getattr(self._genre_pack, "pack_dir", None)
            css = generate_web_theme_css(theme, pack_dir=pack_dir)
            log.info("THEME_CSS: sending %d chars of genre CSS to client", len(css))
            await self._send_ws(ws, MessageType.SESSION_EVENT, {
                "event": "theme_css",
                "css": css,
            })
        except Exception as exc:
            log.warning("DEGRADED: _send_theme_css failed: %s", exc)

    async def _send_builder_scene(
        self, player_id: str, builder: Any, ws: web.WebSocketResponse,
    ) -> None:
        """Send the current character creation scene to the client."""
        from sidequest.game.character_builder import BuilderState

        if builder.state == BuilderState.CONFIRMATION:
            summary = self._format_builder_summary(player_id, builder)
            await self._send_ws(ws, MessageType.CHARACTER_CREATION, {
                "phase": "confirmation",
                "summary": summary,
                "message": "Does this look right?",
            })
            return

        scene = builder.current_scene
        if scene is None:
            return

        # Determine input_type for the client
        if scene.choices:
            input_type = "choice"
        elif scene.allows_freeform:
            input_type = "freeform"
        else:
            input_type = "choice"

        payload: dict[str, Any] = {
            "phase": "scene",
            "scene_index": builder.current_scene_index,
            "total_scenes": len(builder.scenes),
            "narration": scene.narration,
            "input_type": input_type,
            # Legacy fields for backward compat
            "prompt": scene.narration,
            "allows_freeform": scene.allows_freeform,
        }
        if scene.choices:
            payload["choices"] = [
                {"label": c.label, "description": getattr(c, "description", "")}
                for c in scene.choices
            ]
            # Structured choice data for richer rendering
            payload["choice_details"] = [
                {"label": c.label, "description": getattr(c, "description", "")}
                for c in scene.choices
            ]
        await self._send_ws(ws, MessageType.CHARACTER_CREATION, payload)

    def _format_builder_summary(self, player_id: str, builder: Any) -> str:
        """Format builder state into a readable character summary string."""
        name = builder.name or self.player_names.get(player_id, "Adventurer")
        lines = [f"Name: {name}"]
        if builder.race:
            lines.append(f"Race: {builder.race}")
        if builder.char_class:
            lines.append(f"Class: {builder.char_class}")
        if builder.personality_fragments:
            lines.append(f"Personality: {', '.join(builder.personality_fragments)}")
        if builder.backstory_fragments:
            lines.append(f"Backstory: {' '.join(builder.backstory_fragments)}")
        if builder.hooks:
            # Deduplicate: multiple effect keys per choice share the same description
            seen: set[str] = set()
            hook_texts: list[str] = []
            for h in builder.hooks:
                if h.text and h.text not in seen:
                    seen.add(h.text)
                    hook_texts.append(h.text)
            if hook_texts:
                lines.append(f"Traits: {'; '.join(hook_texts)}")
        return "\n".join(lines)

    async def _route_action_to_builder(
        self, player_id: str, builder: Any, action: str, ws: web.WebSocketResponse
    ) -> None:
        """Route a raw PLAYER_ACTION to the character builder.

        Interprets the action text: numeric input becomes a choice selection
        (1-based), 'confirm'/'back' are handled directly, anything else is
        treated as freeform input.
        """
        from sidequest.game.character_builder import BuilderState

        action_lower = action.strip().lower()
        log.info("Builder routing: player=%s action=%r state=%s scene=%d/%d",
                 player_id, action_lower, builder.state.value,
                 builder.current_scene_index + 1, len(builder.scenes))

        # Build a synthetic CHARACTER_CREATION message and delegate
        if action_lower in ("confirm", "yes", "y", "ok", "sure", "looks good"):
            payload = {"action": "confirm"}
        elif action_lower == "back":
            payload = {"action": "back"}
        elif action.strip().isdigit():
            # Player typed a number — convert from 1-based display to 0-based index
            index = int(action.strip()) - 1
            payload = {"action": "choice", "index": index}
        elif builder.state == BuilderState.AWAITING_FOLLOWUP:
            payload = {"action": "followup", "text": action}
        else:
            # Freeform text input
            scene = builder.current_scene
            if scene and scene.allows_freeform:
                payload = {"action": "freeform", "text": action}
            else:
                # Not a valid number and freeform not allowed — tell the player
                scene = builder.current_scene
                num_choices = len(scene.choices) if scene and scene.choices else 0
                await self._send_ws(ws, MessageType.ERROR, {
                    "message": f"Please enter a number (1-{num_choices}) to choose."
                    if num_choices else "Please enter your response."
                })
                return

        synthetic_msg = GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload=payload,
            player_id=player_id,
        )
        await self._handle_character_event(player_id, synthetic_msg, ws)

    async def _handle_character_event(
        self, player_id: str, msg: GameMessage, ws: web.WebSocketResponse
    ) -> None:
        """Handle character creation steps from the client."""
        from sidequest.game.character_builder import BuilderState

        builder = self._builders.get(player_id)
        if builder is None:
            await self._send_ws(ws, MessageType.ERROR, {
                "message": "No character creation in progress.",
            })
            return

        action = msg.payload.get("action", "")
        try:
            if action == "choice":
                index = int(msg.payload.get("index", 0))
                builder.apply_choice(index)
            elif action == "freeform":
                text = msg.payload.get("text", "")
                builder.apply_freeform(text)
            elif action == "followup":
                text = msg.payload.get("text", "")
                builder.apply_followup(text)
            elif action == "name":
                name = msg.payload.get("name", "")
                builder.set_name(name)
            elif action == "confirm":
                # Ensure builder has a name before building
                if not builder.name:
                    player_name = self.player_names.get(player_id, "")
                    if player_name:
                        builder.set_name(player_name)
                    else:
                        await self._send_ws(ws, MessageType.ERROR, {
                            "message": "Character name is required. Please set a name first.",
                        })
                        return
                character = builder.build()
                character.player_name = self.player_names.get(player_id, "")
                self.orchestrator.state.characters.append(character)
                del self._builders[player_id]
                self._save_builders()
                # Persist state so the new character survives reconnects
                self.orchestrator._auto_save()
                log.info("Character '%s' created and saved for %s", character.name, player_id)

                await self._send_ws(ws, MessageType.CHARACTER_CREATION, {
                    "phase": "complete",
                    "message": f"{character.name} is ready. The story begins.",
                    "character_name": character.name,
                })
                if self.orchestrator.state.location:
                    await self._send_ws(ws, MessageType.CHAPTER_MARKER, {
                        "location": self.orchestrator.state.location,
                    })
                greeting = await self.orchestrator.generate_scene_greeting(
                    self.orchestrator.state
                )
                await self._send_ws(ws, MessageType.NARRATION, {
                    "text": greeting,
                })
                await self._send_ws(ws, MessageType.SESSION_EVENT, {
                    "event": "ready",
                    "message": greeting,
                })
                return
            elif action == "back":
                builder.revert_last_scene()
            else:
                await self._send_ws(ws, MessageType.ERROR, {
                    "message": f"Unknown character action: {action}",
                })
                return
        except Exception as exc:
            await self._send_ws(ws, MessageType.ERROR, {
                "message": f"Character creation error: {exc}",
            })
            return

        # Persist builder state after each step
        self._save_builders()

        # Send the next scene (or confirmation if all scenes done)
        await self._send_builder_scene(player_id, builder, ws)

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
        stale: list[str] = []
        for pid, ws in self.clients.items():
            if ws.closed:
                stale.append(pid)
                continue
            try:
                await self._send_ws(ws, msg_type, payload)
            except Exception:
                stale.append(pid)
        for pid in stale:
            del self.clients[pid]
            log.info("CLEANUP: evicted stale client %s", pid)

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

    def _pack_binary_frame(self, msg_type: MessageType, audio_data: bytes,
                           metadata: dict[str, Any]) -> bytes:
        """Pack a binary frame: header length + JSON header + audio data.

        Header is padded to a 4-byte boundary so audio data starts at an
        aligned offset for Float32Array on the client.
        """
        header = json.dumps({"type": msg_type.value, **metadata}).encode()
        # Pad header to 4-byte boundary (total = 4-byte length prefix + header)
        padding_needed = (4 - (len(header) % 4)) % 4
        header = header + b"\x00" * padding_needed
        return struct.pack(">I", len(header)) + header + audio_data

    async def send_binary(self, player_id: str, msg_type: MessageType,
                          audio_data: bytes, metadata: dict[str, Any] | None = None) -> None:
        """Send binary audio data to a specific player."""
        ws = self.clients.get(player_id)
        if ws is None or ws.closed:
            return
        frame = self._pack_binary_frame(msg_type, audio_data, metadata or {})
        await ws.send_bytes(frame)

    async def broadcast_binary(self, msg_type: MessageType, audio_data: bytes,
                               metadata: dict[str, Any] | None = None) -> None:
        """Send binary audio data to all connected clients."""
        frame = self._pack_binary_frame(msg_type, audio_data, metadata or {})
        stale: list[str] = []
        for pid, ws in self.clients.items():
            if ws.closed:
                stale.append(pid)
                continue
            try:
                await ws.send_bytes(frame)
            except Exception:
                stale.append(pid)
        for pid in stale:
            del self.clients[pid]
            log.info("CLEANUP: evicted stale client %s", pid)

    @staticmethod
    def _strip_markdown_for_tts(text: str) -> str:
        """Strip markdown syntax so TTS doesn't pronounce asterisks, hashes, etc."""
        # Bold **text** or __text__
        text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
        text = re.sub(r"__(.+?)__", r"\1", text)
        # Italic *text* or _text_
        text = re.sub(r"\*(.+?)\*", r"\1", text)
        text = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"\1", text)
        # Headers
        text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
        # Horizontal rules
        text = re.sub(r"^-{3,}$", "", text, flags=re.MULTILINE)
        # Blockquotes
        text = re.sub(r"^>\s?", "", text, flags=re.MULTILINE)
        # Inline code
        text = re.sub(r"`(.+?)`", r"\1", text)
        return text.strip()

    async def dispatch_voice_segments(self, segments: list[NarrationSegment]) -> None:
        """Synthesize TTS and stream audio to clients alongside VOICE_TEXT."""
        log.info("VOICE: dispatching %d segments to %d clients", len(segments), len(self.clients))
        for segment in segments:
            # Synthesize audio (graceful on failure)
            audio_bytes = b""
            tts_text = self._strip_markdown_for_tts(segment.text)
            try:
                audio_bytes = await self.tts_service.synthesize(
                    tts_text, voice_preset=""
                )
                log.info("VOICE: TTS synthesized %d bytes for segment '%s...'",
                         len(audio_bytes), segment.text[:40])
            except Exception as exc:
                log.warning("DEGRADED: TTS synthesis failed for segment: %s", exc)

            if segment.audience == Audience.ALL:
                if audio_bytes:
                    await self.broadcast_binary(
                        MessageType.VOICE_AUDIO, audio_bytes,
                        metadata={"segment_id": segment.text[:20]}
                    )
                await self.broadcast_voice_text(segments=[segment])
            elif segment.audience == Audience.SPECIFIC_PLAYER and segment.target_player:
                if audio_bytes:
                    await self.send_binary(
                        segment.target_player, MessageType.VOICE_AUDIO, audio_bytes,
                        metadata={"segment_id": segment.text[:20]}
                    )
                await self.send_voice_text_to_player(segment.target_player, segment)
