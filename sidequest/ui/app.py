"""SidequestApp — main Textual application with CSS-based panel layout."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.events import Resize
from textual.geometry import Size
from textual.theme import Theme
from textual.widgets import LoadingIndicator, Static

from sidequest.game.state import GameState
from sidequest.ui.action_bar import ActionBar
from sidequest.ui.audio_status import AudioStatus
from sidequest.ui.command_input import CommandInput
from sidequest.ui.image_panel import ImageOverlayScreen, ImagePanel
from sidequest.ui.messages import RenderResultReady
from sidequest.ui.party_status import PartyStatusPanel
from sidequest.ui.quest_log import QuestLogPanel
from sidequest.ui.responsive import get_visible_panels
from sidequest.ui.combat_narrative import format_combat_event, format_healing
from sidequest.ui.narrative import CombatMessage, InlineImage, NarratorMessage, PlayerMessage, SystemMessage
from sidequest.ui.delivery import NarrativeDelivery, drama_class_for
from sidequest.ui.turn_order import TurnOrderDisplay

from dataclasses import dataclass as _dataclass

if TYPE_CHECKING:
    from sidequest.genre.models import GenrePack, GenreTheme
    from sidequest.orchestrator import Orchestrator
    from sidequest.ui.session_picker import NewSessionRequested, SessionLoaded


@_dataclass
class TTSTextSync:
    """Message for TTS-to-UI text synchronization."""

    text: str
    segment_index: int
    total_segments: int


class _GenreThemeDescriptor:
    """Descriptor that stores a GenreTheme while letting Textual's theme system work."""

    def __set_name__(self, owner: type, name: str) -> None:
        self.attr = "_genre_theme"

    def __get__(self, obj: object, objtype: type | None = None) -> object:
        if obj is None:
            return self
        genre_theme = getattr(obj, self.attr, None)
        if genre_theme is not None:
            return genre_theme
        # Fall through to Textual's default theme name for init compatibility
        return "textual-dark"

    def __set__(self, obj: object, value: object) -> None:
        from sidequest.genre.models import GenreTheme

        if isinstance(value, GenreTheme):
            object.__setattr__(obj, self.attr, value)
        else:
            # Textual setting its own theme string — store it but keep genre theme
            if getattr(obj, self.attr, None) is None:
                object.__setattr__(obj, "_textual_theme", value)


class SidequestApp(App):
    """Textual app for the SideQuest AI Narrator UI."""

    TTSTextSync = TTSTextSync

    TITLE = "SideQuest"
    CSS_PATH = Path(__file__).parent / "styles.css"
    BINDINGS = [Binding("i", "view_image", "View Image")]
    AUDIO_POLL_INTERVAL = 2.0

    # Shadow Textual's reactive 'theme' with our descriptor
    theme = _GenreThemeDescriptor()

    def __init__(
        self,
        game_state: GameState | None = None,
        orchestrator: Orchestrator | None = None,
        theme: GenreTheme | None = None,
        saves_dir: Path | None = None,
        genre_pack: GenrePack | None = None,
        genre_pack_dir: Path | None = None,
        preset_maturity: "Maturity | None" = None,
        **kwargs,
    ) -> None:
        # Pre-set _genre_theme so descriptor works during super().__init__()
        object.__setattr__(self, "_genre_theme", None)
        object.__setattr__(self, "_theme_css", "")
        super().__init__(**kwargs)
        self.game_state = game_state
        self.orchestrator = orchestrator
        self.saves_dir = saves_dir or Path.home() / ".sidequest" / "saves"
        self.genre_pack = genre_pack
        self._genre_pack_dir = genre_pack_dir
        self._preset_maturity = preset_maturity
        self._agents_ready = orchestrator is not None
        # Eagerly create voice adapter for the orchestrator to use later
        self._voice_adapter = self._create_voice_adapter()
        self._image_hint_visible = False
        if theme is not None:
            self.theme = theme
            from sidequest.ui.theme import generate_theme_css

            self._theme_css = generate_theme_css(theme)

    @property
    def current_theme(self) -> Theme:
        """Override to keep Textual internals working when genre theme is set."""
        fallback = self.get_theme("textual-dark")
        assert fallback is not None
        return fallback

    @property
    def css(self) -> str:
        """Append genre theme CSS to the base stylesheet."""
        base = super().css
        if self._theme_css:
            return base + "\n" + self._theme_css
        return base

    def compose(self) -> ComposeResult:
        yield ImagePanel(id="image-panel")
        yield PartyStatusPanel(game_state=self.game_state, id="party-status")
        yield VerticalScroll(id="narrative")
        yield CommandInput(id="input-widget")
        yield QuestLogPanel(game_state=self.game_state, id="quest-log")
        yield TurnOrderDisplay(game_state=self.game_state, id="turn-order")
        yield ActionBar(game_state=self.game_state, id="action-bar")
        yield AudioStatus(id="audio-status")

    def on_mount(self) -> None:
        """Set initial visibility based on terminal size and combat state."""
        if self.game_state is not None:
            self.game_state.on_message = self.post_message
        self._apply_responsive_layout()
        self._show_degraded_banner()
        # Build preset state BEFORE creating Orchestrator so it gets the real state
        if self.game_state is None and self.genre_pack is not None:
            if self._preset_maturity is not None:
                from sidequest.game.world_builder import WorldBuilder

                try:
                    genre = self._genre_pack_dir.name if self._genre_pack_dir else self.genre_pack.meta.name.lower().replace(" ", "_")
                    state = WorldBuilder(
                        genre=genre,
                        genre_packs_dir=self._genre_pack_dir.parent if self._genre_pack_dir else None,
                    ).at_maturity(self._preset_maturity).build()
                    self.game_state = state
                    state.on_message = self.post_message
                except Exception as exc:
                    import logging
                    logging.getLogger(__name__).error("Preset load failed: %s", exc)
                    self.game_state = None  # fall through to character creation
        # Ensure orchestrator exists with voice adapter for TUI TTS support
        if self.orchestrator is None:
            from sidequest.orchestrator import Orchestrator

            state = self.game_state or GameState()
            self.orchestrator = Orchestrator(
                state=state,
                voice_adapter=self._voice_adapter,
            )
            self.orchestrator.sync_pipeline = True
        elif self.orchestrator.voice_adapter is None:
            self.orchestrator.voice_adapter = self._voice_adapter
        # Warm up voice adapter
        if self._voice_adapter is not None:
            self.run_worker(self._warm_up_voice())
        self._audio_poll_timer = self.set_interval(
            self.AUDIO_POLL_INTERVAL, self._poll_audio_status
        )
        self._audio_poll_timer._stopped = False
        # Display world map at session start if available
        if self.genre_pack is not None and getattr(self.genre_pack, "world_map_path", None) is not None:
            from sidequest.tools.generate_maps import display_world_map_at_start

            panel = self.query_one("#image-panel", ImagePanel)
            world_name = self.genre_pack.lore.world_name if self.genre_pack.lore else "Unknown"
            display_world_map_at_start(panel, self.genre_pack.world_map_path, world_name)
        if self.game_state is None and self.genre_pack is not None:
            from sidequest.ui.character_creation import CharacterCreationScreen

            self.push_screen(
                CharacterCreationScreen(self.genre_pack),
                callback=self._on_character_created,
            )
            # Pre-warm renderer while user is in character creation
            self._prewarmed_renderer = None
            self.run_worker(self._prewarm_renderer())
        elif self._preset_maturity is not None and self.game_state is not None:
            # Wire preset state into Orchestrator and widgets (mirrors _on_character_created)
            async def _post_render_result(result: object) -> None:
                from sidequest.renderer.models import RenderResult

                if isinstance(result, RenderResult):
                    self.post_message(RenderResultReady(result))

            from sidequest.orchestrator import Orchestrator

            self.orchestrator = Orchestrator(
                state=self.game_state,
                genre_pack=self.genre_pack,
                save_dir=self.saves_dir,
                audio_base_path=self._genre_pack_dir,
                renderer=None,
                on_render_complete=_post_render_result,
                voice_adapter=self._voice_adapter,
            )
            self.orchestrator.sync_pipeline = True
            # Refresh child widgets with the preset state
            self.query_one("#party-status", PartyStatusPanel).game_state = self.game_state
            self.query_one("#quest-log", QuestLogPanel).game_state = self.game_state
            self.query_one("#turn-order", TurnOrderDisplay)._game_state = self.game_state
            self.query_one("#action-bar", ActionBar)._game_state = self.game_state
            self.query_one("#party-status", PartyStatusPanel).refresh_party()
            self.query_one("#quest-log", QuestLogPanel).refresh_quests()
            self.append_narrative(
                f"Loaded preset: {self._preset_maturity.value}", speaker="system",
            )
            self.append_narrative(
                "[bold]Summoning the Narrator council...[/bold]",
                speaker="system",
            )
            self.run_worker(self._prime_orchestrator())

    def _show_degraded_banner(self) -> None:
        """Show a degraded-mode banner in narrative and update widgets when services are unavailable."""
        if self.orchestrator is None:
            return
        if not self.orchestrator.is_degraded:
            return
        status = self.orchestrator.service_status
        parts = []
        for name, info in status.items():
            if not info["available"]:
                reason = info.get("reason", "")
                parts.append(f"{name}: {reason}" if reason else f"{name}: unavailable")
        if not parts:
            return
        msg = "Limited mode — " + "; ".join(parts)
        self.append_narrative(msg, speaker="system")

        # Wire up degraded indicators on media widgets
        if not status["image"]["available"]:
            self.query_one("#image-panel", ImagePanel).set_degraded(
                reason=status["image"].get("reason", ""),
            )
        if not status["audio"]["available"]:
            self.query_one("#audio-status", AudioStatus).set_degraded(
                reason=status["audio"].get("reason", ""),
            )

    def _poll_audio_status(self) -> None:
        """Poll orchestrator for current audio state and update the widget."""
        if self.orchestrator is None:
            return
        try:
            snapshot = self.orchestrator.audio_snapshot()
        except Exception:
            logging.getLogger(__name__).exception("Audio status poll failed")
            return
        self.query_one("#audio-status", AudioStatus).update_state(snapshot)

    async def on_unmount(self) -> None:
        """Clean up orchestrator on app exit."""
        if self.orchestrator is not None:
            await self.orchestrator.stop()
        # Persist final game state
        if self.game_state is not None:
            self.saves_dir.mkdir(parents=True, exist_ok=True)
            self.game_state.save(self.saves_dir / "state.json")

    def on_resize(self, event) -> None:
        """Re-apply responsive layout when terminal size changes."""
        self._apply_responsive_layout()

    async def resize(self, width: int, height: int) -> None:
        """Programmatically resize the app and trigger layout update."""
        new_size = Size(width, height)
        self._size = new_size
        self.post_message(Resize(new_size, new_size))
        self._apply_responsive_layout()

    def _apply_responsive_layout(self) -> None:
        """Show/hide panels based on terminal width and combat state."""
        visible = get_visible_panels(self.size.width)
        in_combat = self.game_state is not None and self.game_state.combat.in_combat

        # Responsive panels (non-combat)
        for panel_id in ("image-panel", "quest-log", "party-status"):
            self.query_one(f"#{panel_id}").display = panel_id in visible

        # Combat panels: action-bar always visible during combat,
        # turn-order visible if in combat AND responsive allows it
        self.query_one("#action-bar", ActionBar).display = in_combat
        self.query_one("#turn-order", TurnOrderDisplay).display = (
            in_combat and "turn-order" in visible
        )

        # Track image hint visibility
        panel = self.query_one("#image-panel", ImagePanel)
        self._image_hint_visible = (
            "image-panel" not in visible and panel.has_image
        )

    def action_view_image(self) -> None:
        """Open the image overlay screen."""
        from textual.widgets import Input

        from sidequest.ui.character_creation import CharacterCreationScreen

        if isinstance(self.focused, Input) and isinstance(self.screen, CharacterCreationScreen):
            return
        if isinstance(self.screen, ImageOverlayScreen):
            return
        panel = self.query_one("#image-panel", ImagePanel)
        self.push_screen(ImageOverlayScreen(panel))

    def on_render_result_ready(self, event: RenderResultReady) -> None:
        """Handle RenderResultReady — display in image panel and inline in narrative."""
        panel = self.query_one("#image-panel", ImagePanel)
        panel.display_render_result(event.result)
        # Mount inline illustration in narrative scroll (illustrated book UX)
        result = event.result
        parts = []
        if result.cue.subject:
            parts.append(result.cue.subject)
        if result.cue.mood:
            parts.append(f"Mood: {result.cue.mood}")
        description = " — ".join(parts) if parts else ""
        narrative = self.query_one("#narrative", VerticalScroll)
        narrative.mount(InlineImage(result.image_path, description=description))
        narrative.scroll_end(animate=False)

    def on_combat_state_changed(self, event: object) -> None:
        """Handle CombatStateChanged message — refresh combat UI."""
        self.update_combat_ui()

    def update_combat_ui(self) -> None:
        """Refresh combat widget visibility and content."""
        self._apply_responsive_layout()
        if self.game_state and self.game_state.combat.in_combat:
            self.query_one("#action-bar", ActionBar).refresh_actions()
            self.query_one("#turn-order", TurnOrderDisplay).refresh_turn_order()

    def is_valid_combat_action(self, action: str) -> bool:
        """Check whether an action is in the current available_actions."""
        if not self.game_state or not self.game_state.combat.in_combat:
            return False
        return action in self.game_state.combat.available_actions

    def is_combat_command(self, command: str) -> bool:
        """Check whether a command string maps to a combat action."""
        if not self.game_state or not self.game_state.combat.in_combat:
            return False
        stripped = command.strip().lstrip("/")
        if not stripped:
            return False
        cmd = stripped.split()[0].lower()
        return cmd in self.game_state.combat.available_actions

    def on_command_input_submitted(self, event: CommandInput.Submitted) -> None:
        """Handle player command submission — route through orchestrator."""
        command = event.command
        cmd_lower = command.strip().lower()

        # Handle /image overlay
        if cmd_lower == "/image":
            self.action_view_image()
            return

        # Handle /party toggle before orchestrator routing
        if cmd_lower == "/party":
            self._toggle_character_sheet()
            return

        # Handle /save and /load — push SessionPickerScreen
        if cmd_lower == "/save":
            from sidequest.ui.session_picker import SessionPickerScreen

            self.push_screen(
                SessionPickerScreen(saves_dir=self.saves_dir, game_state=self.game_state)
            )
            return

        if cmd_lower == "/load":
            from sidequest.ui.session_picker import SessionPickerScreen

            self.push_screen(
                SessionPickerScreen(saves_dir=self.saves_dir, game_state=self.game_state)
            )
            return

        if self.orchestrator is None or not self._agents_ready:
            return
        self.append_narrative(command, speaker="you")
        cmd_input = self.query_one("#input-widget", CommandInput)
        cmd_input.set_processing()
        self._show_thinking()
        self.run_worker(self._handle_command(command), exclusive=True)

    async def _handle_command(self, command: str) -> None:
        """Run orchestrator call in a worker so the TUI stays responsive.

        The orchestrator's handle_player_input internally calls subprocess.run
        which blocks. We offload it via asyncio.to_thread so the Textual event
        loop stays responsive, then perform UI updates back on the main thread.

        Scene image rendering bypasses the async render queue (which belongs to
        a different event loop) and runs directly in the TUI's own loop.
        """
        import asyncio
        import logging

        log = logging.getLogger(__name__)
        try:
            log.info("Sending command to orchestrator: %s", command)
            response = await asyncio.to_thread(
                lambda: asyncio.run(self.orchestrator.handle_player_input(command)),
            )
            log.info("Got response (%d chars): %s", len(response), response[:100])
            # Transition to listening state during narrative delivery
            self.query_one("#input-widget", CommandInput).set_listening()
            # Drama-aware delivery: progressive text reveal based on tension
            drama_weight = (
                self.orchestrator.state.combat.drama_weight
                if self.orchestrator is not None
                else None
            )
            await self._deliver_narrative(response, drama_weight=drama_weight)
            # Interpret scene cues and render images directly in TUI event loop
            await self._render_scene_images(response)
        except Exception:
            log.exception("Error handling command")
            self.append_narrative(
                "[italic]Something went wrong. Try again.[/italic]",
                speaker="system",
            )
        self._hide_thinking()
        self.query_one("#party-status", PartyStatusPanel).refresh_party()
        self.query_one("#quest-log", QuestLogPanel).refresh_quests()
        if self.orchestrator is not None:
            snapshot = self.orchestrator.audio_snapshot()
            self.query_one("#audio-status", AudioStatus).update_state(snapshot)
            # Update speculative cache metrics
            if hasattr(self.orchestrator, "playback_scheduler"):
                from sidequest.ui.audio_status import CacheSnapshot

                metrics = self.orchestrator.playback_scheduler.get_metrics()
                cache_snap = CacheSnapshot(
                    cache_hits=metrics.get("cache_hits", 0),
                    cache_misses=metrics.get("cache_misses", 0),
                    tasks_spawned=metrics.get("tasks_spawned", 0),
                    tasks_completed=metrics.get("tasks_completed", 0),
                    voice_duration_ms=metrics.get("voice_duration_ms", 0),
                    tasks_completed_before_voice_end=metrics.get(
                        "tasks_completed_before_voice_end", 0
                    ),
                )
                self.query_one("#audio-status", AudioStatus).update_cache_state(
                    cache_snap
                )
        self.query_one("#input-widget", CommandInput).set_ready()
        if self.saves_dir and self.game_state:
            import json
            from datetime import datetime

            autosave_dir = self.saves_dir / "autosave"
            autosave_dir.mkdir(parents=True, exist_ok=True)
            self.game_state.save(autosave_dir / "state.json")
            metadata = {
                "timestamp": datetime.now().isoformat(),
                "character_names": [c.name for c in self.game_state.characters],
                "location": self.game_state.location,
                "save_name": "autosave",
            }
            (autosave_dir / "metadata.json").write_text(json.dumps(metadata, indent=2))

    async def _render_scene_images(self, narrative: str) -> None:
        """Extract StageCues from narrative and render them, bypassing the queue.

        Runs in the TUI's event loop so RenderResultReady messages are posted
        directly without cross-loop issues.
        """
        import logging

        log = logging.getLogger(__name__)
        if self.orchestrator is None or self.game_state is None:
            return
        from sidequest.renderer.null import NullRenderer

        renderer = self.orchestrator.renderer
        if renderer is None or isinstance(renderer, NullRenderer):
            return
        try:
            cues = self.orchestrator.scene_interpreter.interpret(
                narrative,
                self.game_state,
            )
        except Exception as exc:
            log.warning("Scene interpretation failed: %s", exc)
            return
        panel = self.query_one("#image-panel", ImagePanel)
        narrative = self.query_one("#narrative", VerticalScroll)
        for cue in cues:
            panel.loading = True
            try:
                result = await renderer.render(cue)
                self.post_message(RenderResultReady(result))
                # Mount inline image in the narrative scroll (illustrated book style)
                description = cue.subject or ""
                if cue.mood:
                    description += f" — {cue.mood}" if description else cue.mood
                try:
                    inline = InlineImage(
                        result.image_path, description=description,
                    )
                    narrative.mount(inline)
                    narrative.scroll_end(animate=False)
                except Exception as inline_exc:
                    log.debug("Inline image mount skipped: %s", inline_exc)
            except Exception as exc:
                log.warning("Render failed for cue: %s", exc)
                panel.loading = False

    def on_session_loaded(self, event: SessionLoaded) -> None:
        """Handle SessionLoaded message from SessionPickerScreen."""
        self.game_state = event.game_state
        self.game_state.on_message = self.post_message

        # Between-session trope advancement
        if (
            event.game_state.last_saved_at is not None
            and self.genre_pack is not None
            and self.genre_pack.tropes
        ):
            from datetime import datetime, timezone

            now = datetime.now(tz=timezone.utc)
            elapsed_days = (now - event.game_state.last_saved_at).total_seconds() / 86400
            if elapsed_days > 0.01:
                fired = event.game_state.advance_between_sessions(
                    self.genre_pack.tropes, elapsed_days,
                )
                if fired:
                    self.append_narrative(
                        f"{len(fired)} trope escalation(s) occurred while you were away.",
                        speaker="system",
                    )

        # Update orchestrator state
        if self.orchestrator is not None:
            self.orchestrator.state = event.game_state

        # Update child widgets with the new game state
        self.query_one("#party-status", PartyStatusPanel).game_state = event.game_state
        self.query_one("#quest-log", QuestLogPanel).game_state = event.game_state
        self.query_one("#party-status", PartyStatusPanel).refresh_party()
        self.query_one("#quest-log", QuestLogPanel).refresh_quests()

    def on_new_session_requested(self, event: NewSessionRequested) -> None:
        """Handle NewSessionRequested message from SessionPickerScreen."""
        from sidequest.ui.character_creation import CharacterCreationScreen

        if self.genre_pack is not None:
            self.push_screen(
                CharacterCreationScreen(self.genre_pack),
                callback=self._on_character_created,
            )

    def append_combat_event(self, event: dict) -> None:
        """Format a combat event and append it as a CombatMessage to the narrative."""
        try:
            if event.get("type") == "healing":
                amount = event.get("amount", 0)
                target = event.get("target", "Unknown")
                text = f"{target} heals for {format_healing(amount)}"
            else:
                text = format_combat_event(event)
        except Exception:
            text = str(event)
        narrative = self.query_one("#narrative", VerticalScroll)
        narrative.mount(CombatMessage(text))
        narrative.scroll_end(animate=False)

    _SHELL_NOISE_RE = __import__("re").compile(
        r"^(?:direnv:|export |source |Loading \.envrc|eval |Using |WARNING:).*$",
        __import__("re").MULTILINE,
    )

    def append_narrative(self, text: str, *, speaker: str | None = None) -> None:
        """Append a typed message widget to the narrative panel."""
        # Strip shell/direnv noise that may leak from subprocess stdout
        if speaker == "dm":
            text = self._SHELL_NOISE_RE.sub("", text).strip()
            if not text:
                return
        narrative = self.query_one("#narrative", VerticalScroll)
        if speaker == "dm":
            narrative.mount(NarratorMessage(f"**Narrator:** {text}"))
        elif speaker == "you":
            narrative.mount(PlayerMessage(text))
        elif speaker:
            narrative.mount(SystemMessage(f"{speaker}: {text}"))
        else:
            narrative.mount(SystemMessage(text))
        narrative.scroll_end(animate=False)

    async def _deliver_narrative(
        self, text: str, *, drama_weight: float | None = None
    ) -> None:
        """Deliver narrator text progressively based on drama_weight.

        Instant mode appends all at once. Sentence and streaming modes
        mount the widget immediately then update it as chunks arrive.
        """
        import asyncio

        text = self._SHELL_NOISE_RE.sub("", text).strip()
        if not text:
            return

        delivery = NarrativeDelivery(drama_weight=drama_weight)
        drama_css = drama_class_for(drama_weight)
        narrative = self.query_one("#narrative", VerticalScroll)

        if delivery.mode == delivery.mode.INSTANT:
            widget = NarratorMessage(f"**Narrator:** {text}")
            widget.add_class(drama_css.value)
            narrative.mount(widget)
            narrative.scroll_end(animate=False)
            return

        # Progressive delivery: mount widget, then update as chunks arrive
        accumulated = ""
        widget = NarratorMessage("**Narrator:** ")
        widget.add_class(drama_css.value)
        narrative.mount(widget)
        narrative.scroll_end(animate=False)

        for chunk in delivery.chunks(text):
            accumulated += chunk
            await widget.update(f"**Narrator:** {accumulated}")
            narrative.scroll_end(animate=False)
            if delivery.delay > 0:
                await asyncio.sleep(delivery.delay)

    def _show_thinking(self) -> None:
        """Mount a native loading indicator while the narrator deliberates."""
        try:
            existing = self.query_one("#thinking")
            existing.remove()
            return  # already showing, removal scheduled — don't double-mount
        except Exception:
            pass  # Expected: no #thinking widget found — proceed to mount one
        narrative = self.query_one("#narrative", VerticalScroll)
        narrative.mount(LoadingIndicator(id="thinking"))
        narrative.scroll_end(animate=False)

    def _hide_thinking(self) -> None:
        """Remove the loading indicator."""
        import logging

        try:
            self.query_one("#thinking").remove()
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Failed to hide thinking indicator: %s", exc
            )

    def _toggle_character_sheet(self) -> None:
        """Toggle the character sheet overlay on/off."""
        from sidequest.ui.character_sheet import CharacterSheetScreen

        # If character sheet is already showing, dismiss it
        if isinstance(self.screen, CharacterSheetScreen):
            self.pop_screen()
            return

        # Don't open sheet for empty party
        characters = self.game_state.characters if self.game_state else []
        if not characters:
            return

        self.push_screen(CharacterSheetScreen(characters=characters, index=0))

    def _create_voice_adapter(self):
        """Create a LocalVoiceAdapter for TUI-based TTS playback."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        return LocalVoiceAdapter()

    async def _prewarm_renderer(self) -> None:
        """Pre-warm the SDXL renderer in the background during character creation."""
        import logging

        log = logging.getLogger(__name__)
        try:
            from sidequest.media.renderer_factory import create_renderer

            vs = self.genre_pack.visual_style if self.genre_pack else None
            renderer = await create_renderer(visual_style=vs)
            await renderer.warm_up()
            self._prewarmed_renderer = renderer
            log.info("Renderer pre-warmed successfully")
        except Exception as exc:
            log.warning("Renderer pre-warm failed: %s", exc)
            self._prewarmed_renderer = None

    async def _warm_up_voice(self) -> None:
        """Warm up the voice adapter in the background."""
        import logging

        log = logging.getLogger(__name__)
        try:
            if self._voice_adapter is not None:
                await self._voice_adapter.warm_up()
        except Exception as exc:
            log.warning("Voice adapter warm-up failed: %s", exc)

    def _on_character_created(self, character: object) -> None:
        """Handle completed character creation — build state and start orchestrator."""
        from sidequest.game.character import Character
        from sidequest.orchestrator import Orchestrator

        if not isinstance(character, Character):
            # User pressed Escape — re-push if they'd be stranded with no game state
            if self.game_state is None and getattr(self, "genre_pack", None) is not None:
                from sidequest.ui.character_creation import CharacterCreationScreen

                self.push_screen(
                    CharacterCreationScreen(self.genre_pack),
                    callback=self._on_character_created,
                )
            return

        self.game_state = GameState(characters=[character])
        self.game_state.seed_discovery_from_origins(self.genre_pack.cartography)
        self.game_state.on_message = self.post_message

        # Seed world with genre-appropriate NPCs (matches Discord path)
        from sidequest.agents.npc import instantiate_npcs_from_genre_pack

        npcs = instantiate_npcs_from_genre_pack(self.genre_pack)
        for npc in npcs:
            self.game_state.npc_registry.add(npc)
        self.game_state.npc_registry.load_archetypes(self.genre_pack.archetypes)

        self.saves_dir.mkdir(parents=True, exist_ok=True)
        self.game_state.save(self.saves_dir / "state.json")

        async def _post_render_result(result: object) -> None:
            from sidequest.renderer.models import RenderResult

            if isinstance(result, RenderResult):
                self.post_message(RenderResultReady(result))

        audio_base = self._genre_pack_dir
        # Renderer starts as None — _prime_orchestrator sets the real one.
        # This keeps render_queue=None so _bg_render no-ops; only
        # _render_scene_images (in Textual's event loop) does actual renders.
        voice_adapter = self._create_voice_adapter()
        self.orchestrator = Orchestrator(
            state=self.game_state,
            genre_pack=self.genre_pack,
            save_dir=self.saves_dir,
            audio_base_path=audio_base,
            renderer=None,
            on_render_complete=_post_render_result,
            voice_adapter=voice_adapter,
        )
        self.orchestrator.sync_pipeline = True
        # Update ALL child widgets with new game state
        self.query_one("#party-status", PartyStatusPanel).game_state = self.game_state
        self.query_one("#quest-log", QuestLogPanel).game_state = self.game_state
        self.query_one("#turn-order", TurnOrderDisplay)._game_state = self.game_state
        self.query_one("#action-bar", ActionBar)._game_state = self.game_state
        self.query_one("#party-status", PartyStatusPanel).refresh_party()
        self.query_one("#quest-log", QuestLogPanel).refresh_quests()

        self.append_narrative(
            "[bold]Summoning the Narrator council...[/bold]",
            speaker="system",
        )
        self.run_worker(self._prime_orchestrator())

    async def _prime_orchestrator(self) -> None:
        """Prime all agent sessions and generate opening narration."""
        import asyncio
        import logging

        log = logging.getLogger(__name__)
        try:
            # Use pre-warmed renderer if available, otherwise create fresh
            self.append_narrative(
                "[dim]Preparing scene renderer...[/dim]", speaker="system",
            )
            if getattr(self, "_prewarmed_renderer", None) is not None:
                renderer = self._prewarmed_renderer
                self._prewarmed_renderer = None
                log.info("Using pre-warmed renderer")
            else:
                from sidequest.media.renderer_factory import create_renderer
                vs = self.genre_pack.visual_style if self.genre_pack else None
                renderer = await create_renderer(visual_style=vs)
            self.orchestrator.renderer = renderer

            # Warm up voice adapter if present
            if self.orchestrator.voice_adapter is not None:
                self.append_narrative(
                    "[dim]Warming up voice synthesis...[/dim]", speaker="system",
                )
                try:
                    await self.orchestrator.voice_adapter.warm_up()
                except Exception as exc:
                    log.warning("Voice adapter warm-up failed: %s", exc)

            self.append_narrative(
                "[dim]Waking the Narrator agents...[/dim]", speaker="system",
            )
            log.info("Priming orchestrator agents...")
            await self.orchestrator.start()
            self._agents_ready = True
            log.info("Orchestrator agents ready")

            # Generate opening narration (mirrors main.py game loop start)
            self.append_narrative(
                "[dim]Generating opening scene...[/dim]", speaker="system",
            )
            self._show_thinking()
            prompt = (
                "The adventure begins. Narrate the opening scene — set the atmosphere, "
                "describe where the characters find themselves, and give them a reason to act."
            )
            opening = await asyncio.to_thread(
                lambda: asyncio.run(self.orchestrator.handle_player_input(prompt)),
            )
            self._hide_thinking()
            self.append_narrative(str(opening).strip(), speaker="dm")
            # Render scene images for the opening narration
            await self._render_scene_images(str(opening))
            self.append_narrative(
                "[bold green]What do you do?[/bold green]",
                speaker="system",
            )
            # Show degraded-mode banner after renderer is finalized
            self._show_degraded_banner()
        except Exception as exc:
            log.exception("Failed to prime orchestrator")
            self.append_narrative(
                f"[bold red]Failed to start agents: {exc}[/bold red]",
                speaker="system",
            )

    def clear_narrative(self) -> None:
        """Clear all content from the narrative panel."""
        narrative = self.query_one("#narrative", VerticalScroll)
        narrative.remove_children()
