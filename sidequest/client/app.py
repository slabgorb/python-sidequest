"""PySide6 client application window."""

import asyncio
import logging

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QMainWindow, QSplitter, QStackedWidget, QVBoxLayout, QWidget

from sidequest.client.audio_status import AudioStatusBar
from sidequest.client.connect_screen import ConnectScreen
from sidequest.client.connection import GameClient
from sidequest.client.input_bar import InputBar
from sidequest.client.narrative_view import NarrativeView
from sidequest.client.party_panel import PartyPanel

log = logging.getLogger(__name__)



class SidequestClientApp(QMainWindow):
    """Main application window for the SideQuest game client."""

    def __init__(self, url=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("SideQuest")
        self.setMinimumSize(QSize(900, 650))

        self._client: GameClient | None = None
        self._player_id = ""
        self._player_name = ""
        self._pending_render_positions: dict[str, str] = {}

        # UI overlay views — created lazily when data arrives
        self._map_view = None
        self._char_sheet_view = None
        self._inventory_view = None
        self._map_data: dict | None = None
        self._char_data: dict | None = None
        self._inventory_data: dict | None = None

        # Stacked widget: connect screen vs game view
        self._stack = QStackedWidget()
        self.setCentralWidget(self._stack)

        # Screen 0: Connect
        self._connect_screen = ConnectScreen(url=url)
        self._connect_screen.setObjectName("connect_screen")
        self._connect_screen.connect_requested.connect(self._on_connect_requested)
        self._stack.addWidget(self._connect_screen)

        # Screen 1: Game
        game_widget = QWidget()
        game_layout = QVBoxLayout(game_widget)
        game_layout.setContentsMargins(0, 0, 0, 0)

        self.narrative_view = NarrativeView()
        self.narrative_view.setObjectName("narrative_view")
        self.party_panel = PartyPanel()
        self.party_panel.setObjectName("party_panel")
        self.party_panel.hide()
        splitter = QSplitter()
        splitter.addWidget(self.narrative_view)
        splitter.addWidget(self.party_panel)
        splitter.setStretchFactor(0, 9)
        splitter.setStretchFactor(1, 1)
        game_layout.addWidget(splitter, stretch=1)

        self.audio_status = AudioStatusBar()
        self.audio_status.setObjectName("audio_status")
        game_layout.addWidget(self.audio_status, stretch=0)

        self.input_bar = InputBar()
        self.input_bar.setObjectName("input_bar")
        self.input_bar.action_submitted.connect(self._on_action_submitted)
        game_layout.addWidget(self.input_bar, stretch=0)

        self._stack.addWidget(game_widget)

        # Start on connect screen
        self._stack.setCurrentIndex(0)

    def _on_connect_requested(self, url: str, player_name: str) -> None:
        """Handle connect button press from ConnectScreen."""
        self._player_name = player_name
        self._player_id = self._connect_screen.player_id
        # Store base URL for resolving relative image paths
        self._server_base_url = url.replace("/ws", "").rstrip("/")

        dispatch = {
            "NARRATION": self._on_narration,
            "NARRATION_CHUNK": self._on_narration_chunk,
            "NARRATION_END": self._on_narration_end,
            "SESSION_EVENT": self._on_session_event,
            "CHARACTER_CREATION": self._on_character_creation,
            "PARTY_STATUS": self._on_party_status,
            "ERROR": self._on_error,
            "TURN_STATUS": self._on_turn_status,
            "IMAGE": self._on_image,
            "VOICE_TEXT": self._on_voice_text,
            "AUDIO_CUE": self._on_audio_cue,
            "MAP_UPDATE": self._on_map_update,
            "CHARACTER_SHEET": self._on_character_sheet,
            "INVENTORY": self._on_inventory,
            "_DISCONNECTED": self._on_disconnected,
        }

        self._client = GameClient(url, dispatch)
        asyncio.ensure_future(self._do_connect())

    async def _do_connect(self) -> None:
        """Establish connection and send session event."""
        try:
            await self._client.connect()
            # Send connect event with player name
            await self._client.send(
                "SESSION_EVENT",
                {"event": "connect", "player_name": self._player_name},
                player_id=self._player_id,
            )
            # Switch to game view
            self._stack.setCurrentIndex(1)
            self.narrative_view.append_html(
                f"<i>Connected as {self._player_name}.</i>"
            )
            # Initialize audio stack in background — failure must not block gameplay
            asyncio.ensure_future(self._init_audio())
        except Exception as exc:
            log.error("Connection failed: %s", exc)
            self._connect_screen._error_label.setText(f"Connection failed: {exc}")

    async def _init_audio(self) -> None:
        """Initialize local TTS + audio mixer stack."""
        try:
            from sidequest.audio.mixer import AudioMixer
            from sidequest.client.audio_coordinator import AudioCoordinator
            from sidequest.client.local_audio import LocalAudioClient
            from sidequest.voice.local_adapter import LocalVoiceAdapter
            from sidequest.voice.router import VoiceRouter

            # Try Kokoro first (54 voices, 24kHz), fall back to Piper
            engine = None
            try:
                from sidequest.voice.kokoro import KokoroEngine
                engine = KokoroEngine()
                await engine.warm_up()
                log.info("Client TTS: Kokoro (%d voices)", len(engine.list_voices()))
            except Exception as exc:
                log.warning("Kokoro unavailable, falling back to Piper: %s", exc)
                engine = None

            if engine is None:
                from sidequest.voice.piper import PiperEngine
                engine = PiperEngine()
                await engine.warm_up()
                log.info("Client TTS: Piper")

            adapter = LocalVoiceAdapter()
            router = VoiceRouter()
            mixer = AudioMixer()

            await adapter.warm_up()

            coordinator = AudioCoordinator(mixer=mixer, adapter=adapter)

            self._local_audio = LocalAudioClient(
                engine=engine, adapter=adapter, router=router
            )
            self._local_audio._mixer = mixer
            self._local_audio._coordinator = coordinator
            self._local_audio.set_server_url(self._server_base_url)
            self._mixer = mixer
            self._audio_coordinator = coordinator

            self.audio_status.connect_audio(mixer=mixer, audio_client=self._local_audio)

            log.info("Audio stack initialized (engine=%s)", engine.name)
        except Exception as exc:
            log.error("Audio init FAILED: %s", exc, exc_info=True)
            raise RuntimeError(f"Audio stack initialization failed: {exc}") from exc

    def _on_action_submitted(self, action: str, aside: object) -> None:
        """Send player action to server."""
        if self._client and self._client.is_connected:
            payload = {"action": action}
            if aside:
                payload["aside"] = str(aside)
            asyncio.ensure_future(
                self._client.send("PLAYER_ACTION", payload, player_id=self._player_id)
            )
            # Show what player typed
            self.narrative_view.append_html(
                f'<p style="color: #6a9fb5;"><b>{self._player_name}:</b> {action}</p>'
            )

    def _on_narration(self, payload: dict) -> None:
        """Handle narration from server."""
        text = payload.get("text", "")
        audience = payload.get("audience", "all")

        if audience in ("player", "specific_player"):
            target = payload.get("target_player", "")
            if target != self._player_id:
                return
            if text:
                self.narrative_view.append_whisper(text, target)
        else:
            if text:
                self.narrative_view.append_markdown(text)
        self.input_bar.on_narration_received()

    def _on_narration_chunk(self, payload: dict) -> None:
        """Handle streaming narration chunk from server."""
        chunk = payload.get("text", "")
        if chunk:
            if payload.get("format") == "preformatted":
                # Slash command output — render as monospace, not narrative markdown
                import html as _html
                self.narrative_view.append_html(f"<pre>{_html.escape(chunk)}</pre>")
            else:
                self.narrative_view.append_markdown_chunk(chunk)

    def _on_narration_end(self, payload: dict) -> None:
        """Handle end of streaming narration — finalize the block."""
        self.narrative_view.finalize_narration_block()
        self.input_bar.on_narration_received()

    def _on_disconnected(self, payload: dict) -> None:
        """Handle WebSocket disconnect — finalize any in-progress narration."""
        self.narrative_view.finalize_narration_block()

    def _on_session_event(self, payload: dict) -> None:
        """Handle session lifecycle events."""
        event = payload.get("event", "")

        if event == "theme_css":
            css = payload.get("css", "")
            if css:
                self.narrative_view.set_genre_theme(css)
            return

        if event == "render_start":
            render_id = payload.get("render_id", "")
            tier = payload.get("tier", "")
            desc = payload.get("description", "Illustrating...")
            if tier in ("landscape", "cartography"):
                pos = "float-center"
            elif tier == "portrait":
                pos = "float-right"
            else:
                pos = self._image_position_cycle[self._image_position_index % 3]
                # Don't increment yet — _on_image will use the same position
            # Cap dict to prevent unbounded growth from orphaned render_ids
            if len(self._pending_render_positions) > 20:
                oldest = next(iter(self._pending_render_positions))
                self._pending_render_positions.pop(oldest)
            self._pending_render_positions[render_id] = pos
            self.narrative_view.insert_placeholder(render_id, pos, desc[:40] + "...")
            return

        message = payload.get("message", "")
        if message:
            self.narrative_view.append_html(f"<p><i>{message}</i></p>")

        # Wire audio_dir from server's pack_dir so client resolves tracks locally
        if event == "connected":
            pack_dir = payload.get("pack_dir", "")
            if pack_dir:
                from pathlib import Path
                local_audio = getattr(self, "_local_audio", None)
                if local_audio is not None:
                    local_audio._audio_dir = Path(pack_dir)
                    log.info("Audio dir set from server: %s", pack_dir)

        # Unlock input after session events that signal "you can act now"
        if event in ("ready", "connected"):
            self.input_bar.on_narration_received()

    def _on_character_creation(self, payload: dict) -> None:
        """Handle character creation prompts — display scenes and accept input."""
        phase = payload.get("phase", "")

        if phase == "scene":
            prompt = payload.get("prompt", "")
            choices = payload.get("choices", [])
            allows_freeform = payload.get("allows_freeform", False)
            scene_idx = payload.get("scene_index", 0)
            total = payload.get("total_scenes", 0)

            html = f'<p style="color: #d4c5a9;"><b>Character Creation ({scene_idx + 1}/{total})</b></p>'
            html += f"<p>{prompt}</p>"
            if choices:
                html += "<ol>"
                for i, c in enumerate(choices):
                    label = c.get("label", f"Option {i + 1}")
                    desc = c.get("description", "")
                    html += f"<li><b>{label}</b>{(' — ' + desc) if desc else ''}</li>"
                html += "</ol>"
                html += '<p style="color: #6a9fb5;"><i>Type a number to choose'
                if allows_freeform:
                    html += ", or type freely to describe your own"
                html += ".</i></p>"
            elif allows_freeform:
                html += '<p style="color: #6a9fb5;"><i>Type your answer freely.</i></p>'
            self.narrative_view.append_html(html)
            self.input_bar.on_narration_received()

        elif phase == "confirmation":
            summary = payload.get("summary", "")
            msg = payload.get("message", "")
            html = '<p style="color: #d4c5a9;"><b>Character Summary</b></p>'
            html += f"<p>{summary}</p>"
            html += f'<p style="color: #6a9fb5;"><i>{msg}</i></p>'
            self.narrative_view.append_html(html)
            self.input_bar.on_narration_received()

        elif phase == "complete":
            msg = payload.get("message", "Character ready.")
            char_name = payload.get("character_name", "")
            html = f'<p style="color: #a3be8c;"><b>{char_name}</b> — {msg}</p>'
            self.narrative_view.append_html(html)

        else:
            # Fallback for unknown phases
            message = payload.get("message", payload.get("state", ""))
            if message:
                self.narrative_view.append_html(f"<p><i>{message}</i></p>")

    def _on_party_status(self, payload: dict) -> None:
        """Handle party status updates."""
        members = payload.get("members", [])
        if members and not self.party_panel.isVisible():
            self.party_panel.show()
        log.debug("Party status: %d members", len(members))

    def _on_error(self, payload: dict) -> None:
        """Handle error messages."""
        message = payload.get("message", "Unknown error")
        self.narrative_view.append_html(
            f'<p style="color: #cc6666;"><b>Error:</b> {message}</p>'
        )
        self.input_bar.on_narration_received()

    _image_position_cycle = ["float-left", "float-right", "float-center"]
    _image_position_index = 0

    def _on_image(self, payload: dict) -> None:
        """Handle image messages — display rendered illustration inline."""
        url = payload.get("url", "")
        tier = payload.get("tier", "")
        description = payload.get("description", "")
        if not url:
            log.warning("IMAGE received but url is empty: render_id=%s tier=%s",
                        payload.get("render_id"), payload.get("tier"))
            return
        if url.startswith("/"):
            base = getattr(self, "_server_base_url", "")
            if base:
                http_base = base.replace("ws://", "http://").replace("wss://", "https://")
                url = f"{http_base}{url}"

        if tier in ("landscape", "cartography"):
            pos = "float-center"
        elif tier == "portrait":
            pos = "float-right"
        else:
            pos = self._image_position_cycle[self._image_position_index % 3]
            self._image_position_index += 1

        render_id = payload.get("render_id", "")
        if render_id and render_id in self._pending_render_positions:
            pos = self._pending_render_positions.pop(render_id)
            log.info("IMAGE swap placeholder: %s (%s)", url, pos)
            self.narrative_view.swap_placeholder(render_id, url, pos)
        else:
            log.info("IMAGE received: %s (%s)", url, pos)
            self.narrative_view.append_image(url, description, css_class=pos)

    def _on_voice_text(self, payload: dict) -> None:
        """Handle VOICE_TEXT messages — synthesize and play TTS audio.

        Filters by audience: whisper payloads (audience=player/specific_player)
        are only played if target_player matches this client's player ID.
        """
        audience = payload.get("audience")
        if audience in ("player", "specific_player"):
            target = payload.get("target_player", "")
            if target != self._player_id:
                return

        local_audio = getattr(self, "_local_audio", None)
        if local_audio is not None:
            asyncio.ensure_future(local_audio.handle_voice_text(payload))
        else:
            log.warning("VOICE_TEXT dropped — local_audio client not initialized")

    def _on_audio_cue(self, payload: dict) -> None:
        """Handle AUDIO_CUE messages — route mood/SFX to AudioMixer."""
        local_audio = getattr(self, "_local_audio", None)
        if local_audio is not None:
            local_audio.handle_audio_cue(payload)
        else:
            log.warning("AUDIO_CUE dropped — local_audio client not initialized (mood=%s)",
                        payload.get("mood"))

    def _on_turn_status(self, payload: dict) -> None:
        """Handle turn status updates."""
        log.debug("Turn status: %s", payload)

    def _on_map_update(self, payload: dict) -> None:
        """Handle MAP_UPDATE — store data for overlay."""
        self._map_data = payload
        if self._map_view is not None and self._map_view.isVisible():
            self._show_map_overlay()

    def _on_character_sheet(self, payload: dict) -> None:
        """Handle CHARACTER_SHEET — store data for overlay."""
        self._char_data = payload
        if self._char_sheet_view is not None and self._char_sheet_view.isVisible():
            self._show_char_sheet_overlay()

    def _on_inventory(self, payload: dict) -> None:
        """Handle INVENTORY — store data for overlay."""
        self._inventory_data = payload
        if self._inventory_view is not None and self._inventory_view.isVisible():
            self._show_inventory_overlay()

    def _show_map_overlay(self) -> None:
        """Create/update and show the map overlay."""
        from sidequest.client.views import MapView

        if self._map_data is None:
            self.narrative_view.append_html(
                '<p style="color: #6a9fb5;"><i>No map data available yet.</i></p>'
            )
            return
        # Recreate view with fresh data each time
        if self._map_view is not None:
            self._map_view.close()
        self._map_view = MapView(self._map_data, parent=self)
        self._map_view.show()

    def _show_char_sheet_overlay(self) -> None:
        """Create/update and show the character sheet overlay."""
        from sidequest.client.views import CharacterSheetView

        if self._char_data is None:
            self.narrative_view.append_html(
                '<p style="color: #6a9fb5;"><i>No character data available yet.</i></p>'
            )
            return
        if self._char_sheet_view is not None:
            self._char_sheet_view.close()
        self._char_sheet_view = CharacterSheetView(self._char_data, parent=self)
        self._char_sheet_view.show()

    def _show_inventory_overlay(self) -> None:
        """Create/update and show the inventory overlay."""
        from sidequest.client.views import InventoryView

        if self._inventory_data is None:
            self.narrative_view.append_html(
                '<p style="color: #6a9fb5;"><i>No inventory data available yet.</i></p>'
            )
            return
        if self._inventory_view is not None:
            self._inventory_view.close()
        self._inventory_view = InventoryView(self._inventory_data, parent=self)
        self._inventory_view.show()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Handle keyboard shortcuts for UI overlays."""
        # Only handle shortcuts when in game view (not connect screen)
        if self._stack.currentIndex() != 1:
            super().keyPressEvent(event)
            return

        # Don't intercept when input bar has focus
        if self.input_bar.hasFocus() or self.input_bar._action_input.hasFocus():
            super().keyPressEvent(event)
            return

        key = event.key()
        if key == Qt.Key.Key_M:
            if self._map_view and self._map_view.isVisible():
                self._map_view.hide()
            else:
                self._show_map_overlay()
        elif key == Qt.Key.Key_C:
            if self._char_sheet_view and self._char_sheet_view.isVisible():
                self._char_sheet_view.hide()
            else:
                self._show_char_sheet_overlay()
        elif key == Qt.Key.Key_I:
            if self._inventory_view and self._inventory_view.isVisible():
                self._inventory_view.hide()
            else:
                self._show_inventory_overlay()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        """Cancel all running asyncio tasks and release audio on window close."""
        mixer = getattr(self, "_mixer", None)
        if mixer is not None:
            mixer.shutdown()

        if self._client:
            asyncio.ensure_future(self._client.close())

        loop = None
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            pass

        if loop and not loop.is_closed():
            for task in asyncio.all_tasks(loop):
                task.cancel()

        event.accept()
