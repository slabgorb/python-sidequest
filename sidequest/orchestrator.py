"""Orchestrator — spawns and coordinates Claude CLI agent sessions.

Each agent is a `claude` CLI process (Claude Max subscription) running
in one of two modes:
- **Headless**: `claude -p` subprocesses for production use
- **Tmux**: Visible tmux panes for debugging and evaluation

No API keys needed — just your Max sub doing the heavy lifting across
multiple specialist sessions.

Architecture
------------
                 ┌──────────────┐
  Player ──────▶ │ Orchestrator │
                 └──┬───┬───┬──┘
                    │   │   │
           ┌────────┘   │   └────────┐
           ▼            ▼            ▼
      ┌─────────┐ ┌──────────┐ ┌─────────┐
      │Narrator │ │ Combat   │ │  NPC    │
      │ Agent   │ │ Agent    │ │  Agent  │
      └─────────┘ └──────────┘ └─────────┘
           │            │            │
           └────────────┴────────────┘
                        │
                  ┌─────────────┐
                  │ World State │  (shared JSON on disk)
                  └─────────────┘
"""

from __future__ import annotations

import asyncio
import enum
import json
import logging
import re
import subprocess
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from collections.abc import AsyncIterator
from typing import Any, TypedDict, TYPE_CHECKING

from sidequest.renderer.null import NullRenderer

from sidequest.agents.narrator import (
    format_ability_failure_instructions,
    format_character_context,
    format_hooks_context,
    format_topology_context,
    format_trope_context,
    format_wish_context,
)
from sidequest.agents.combat import format_combat_context
from sidequest.agents.npc import format_npc_context
from sidequest.agents.world_state import (
    format_cartography_context,
    format_world_state_context,
    validate_patch,
)
from sidequest.agents.intent_router import IntentRoute, IntentRouter, _fallback_route
from sidequest.agents.music_director import MusicDirector
from sidequest.audio.interpreter import AudioInterpreter
from sidequest.audio.library_backend import LibraryBackend
from sidequest.audio.mixer import AudioMixer
from sidequest.audio.queue import AudioQueue
from sidequest.comms.channel import Channel
from sidequest.comms.sanitize import sanitize_player_text
from sidequest.voice.presets import EffectsPresetLibrary
from sidequest.voice.registry import VoicePresetRegistry
from sidequest.voice.router import VoiceRouter
from sidequest.prompt_composer import GamePromptComposer
from sidequest.scene_interpreter import SceneInterpreter
from sidequest.media.subject_extractor import SubjectExtractor
from sidequest.media.cache import SceneCache
from sidequest.renderer.queue import CachedRenderQueue, RenderQueue
from sidequest.slash_commands.router import SlashCommandRouter
from sidequest.game.achievements import Achievement, AchievementTracker
from sidequest.game.shopping import format_merchant_context
from sidequest.game.playback_scheduler import PlaybackScheduler
from sidequest.game.progression import (
    ProgressionEvent,
    check_affinity_thresholds,
    generate_journey_summary,
    update_abilities_on_tier_up,
)
from sidequest.game.session_stats import SessionStats
from sidequest.genre.axes import format_tone_context
from sidequest.renderer.beat_filter import should_generate
from sidequest.slash_commands.tone import register_tone_command
from sidequest.slash_commands.gm import register_gm_command
from sidequest.slash_commands.inventory import register_inventory_command
from sidequest.slash_commands.status import register_status_command


from collections.abc import Awaitable, Callable

if TYPE_CHECKING:
    from sidequest.game.state import GameState
    from sidequest.genre.models import GenrePack, GenreTheme, IntentRoutingConfig


@dataclass
class AbilityAnnouncement:
    """A tier-up ability announcement."""

    character_name: str
    affinity_name: str
    old_tier: int
    new_tier: int
    tier_label: str
    new_abilities: list[str] = field(default_factory=list)


log = logging.getLogger(__name__)
# How long to wait for Claude to finish a response (seconds)
RESPONSE_TIMEOUT = 120

# Section tags that must not appear unescaped in player input
_SECTION_TAGS = re.compile(r"<(/?)(?:system|context|user-input)(?:\s[^>]*)?>", re.IGNORECASE)


_SHELL_NOISE = re.compile(
    r"^(?:direnv:|export |source |Loading \.envrc|eval |Using |WARNING:).*$",
    re.MULTILINE,
)


def _strip_shell_noise(text: str) -> str:
    """Remove direnv/shell startup lines that leak into subprocess stdout."""
    cleaned = _SHELL_NOISE.sub("", text)
    # Collapse blank lines left behind
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def _sanitize_player_input(text: str) -> str:
    """Sanitize player input to prevent prompt injection."""
    return sanitize_player_text(text)


def sanitize_error_for_player(err: Exception) -> str:
    """Return a generic, human-readable error message with no internal details."""
    msg = str(err)

    # Detect patterns that indicate internal details
    _internal_patterns = [
        re.compile(r"Traceback \(most recent call last\).*", re.DOTALL),
        re.compile(r"File \".*?\".*?line \d+", re.DOTALL),
        re.compile(r"\w+Error:"),
        re.compile(r"\w+Exception:"),
        re.compile(r"sidequest\.\w+"),
        re.compile(r"/\w+/.*?\.py:?\d*"),
        re.compile(r"\w+://\w+:?\w*@"),
        re.compile(r"sk-ant-\w+"),
        re.compile(r"api\d+[-\w]*"),
        re.compile(r"\.py\b"),
        re.compile(r"localhost:\d+"),
        re.compile(r"JSONDecodeError"),
        re.compile(r"KeyError"),
        re.compile(r"ValueError"),
    ]

    for pattern in _internal_patterns:
        if pattern.search(msg):
            return "Something went wrong. Please try again."

    # If the message looks clean, return it (but cap length)
    if len(msg) > 200:
        return "Something went wrong. Please try again."

    return "Something went wrong. Please try again."


class ServiceInfo(TypedDict, total=False):
    """Status of a single media service."""

    available: bool
    reason: str
    configured: bool


class AgentError(Exception):
    """Raised when a Claude agent returns a non-zero exit code."""


class AgentTimeoutError(AgentError):
    """Raised when a Claude agent exceeds its timeout."""


class ExecutionMode(enum.Enum):
    """How agents are executed."""

    HEADLESS = "headless"
    TMUX = "tmux"


class ClaudeAgent:
    """A Claude CLI agent session with two execution modes."""

    def __init__(
        self,
        name: str,
        system_prompt: str,
        *,
        mode: ExecutionMode = ExecutionMode.HEADLESS,
        model: str | None = "sonnet",
        session_id: str | None = None,
    ) -> None:
        self.name = name
        self.system_prompt = system_prompt
        self.mode = mode
        self.model = model
        self.session_id = session_id or str(uuid.uuid4())
        self._send_count = 0 if session_id is None else 1  # already primed if restored

    # -- Headless mode --------------------------------------------------------

    async def _send_headless(self, message: str) -> str:
        cmd = [
            "claude",
            "--setting-sources", "user",
            "-p",
            message,
            "--system-prompt",
            self.system_prompt,
            "--output-format",
            "json",
            "--permission-mode",
            "bypassPermissions",
        ]
        if self.model:
            cmd.extend(["--model", self.model])

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=RESPONSE_TIMEOUT)
        except asyncio.TimeoutError as exc:
            raise AgentTimeoutError(
                f"Agent '{self.name}' timed out after {RESPONSE_TIMEOUT}s"
            ) from exc

        if proc.returncode != 0:
            err_text = stderr.decode()
            raise AgentError(
                f"Agent '{self.name}' failed (exit {proc.returncode}): {err_text}"
            )

        self._send_count += 1

        # Parse JSON output, fall back to raw text
        raw = stdout.decode()
        raw = _strip_shell_noise(raw)
        try:
            data = json.loads(raw)
            return data.get("result", raw)
        except (json.JSONDecodeError, AttributeError):
            return raw

    # -- Tmux mode ------------------------------------------------------------

    def start(self) -> None:
        """Start the agent in tmux mode — creates a named tmux session."""
        if self.mode != ExecutionMode.TMUX:
            return
        subprocess.run(
            ["tmux", "new-session", "-d", "-s", f"sidequest-{self.name}"],
            capture_output=True,
            text=True,
        )

    def stop(self) -> None:
        """Stop the agent — kills the tmux session."""
        subprocess.run(
            ["tmux", "kill-session", "-t", f"sidequest-{self.name}"],
            capture_output=True,
            text=True,
        )

    def _send_tmux(self, message: str) -> str:
        target = f"sidequest-{self.name}"

        # Send the message via tmux send-keys
        subprocess.run(
            ["tmux", "send-keys", "-t", target, message, "Enter"],
            capture_output=True,
            text=True,
        )

        # Capture pane output
        result = subprocess.run(
            ["tmux", "capture-pane", "-t", target, "-p"],
            capture_output=True,
            text=True,
        )
        self._send_count += 1
        return result.stdout.strip()

    # -- Public API -----------------------------------------------------------

    async def send(self, message: str) -> str:
        """Send a message to the agent and return its response."""
        if self.mode == ExecutionMode.HEADLESS:
            return await self._send_headless(message)
        return self._send_tmux(message)

    async def send_streaming(self, message: str) -> AsyncIterator[str]:
        """Send a message and yield response chunks as they arrive via stream-json."""
        cmd = [
            "claude",
            "--setting-sources", "user",
            "-p",
            message,
            "--system-prompt",
            self.system_prompt,
            "--output-format",
            "stream-json",
            "--verbose",
            "--permission-mode",
            "bypassPermissions",
        ]
        if self.model:
            cmd.extend(["--model", self.model])

        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )

        yielded_from_assistant = False
        try:
            async for line in proc.stdout:
                text = line.decode().strip()
                if not text:
                    continue
                try:
                    event = json.loads(text)
                except json.JSONDecodeError:
                    log.debug("Unparseable stream-json line: %s", text)
                    continue
                # CLI stream-json emits assistant events with message.content
                if event.get("type") == "assistant":
                    msg = event.get("message", {})
                    for block in msg.get("content", []):
                        chunk = block.get("text", "")
                        if chunk:
                            yielded_from_assistant = True
                            yield chunk
                # Result event as fallback — only if no assistant events yielded
                elif event.get("type") == "result":
                    if not yielded_from_assistant:
                        result_text = event.get("result", "")
                        if result_text:
                            yield result_text
        finally:
            try:
                await asyncio.wait_for(proc.wait(), timeout=RESPONSE_TIMEOUT)
            except asyncio.TimeoutError:
                proc.kill()
                log.warning("Agent '%s' streaming subprocess killed after timeout", self.name)

            stale_reset = False

            # Read stderr and log on failure (don't swallow errors)
            try:
                err_bytes = await proc.stderr.read()
            except Exception:
                err_bytes = b""
            if err_bytes:
                err_text = err_bytes.decode(errors="replace")
                if proc.returncode != 0:
                    # Stale session recovery — match _send_headless behavior
                    if "No conversation found" in err_text and self._send_count > 0:
                        log.warning(
                            "Agent '%s' streaming session %s is stale — resetting",
                            self.name,
                            self.session_id,
                        )
                        self.session_id = str(uuid.uuid4())
                        self._send_count = 0
                        stale_reset = True
                    else:
                        log.warning(
                            "Agent '%s' streaming failed (exit %d): %s",
                            self.name,
                            proc.returncode,
                            err_text,
                        )
                else:
                    log.debug("Agent '%s' streaming stderr: %s", self.name, err_text)

            if not stale_reset:
                self._send_count += 1


# Alias for backward compatibility — tests import AgentSession
AgentSession = ClaudeAgent


class Orchestrator:
    """Manages the council of Claude agents that collectively act as Narrator."""

    def __init__(
        self,
        state: GameState,
        genre_pack: GenrePack | None = None,
        renderer: Any | None = None,
        save_dir: Path | None = None,
        *,
        mode: ExecutionMode = ExecutionMode.HEADLESS,
        lore_config: dict[str, bool] | None = None,
        audio_base_path: Path | None = None,
        on_render_complete: Callable[[Any], Awaitable[None]] | None = None,
        voice_adapter: Any | None = None,
        enable_tts: bool = True,
        scene_cache_dir: Path | None = None,
        scenario_name: str | None = None,
    ) -> None:
        self.state = state
        self.genre_pack = genre_pack
        self.renderer = renderer
        self.save_dir = save_dir
        self.mode = mode
        self.lore_config = lore_config
        self.audio_base_path = audio_base_path
        self.workdir = Path(tempfile.mkdtemp(prefix="sidequest_"))
        self.channel = Channel(self.workdir / "channel")
        self.slash_command_router = self._init_slash_commands()
        self.sync_pipeline: bool = False
        self._previous_location: str | None = None

        # Write initial game state so agents can read it
        self._sync_state()

        # Pre-resolve genre config into concrete content
        from sidequest.genre.config_resolver import ConfigResolver

        self._resolved = ConfigResolver(genre_pack).resolve()

        # RAG lore retriever: will be initialized async in start()
        self._lore_retriever: Any = None
        self._lore_store: Any = None

        # Compose prompts via GamePromptComposer
        soul_path = Path(__file__).resolve().parent.parent / "SOUL.md"
        self.composer = GamePromptComposer(
            genre_pack=genre_pack,
            soul_path=soul_path if soul_path.is_file() else None,
            lore_config=lore_config,
            resolved_config=self._resolved,
        )
        agent_names = ("narrator", "combat", "npc", "world_state")
        prompts: dict[str, str] = {
            name: self.composer.compose_system_prompt(name, state)
            for name in agent_names
        }

        # Pacing tracker: count quiet turns and inject escalation hints
        self.quiet_turn_count: int = 0
        self.pacing_threshold: int = getattr(genre_pack, "pacing_threshold", 3) if genre_pack else 3

        # Pacing telemetry: track time_to_next_input
        from sidequest.game.tension import PacingTelemetry
        self.pacing_telemetry = PacingTelemetry()

        # Log encounter_base_tension from genre pack (consumed by TensionTracker
        # when it is integrated into the combat loop)
        if genre_pack is not None:
            ebt = genre_pack.rules.encounter_base_tension
            if ebt:
                log.info("Genre encounter_base_tension: %s", ebt)

        # Narrator continuity validator: detects drift (dead NPCs, wrong locations)
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        self._continuity_validator = NarratorStateValidator()
        self._continuity_corrections: str = ""

        # Genie wish consequence engine: detects power grabs, applies monkey's paw
        from sidequest.game.consequence import WishConsequenceEngine

        self._wish_engine = WishConsequenceEngine()

        # Active trope system: track turn count and pending escalation beats
        self._narrative_log_hwm: int = len(state.narrative_log)
        self.turn_count: int = 0
        self._pending_escalation_beats: list[tuple] = []

        self._theme: GenreTheme | None = genre_pack.theme if genre_pack else None

        self.intent_router = IntentRouter(llm_enabled=genre_pack is not None)
        self._routing_config: IntentRoutingConfig | None = (
            genre_pack.intent_routing if genre_pack else None
        )

        # Scenario pack state (whodunit/rat-hunt bottle episodes)
        self._scenario_name = scenario_name
        self._scenario_pack = None
        self._scenario_assignment = None
        self._placed_evidence: list = []
        self._pacing_runtime = None
        self._depth_tracker = None
        self._npc_prompt_builder = None
        self._npc_action_evaluator = None
        self._npc_beliefs: dict = {}
        self._pending_npc_actions: list = []

        # Restore session IDs from saved state, or create fresh ones
        saved = state.agent_sessions

        self.sessions: dict[str, ClaudeAgent] = {
            name: ClaudeAgent(
                name,
                prompt,
                mode=mode,
                session_id=saved.get(name),
            )
            for name, prompt in prompts.items()
        }

        # Persist session IDs back to state for save/load
        state.agent_sessions = {
            name: session.session_id for name, session in self.sessions.items()
        }

        # Renderer pipeline: SceneInterpreter → RenderQueue → ImagePanel
        self.scene_interpreter = SceneInterpreter(
            genre_pack, extractor=SubjectExtractor()
        )
        self._on_render_complete = on_render_complete
        if renderer is not None:

            async def _default_render_cb(result: Any) -> None:
                if self._on_render_complete is not None:
                    await self._on_render_complete(result)

            cache_dir = (
                scene_cache_dir
                or Path("~/.sidequest/cache/scenes").expanduser()
            )
            scene_cache = SceneCache(
                cache_dir=cache_dir, max_size_bytes=100 * 1024 * 1024
            )
            self.render_queue: RenderQueue | CachedRenderQueue | None = (
                CachedRenderQueue(renderer, scene_cache, _default_render_cb)
            )
        else:
            self.render_queue = None

        # Voice adapter: use provided, or default to LocalVoiceAdapter for TUI
        if voice_adapter is None and enable_tts:
            try:
                from sidequest.voice.local_adapter import LocalVoiceAdapter

                voice_adapter = LocalVoiceAdapter()
            except Exception:
                log.exception("Failed to initialize voice adapter")
        if voice_adapter is None and enable_tts:
            log.warning("VOICE: adapter init failed — TTS disabled for this session")
        self._voice_adapter = voice_adapter

        # Audio pipeline: AudioInterpreter → AudioQueue → LibraryBackend → AudioMixer
        self._init_audio_pipeline(genre_pack, audio_base_path)

        # TTS pipeline: VoiceRouter + SynthesisStream (only when voice_adapter set)
        self._init_voice_pipeline(genre_pack)

        # Voice assignment: deterministic NPC → voice mapping
        if genre_pack and state.npc_registry.npcs:
            try:
                from sidequest.voice.assignment import assign_voices

                assign_voices(state.npc_registry.npcs)
            except Exception:
                log.warning("Voice assignment failed — NPCs will use default voices")

        # Achievement tracker: watches trope transitions and fires achievements
        pack_defs = genre_pack.achievements if genre_pack else []
        self.achievement_tracker = AchievementTracker(
            achievements=[Achievement(**d.model_dump()) for d in pack_defs]
        )

        # Playback scheduler: speculative pre-generation during voice windows
        self.playback_scheduler = PlaybackScheduler(
            composer=self.composer,
            state=self.state,
        )

        # Session stats: per-turn metrics for /stats command
        self.session_stats = SessionStats()

        # Session-end ceremony event buffer
        self._progression_events: list = []

        # Ability announcements buffer — drained by Discord bot after each turn
        self._ability_announcements: list = []

        # Background task retention: prevent GC of fire-and-forget tasks
        self._bg_tasks: set[asyncio.Task] = set()

    @property
    def voice_adapter(self) -> Any | None:
        """The voice adapter for Discord voice streaming."""
        return self._voice_adapter

    @voice_adapter.setter
    def voice_adapter(self, adapter: Any | None) -> None:
        """Set voice adapter; reinitialize voice pipeline on late wiring."""
        prev = getattr(self, '_voice_adapter', None)
        self._voice_adapter = adapter
        # Late wiring: adapter set after construction → activate pipeline
        if adapter is not None and prev is None:
            self._init_voice_pipeline(self.genre_pack)
        # Update audio queue's voice backend when a Discord voice adapter is wired in.
        # Only disable local pygame mixer when the adapter is actually connected
        # to a voice channel — otherwise keep local playback as fallback.
        if adapter is not None and self.audio_queue is not None:
            self.audio_queue._voice_backend = adapter
            # Keep local pygame mixer alive as fallback — voice adapter may
            # fail silently (DAVE E2EE, connection issues). Only disable
            # local mixer when voice is CONFIRMED delivering audio.
            # For now, always keep mixer alive since DAVE isn't resolved.

    def _init_audio_pipeline(
        self,
        genre_pack: GenrePack | None,
        audio_base_path: Path | None,
    ) -> None:
        """Set up audio pipeline components, or None if not configured."""
        audio_config = genre_pack.audio if genre_pack else None
        has_audio = (
            audio_config is not None
            and audio_base_path is not None
            and (audio_config.mood_tracks or audio_config.sfx_library)
        )

        self._audio_was_configured = has_audio

        if has_audio:
            assert audio_config is not None
            assert audio_base_path is not None
            mixer_settings = audio_config.mixer
            try:
                self.audio_mixer: AudioMixer | None = AudioMixer(
                    duck_level=10 ** (mixer_settings.duck_amount_db / 20),
                )
                log.warning("AUDIO: AudioMixer initialized successfully")
            except Exception as exc:
                log.warning("AUDIO: AudioMixer init FAILED: %s", exc)
                self.audio_mixer = None
            if self.audio_mixer is not None and hasattr(self.audio_mixer, "channels"):
                self.audio_mixer.set_volume("music", mixer_settings.music_volume)
                self.audio_mixer.set_volume("sfx", mixer_settings.sfx_volume)
                self.audio_mixer.crossfade_duration_ms = (
                    mixer_settings.crossfade_default_ms
                )
            self.audio_backend: LibraryBackend | None = LibraryBackend(
                audio_config, audio_base_path
            )
            self.audio_interpreter: AudioInterpreter | None = AudioInterpreter()
            self.music_director: MusicDirector | None = MusicDirector(audio_config)
            self.audio_queue: AudioQueue | None = AudioQueue(
                backend=self.audio_backend,
                mixer=self.audio_mixer,
                voice_backend=self.voice_adapter,
            )
            self.effects_library: EffectsPresetLibrary | None = EffectsPresetLibrary()
            if audio_config.creature_voice_presets:
                preset_data = {
                    name: {"effects": preset.effects}
                    for name, preset in audio_config.creature_voice_presets.items()
                }
                self.effects_library.load_from_dict(preset_data)
        else:
            self.audio_mixer = None
            self.audio_backend = None
            self.audio_interpreter = None
            self.music_director = None
            self.audio_queue = None
            self.effects_library = None

    def _init_voice_pipeline(self, genre_pack: GenrePack | None) -> None:
        """Set up TTS pipeline: VoiceRouter + registry from genre pack."""
        if self.voice_adapter is None:
            log.warning("VOICE: pipeline disabled — no voice adapter (TTS will be text-only)")
            self.voice_router: VoiceRouter | None = None
            self.voice_registry: VoicePresetRegistry | None = None
            self._synthesis_stream = None
            self.digest_processor = None
            return

        # Load voice presets from genre pack if available
        voice_config = {}
        if genre_pack is not None:
            # Prefer voice_presets loaded through the genre pack loader
            pack_presets = getattr(genre_pack, "voice_presets", None)
            if isinstance(pack_presets, dict) and pack_presets:
                voice_config = pack_presets
            elif pack_presets is not None and hasattr(pack_presets, "model_dump"):
                voice_config = pack_presets.model_dump()
            else:
                # Fallback: try loading from pack_dir (legacy path)
                _pack_dir = getattr(genre_pack, "pack_dir", None)
                if _pack_dir is not None:
                    candidate = Path(_pack_dir) / "voice_presets.yaml"
                    if candidate.exists():
                        import yaml
                        with open(candidate) as f:
                            voice_config = yaml.safe_load(f) or {}

        if voice_config:
            self.voice_registry = VoicePresetRegistry.from_genre_config(voice_config)
        else:
            self.voice_registry = VoicePresetRegistry()

        self.voice_router = VoiceRouter(registry=self.voice_registry)

        # Initialize synthesis stream with KokoroEngine as default, Piper fallback
        try:
            from sidequest.voice.kokoro import KokoroEngine
            from sidequest.voice.model_manager import KokoroModelManager
            from sidequest.voice.stream import SynthesisStream

            model_manager = KokoroModelManager()
            engine = KokoroEngine(model_manager=model_manager)
            self._synthesis_stream: Any = SynthesisStream(
                engine, effects_library=self.effects_library
            )
        except Exception as exc:
            log.warning("Kokoro TTS unavailable, falling back to Piper: %s", exc)
            try:
                from sidequest.voice.piper import PiperEngine
                from sidequest.voice.stream import SynthesisStream as _SynthStream

                engine = PiperEngine()
                self._synthesis_stream = _SynthStream(
                    engine, effects_library=self.effects_library
                )
            except Exception as piper_exc:
                log.error("VOICE: both Kokoro and Piper TTS failed — voice narration unavailable: %s", piper_exc)
                self._synthesis_stream = None

        # Validate required voice models from genre pack
        if genre_pack is not None and genre_pack.required_voice_models:
            from sidequest.voice.validation import validate_required_voice_models

            available_engines = []
            if self._synthesis_stream is not None:
                available_engines = [self._synthesis_stream._engine]
            validate_required_voice_models(genre_pack, available_engines)

        # Digest processor for long narrations
        from sidequest.voice.digest import DigestProcessor

        self.digest_processor: DigestProcessor | None = DigestProcessor()

    def _init_slash_commands(self) -> SlashCommandRouter:
        """Create and populate the slash command router with built-in commands."""
        router = SlashCommandRouter()

        def _cmd_start(state: GameState, args: str) -> str:
            return "Game started."

        def _cmd_save(state: GameState, args: str) -> str:
            if self.save_dir is not None:
                self._auto_save()
                return "Game saved."
            return "Save directory not configured."

        def _cmd_map(state: GameState, args: str) -> str:
            return f"Current location: {state.location}"

        def _cmd_help(state: GameState, args: str) -> str:
            return "Available commands: /start, /save, /map, /help, /inventory, /stats, /status, /tone, /gm"

        def _cmd_inventory(state: GameState, args: str) -> str:
            if state.characters:
                char = state.characters[0]
                items = getattr(char, "inventory", [])
                if items:
                    return "Inventory: " + ", ".join(str(i) for i in items)
                return "Inventory is empty."
            return "No active character."

        def _cmd_stats(state: GameState, args: str) -> str:
            if state.characters:
                char = state.characters[0]
                return f"{char.name} — {char.race} {char.char_class} | HP: {char.hp}/{char.max_hp}"
            return "No active character."

        router.register("start", _cmd_start)
        router.register("save", _cmd_save)
        router.register("map", _cmd_map)
        router.register("help", _cmd_help)
        router.register("inventory", _cmd_inventory)
        router.register("stats", _cmd_stats)

        # /tone command: show/set/preset genre alignment axes
        if self.genre_pack and hasattr(self.genre_pack, "axes") and self.genre_pack.axes:
            register_tone_command(router, self.genre_pack.axes)

        # /gm god-mode command for live state patching
        register_gm_command(router, self)

        # /inventory (advanced) and /status (mechanical snapshot)
        register_inventory_command(router)
        register_status_command(router)

        return router

    @property
    def theme(self) -> GenreTheme | None:
        """Return the genre theme if a genre pack is loaded."""
        return self._theme

    @property
    def service_status(self) -> dict[str, ServiceInfo]:
        """Report availability of media services for UI consumption."""
        status: dict[str, ServiceInfo] = {}

        # Image service: degraded when renderer is NullRenderer or None
        if self.renderer is None or isinstance(self.renderer, NullRenderer):
            status["image"] = ServiceInfo(
                available=False,
                reason="No GPU detected — image generation unavailable",
            )
        else:
            status["image"] = ServiceInfo(available=True, reason="")

        # Audio service: unavailable when mixer is None
        if self.audio_mixer is None:
            reason = (
                "Audio mixer initialization failed"
                if self._audio_was_configured
                else "Audio not configured"
            )
            status["audio"] = ServiceInfo(
                available=False,
                reason=reason,
                configured=self._audio_was_configured,
            )
        else:
            status["audio"] = ServiceInfo(available=True, reason="", configured=True)

        return status

    @property
    def is_degraded(self) -> bool:
        """True when any configured media service is unavailable."""
        return any(
            not svc["available"]
            for svc in self.service_status.values()
            if svc.get("configured", True)
        )

    def audio_snapshot(self):
        """Return a MixerSnapshot composing mixer state + queue mood."""
        if self.audio_mixer is None:
            return None
        mood = self.audio_queue.current_mood if self.audio_queue else None
        snap = self.audio_mixer.snapshot(mood=mood)
        # Inject TTS state from voice adapter if available
        if self.voice_adapter is not None and hasattr(self.voice_adapter, "tts_state"):
            snap.tts_state = self.voice_adapter.tts_state
        return snap

    def _sync_state(self) -> None:
        """Write current game state to disk so all agents can reference it."""
        state_file = self.workdir / "game_state.json"
        state_file.write_text(self.state.to_json())

    def consume_ability_announcements(self) -> list:
        """Drain and return buffered ability announcements (37-8)."""
        announcements = list(self._ability_announcements)
        self._ability_announcements.clear()
        return announcements

    async def start(self) -> None:
        """Boot all agent sessions and start audio queue."""
        for session in self.sessions.values():
            session.start()
        if self.render_queue is not None:
            await self.render_queue.start()
        if self.audio_queue is not None:
            await self.audio_queue.start()
        if self._synthesis_stream is not None:
            try:
                await self._synthesis_stream.warm_up()
            except Exception as exc:
                log.warning("TTS engine warm-up failed: %s", exc)
                self._synthesis_stream = None

        # Initialize RAG lore retrieval pipeline
        await self._init_lore_rag()

        # Initialize scenario pack if one was requested
        await self._init_scenario()

        self._opener_result = None

    async def stop(self) -> None:
        """Stop audio queue, shut down mixer, and release renderer resources."""
        # Session-end ceremony — generate journey summary if there are events
        if self._progression_events and self.state.characters:
            try:
                char = self.state.characters[0]
                summary = generate_journey_summary(
                    char, self._progression_events, self.genre_pack
                )
                if self.save_dir is not None:
                    self.save_dir.mkdir(parents=True, exist_ok=True)
                    (self.save_dir / "journey_summary.txt").write_text(summary, encoding="utf-8")
            except Exception as exc:
                log.warning("Session-end ceremony failed (non-fatal): %s", exc)

        # Archive scenario session if one was active
        if self._scenario_assignment is not None and self.save_dir is not None:
            try:
                from sidequest.scenario.archiver import SessionArchiver
                cumulative_dir = self.save_dir / "cumulative"
                cumulative_dir.mkdir(parents=True, exist_ok=True)
                archiver = SessionArchiver(cumulative_dir)
                archiver.archive(
                    assignment=self._scenario_assignment,
                    outcome="completed",
                    clues_found=[e for e in self._placed_evidence if not e.is_red_herring],
                    clues_missed=[],
                    npc_interrogation_counts={},
                    score=0,
                    depth_tracker=self._depth_tracker or __import__("sidequest.game.depth_tracker", fromlist=["DepthTracker"]).DepthTracker(),
                )
                log.info("SCENARIO: session archived to %s", cumulative_dir)
            except Exception as exc:
                log.warning("SCENARIO: session archiving failed (non-fatal): %s", exc)

        if self.audio_queue is not None:
            await self.audio_queue.stop()
        if self.audio_mixer is not None:
            self.audio_mixer.shutdown()
        if self.renderer is not None:
            try:
                await self.renderer.shutdown()
            except Exception as exc:
                log.warning("Renderer shutdown failed: %s", exc)

        # Shut down lore worker and close store
        if self.state.lore_worker is not None:
            await self.state.lore_worker.stop()
        if self._lore_store is not None:
            await self._lore_store.close()

    async def _init_lore_rag(self) -> None:
        """Initialize the RAG lore retrieval pipeline if dependencies are available."""
        if self.genre_pack is None or self.save_dir is None:
            log.warning("RAG_LORE: disabled — genre_pack=%s save_dir=%s",
                        self.genre_pack is not None, self.save_dir is not None)
            return

        try:
            from sentence_transformers import SentenceTransformer
        except ImportError:
            log.warning("RAG_LORE: disabled — sentence-transformers not installed (static lore only)")
            return

        pack_dir = getattr(self.genre_pack, "pack_dir", None)
        if pack_dir is None:
            log.warning("RAG_LORE: disabled — genre_pack has no pack_dir attribute")
            return

        lore_db_path = self.save_dir / "lore.db"

        try:
            from sidequest.lore.store import LoreStore
            from sidequest.lore.embedding_retriever import EmbeddingLoreRetriever
            from sidequest.lore.worker import LoreIndexWorker
            from sidequest.lore.seed import seed_lore_db

            # Seed lore.db from genre pack if it doesn't exist yet
            if not lore_db_path.exists():
                self.save_dir.mkdir(parents=True, exist_ok=True)
                count = await seed_lore_db(Path(pack_dir), lore_db_path)
                log.info("Seeded lore.db with %d fragments", count)

            # Open store and create embedding retriever
            store = LoreStore(lore_db_path)
            await store.open()
            self._lore_store = store

            retriever = EmbeddingLoreRetriever(store)
            self._lore_retriever = retriever

            # Swap the composer's retriever from static to embedding-based
            self.composer._lore_retriever = retriever

            # Wire the lore index worker to game state for runtime lore indexing
            model = retriever._model

            async def _embed(text: str) -> list[float]:
                return model.encode(text).tolist()

            worker = LoreIndexWorker(embed_fn=_embed, store=store)
            worker.start()
            self.state.lore_worker = worker

            # Seed existing NPCs into the lore index for RAG retrieval
            for npc in self.state.npc_registry.npcs:
                self.state._enqueue_npc_lore(npc)

            log.info("RAG lore pipeline activated (db=%s, npcs_indexed=%d)",
                     lore_db_path, len(self.state.npc_registry.npcs))
        except Exception as exc:
            log.error("RAG lore initialization FAILED: %s", exc, exc_info=True)
            raise RuntimeError(f"RAG lore pipeline failed to initialize: {exc}") from exc

    async def _init_scenario(self) -> None:
        """Initialize scenario pack: load YAML, assign roles, activate clues, start pacing."""
        if self._scenario_name is None or self.genre_pack is None:
            return

        pack_name = getattr(self.genre_pack, "name", None) or self.state.genre_slug
        if not pack_name:
            log.warning("SCENARIO: cannot load — no genre pack name")
            return

        try:
            from sidequest.genre.loader import GenrePackLoader
            from sidequest.scenario.engine import AssignmentEngine
            from sidequest.scenario.clue_activation import ClueGraphActivator
            from sidequest.scenario.pacing import PacingClockRuntime
            from sidequest.scenario.npc_prompts import NpcPromptBuilder
            from sidequest.game.depth_tracker import DepthTracker

            loader = GenrePackLoader()
            self._scenario_pack = loader.load_scenario(pack_name, self._scenario_name)
            log.info("SCENARIO: loaded '%s' from genre '%s'", self._scenario_name, pack_name)

            # Assign roles (killer, motive, method, atmosphere)
            engine = AssignmentEngine(
                self._scenario_pack.assignment_matrix,
                self._scenario_pack.atmosphere,
            )
            self._scenario_assignment = engine.assign()
            log.info("SCENARIO: assignment — suspect=%s motive=%s method=%s",
                     self._scenario_assignment.suspect_id,
                     self._scenario_assignment.motive,
                     self._scenario_assignment.method)

            # Store assignment on game state for save/load
            self.state.scenario_assignment = self._scenario_assignment.model_dump()

            # Activate clue graph — scatter evidence based on assignment
            activator = ClueGraphActivator(
                self._scenario_pack.clue_graph, self._scenario_assignment
            )
            self._placed_evidence = activator.activate()
            log.info("SCENARIO: %d evidence nodes placed (%d red herrings)",
                     len(self._placed_evidence),
                     sum(1 for e in self._placed_evidence if e.is_red_herring))

            # Start pacing clock
            self._pacing_runtime = PacingClockRuntime(self._scenario_pack.pacing)
            log.info("SCENARIO: pacing clock started — %d scene budget, %d acts",
                     self._scenario_pack.pacing.scene_budget,
                     len(self._scenario_pack.pacing.acts))

            # Load or create depth tracker for cumulative NPC memory
            cumulative_dir = self.save_dir / "cumulative" if self.save_dir else None
            if cumulative_dir and (cumulative_dir / "depth_unlocks.yaml").exists():
                self._depth_tracker = DepthTracker.load(cumulative_dir / "depth_unlocks.yaml")
                log.info("SCENARIO: loaded depth tracker with %d NPCs tracked",
                         len(self._depth_tracker.all_depths()))
            else:
                self._depth_tracker = DepthTracker()

            # Build NPC prompt helper
            self._npc_prompt_builder = NpcPromptBuilder(self._scenario_assignment)

            # NPC autonomous action evaluator
            from sidequest.scenario.npc_actions import NpcActionEvaluator
            self._npc_action_evaluator = NpcActionEvaluator()

            # Initialize NPC belief states from scenario
            from sidequest.scenario.belief import BeliefState, Suspicion
            for snpc in self._scenario_pack.npcs:
                if snpc.initial_beliefs:
                    suspicions = [
                        Suspicion(target_npc_id=s.target, confidence=s.confidence, basis=s.basis)
                        for s in snpc.initial_beliefs.suspicions
                    ]
                    self._npc_beliefs[snpc.id] = BeliefState(
                        facts=list(snpc.initial_beliefs.facts),
                        suspicions=suspicions,
                    )
                else:
                    self._npc_beliefs[snpc.id] = BeliefState()

            log.info("SCENARIO: ready — %s is the guilty party, %d NPCs with beliefs",
                     self._scenario_assignment.suspect_id, len(self._npc_beliefs))

        except Exception as exc:
            log.error("SCENARIO: initialization failed: %s", exc, exc_info=True)
            self._scenario_pack = None
            self._scenario_assignment = None

    def _route(self, player_input: str) -> IntentRoute:
        """Classify player input via IntentRouter and apply genre config."""
        try:
            route = self.intent_router.classify(player_input, self.state)
        except Exception as exc:
            log.warning(
                "Intent classification failed, falling back to narrator: %s", exc
            )
            return _fallback_route()

        # Determine confidence threshold
        threshold = 0.4
        if self._routing_config:
            threshold = self._routing_config.confidence_threshold

        # Low confidence → narrator fallback
        if route.confidence < threshold:
            return _fallback_route()

        # Genre pack: disabled intents → narrator fallback
        if (
            self._routing_config
            and route.intent.value in self._routing_config.disabled_intents
        ):
            return _fallback_route()

        # Genre pack: agent overrides
        if (
            self._routing_config
            and route.intent.value in self._routing_config.agent_overrides
        ):
            override = self._routing_config.agent_overrides[route.intent.value]
            route = IntentRoute(
                intent=route.intent,
                agents=[override],
                confidence=route.confidence,
                reasoning=route.reasoning,
                trigger_art=route.trigger_art,
            )

        return route

    def _is_quiet_turn(self, state_before: GameState, state_after: GameState) -> bool:
        """Detect if a turn had no combat, NPC interaction, or location change."""
        if state_before.location != state_after.location:
            return False
        if state_after.combat.in_combat and not state_before.combat.in_combat:
            return False
        if len(state_after.npc_registry.npcs) != len(state_before.npc_registry.npcs):
            return False
        return True

    def _update_quiet_turn_count(self, *, is_quiet: bool) -> None:
        """Increment quiet turn counter on quiet turns, reset on active turns."""
        if is_quiet:
            self.quiet_turn_count += 1
        else:
            self.quiet_turn_count = 0

    def _build_pacing_hint(self) -> str | None:
        """Build a pacing hint when quiet turns reach the threshold.

        Prefers trope-driven escalation over generic hooks.
        """
        if self.quiet_turn_count < self.pacing_threshold:
            return None

        # Check for active/progressing tropes
        active_tropes = self.state.get_active_tropes()
        if active_tropes and self.genre_pack is not None:
            # Match active trope states to their definitions for narrative_hints
            trope_defs = {t.id: t for t in self.genre_pack.tropes}
            matched = []
            for ts in active_tropes:
                td = trope_defs.get(ts.trope_definition_id)
                if td is not None and td.narrative_hints:
                    matched.append((td.tension_level, td))
            if matched:
                matched.sort(key=lambda x: x[0], reverse=True)
                best = matched[0][1]
                hints = "; ".join(best.narrative_hints)
                return (
                    f"[PACING] {self.quiet_turn_count} quiet turns detected. "
                    f"Escalate tension using the active trope '{best.name}': {hints}"
                )

        # Generic fallback
        return (
            f"[PACING] {self.quiet_turn_count} quiet turns detected. "
            f"Introduce a complication, threat, or hook to escalate tension and re-engage the player."
        )

    def _build_drama_pacing_hint(self) -> str | None:
        """Build a drama-weight pacing hint from current combat state.

        Returns a narrator pacing instruction based on drama_weight, or None
        if not in combat or drama_weight is not set.
        """
        from sidequest.game.tension import drama_weight_to_pacing_hint

        if not self.state.combat.in_combat:
            return None
        if self.state.combat.drama_weight is None:
            return None
        return drama_weight_to_pacing_hint(self.state.combat.drama_weight)

    def _resolve_active_character_index(self, player_id: str | None) -> int:
        """Resolve the active character index from player_id."""
        if player_id is not None and self.state.characters:
            for i, c in enumerate(self.state.characters):
                if getattr(c, "player_name", None) == player_id:
                    return i
        return 0

    def _build_agent_context(
        self, agent_name: str, player_input: str, player_id: str | None = None,
    ) -> str:
        """Build role-specific context for the given agent.

        For narrator, context is ordered by attention zone:
        PRIMACY: active character → EARLY: world situation → VALLEY: other characters → LATE: quests/hints
        """
        active_idx = self._resolve_active_character_index(player_id)
        char = self.state.characters[active_idx] if self.state.characters else None

        if agent_name == "narrator" and char is not None:
            # Power-grab detection: evaluate player input for monkey's paw wishes
            wish = self._wish_engine.evaluate(
                player_name=char.name, action_text=player_input,
            )
            if wish is not None:
                self.state.genie_wishes.append(wish)
                log.info("Power grab detected: %s → %s", wish.wish_text, wish.consequence_category)

            # --- PRIMACY: Active character (who the narrator is talking to) ---
            # Inject continuity corrections from previous turn (if any)
            corrections_block = ""
            if getattr(self, "_continuity_corrections", ""):
                corrections_block = (
                    "<!-- CONTINUITY CORRECTION (from previous response) -->\n"
                    + self._continuity_corrections
                )
                self._continuity_corrections = ""

            active_block = format_character_context(char)
            active_hooks = format_hooks_context(char)
            if active_hooks:
                active_block = active_block + "\n" + active_hooks
            if char.player_name:
                active_block = f"<!-- Player: {char.player_name} -->\n" + active_block
            active_block = "<!-- ACTIVE CHARACTER -->\n" + active_block

            # --- EARLY: World situation (where, when, what's happening) ---
            world_context_parts = []
            if self.state.location:
                world_context_parts.append(f"Current location: {self.state.location}")
            if self.state.atmosphere:
                world_context_parts.append(f"Atmosphere: {self.state.atmosphere}")
            if self.state.combat.in_combat:
                cb = self.state.combat
                world_context_parts.append(
                    f"COMBAT ACTIVE: Round {cb.round_number}, "
                    f"Turn order: {', '.join(cb.turn_order)}, "
                    f"Current turn: {cb.current_turn}"
                )
                if cb.enemies:
                    enemy_status = ", ".join(
                        f"{e.get('name', '?')} HP:{e.get('hp', '?')}/{e.get('max_hp', '?')}"
                        for e in cb.enemies
                    )
                    world_context_parts.append(f"Enemies: {enemy_status}")
            if self.state.active_stakes:
                world_context_parts.append(f"Active stakes: {self.state.active_stakes}")
            if self.state.points_of_interest:
                poi_names = ", ".join(
                    p.get("name", str(p)) if isinstance(p, dict) else str(p)
                    for p in self.state.points_of_interest
                )
                world_context_parts.append(f"Points of interest: {poi_names}")
            # Trope context: active tropes with progression and narrative hints
            if self.genre_pack and self.genre_pack.tropes:
                trope_ctx = format_trope_context(self.state, self.genre_pack.tropes)
                if trope_ctx:
                    world_context_parts.append(trope_ctx)

            # Topology context: known regions, routes, distances
            if self.genre_pack:
                topo_ctx = format_topology_context(
                    self.state, getattr(self.genre_pack, "cartography", None)
                )
                if topo_ctx:
                    world_context_parts.append(topo_ctx)

            world_block = "<!-- World State -->\n" + "\n".join(world_context_parts) if world_context_parts else ""

            # --- VALLEY: Other party members (background context) ---
            other_blocks = []
            for i, pc in enumerate(self.state.characters):
                if i == active_idx:
                    continue
                pc_block = format_character_context(pc)
                pc_hooks = format_hooks_context(pc)
                if pc_hooks:
                    pc_block = pc_block + "\n" + pc_hooks
                if pc.player_name:
                    pc_block = f"<!-- Player: {pc.player_name} -->\n" + pc_block
                other_blocks.append(pc_block)
            others_block = "\n\n".join(other_blocks) if other_blocks else ""

            # Wish context: active genie wishes the narrator should account for
            wishes = self.state.genie_wishes
            if wishes:
                wish_ctx = format_wish_context(wishes)
                if wish_ctx:
                    others_block = (others_block + "\n\n" + wish_ctx) if others_block else wish_ctx

            # --- VALLEY: Per-turn lore retrieval (RAG) ---
            if self._lore_retriever is not None:
                try:
                    fragments = self._lore_retriever.retrieve(
                        player_input=player_input,
                        game_state=self.state,
                        agent_name=agent_name,
                    )
                    if fragments:
                        lore_parts = [f.content for f in fragments]
                        lore_block = "<!-- Relevant Lore -->\n" + "\n".join(lore_parts)
                        others_block = (others_block + "\n\n" + lore_block) if others_block else lore_block
                except Exception as exc:
                    log.warning("Per-turn lore retrieval failed: %s", exc)

            # --- LATE: Quests (near user-input for recency) ---
            late_parts = []
            if self.state.quest_log:
                quests = ", ".join(f"{k}: {v}" for k, v in self.state.quest_log.items())
                late_parts.append(f"Active quests: {quests}")
            # Ability failure instructions: how to narrate near-misses (Rule of Cool)
            ability_instructions = format_ability_failure_instructions(
                getattr(char, "known_abilities", None)
            )
            if ability_instructions:
                late_parts.append(ability_instructions)
            late_block = "\n".join(late_parts) if late_parts else ""

            # Assemble in zone order: corrections → primacy → early → valley → late
            parts = [p for p in [corrections_block, active_block, world_block, others_block, late_block] if p]
            state_block = "\n\n".join(parts)
        elif agent_name == "combat" and char is not None:
            banned_spells = (
                self.genre_pack.rules.banned_spells
                if self.genre_pack and self.genre_pack.rules
                else None
            )
            state_block = format_combat_context(char, banned_spells=banned_spells)
            hooks_block = format_hooks_context(char)
            if hooks_block:
                state_block = state_block + "\n" + hooks_block
            # Inject current combat state so combat agent sees the battlefield
            cb = self.state.combat
            if cb.in_combat:
                combat_lines = [
                    f"Round: {cb.round_number}",
                    f"Turn order: {', '.join(cb.turn_order)}",
                    f"Current turn: {cb.current_turn}",
                ]
                for e in cb.enemies:
                    name = e.get("name", "?") if isinstance(e, dict) else getattr(e, "name", "?")
                    hp = e.get("hp", "?") if isinstance(e, dict) else getattr(e, "hp", "?")
                    max_hp = e.get("max_hp", "?") if isinstance(e, dict) else getattr(e, "max_hp", "?")
                    ac = e.get("ac", "?") if isinstance(e, dict) else getattr(e, "ac", "?")
                    combat_lines.append(f"Enemy: {name} HP:{hp}/{max_hp} AC:{ac}")
                if cb.drama_weight is not None:
                    combat_lines.append(f"Drama weight: {cb.drama_weight}")
                state_block += "\n\n<!-- Combat State -->\n" + "\n".join(combat_lines)
        elif agent_name == "npc":
            # Identify target NPC from player input
            target_npc = self.intent_router._extract_target_npc(
                player_input, self.state
            )
            if target_npc is not None:
                # Find the NPC object and format its context
                npc_obj = next(
                    (n for n in self.state.npc_registry.npcs
                     if n.name == target_npc),
                    None,
                )
                if npc_obj is not None:
                    state_block = format_npc_context(npc_obj, game_state=self.state)
                    if npc_obj.role == "merchant":
                        state_block = state_block + "\n" + format_merchant_context(npc_obj)
                    # Append disposition-aware dialogue context
                    from sidequest.game.dialogue import build_dialogue_context
                    state_block = state_block + "\n" + build_dialogue_context(npc_obj)
                else:
                    state_block = self.state.to_json()
            else:
                # Fallback: full state when no specific NPC identified
                state_block = self.state.to_json()
            if char is not None:
                hooks_block = format_hooks_context(char)
                if hooks_block:
                    state_block = state_block + "\n" + hooks_block
        elif agent_name == "world_state":
            state_block = format_world_state_context(self.state)
            carto_block = format_cartography_context(self.state, self.genre_pack) if self.genre_pack else ""
            if carto_block:
                state_block = state_block + "\n" + carto_block
            if char is not None:
                hooks_block = format_hooks_context(char)
                if hooks_block:
                    state_block = state_block + "\n" + hooks_block
        else:
            state_block = self.state.to_json()

        # Per-turn lore retrieval for non-narrator agents
        if agent_name != "narrator" and self._lore_retriever is not None:
            try:
                fragments = self._lore_retriever.retrieve(
                    player_input=player_input,
                    game_state=self.state,
                    agent_name=agent_name,
                )
                if fragments:
                    lore_parts = [f.content for f in fragments]
                    lore_block = "<!-- Relevant Lore -->\n" + "\n".join(lore_parts)
                    state_block = state_block + "\n\n" + lore_block
            except Exception as exc:
                log.warning("Per-turn lore retrieval failed for %s: %s", agent_name, exc)

        # Compute tone context from axis values + genre pack axes config
        tone_block = ""
        genre_pack = getattr(self, "genre_pack", None)
        if (
            genre_pack is not None
            and genre_pack.axes is not None
            and self.state.axis_values
        ):
            tone_block = format_tone_context(
                self.state.axis_values,
                genre_pack.axes.definitions,
                genre_pack.axes.modifiers,
            )

        context_parts = []
        if tone_block:
            context_parts.append(tone_block)
        context_parts.append(
            f"<context>\n{state_block}\n</context>\n\n"
            f"<user-input>\n{player_input}\n</user-input>"
        )
        context = "\n\n".join(context_parts)

        # Inject pacing hint for narrator
        if agent_name == "narrator":
            hint = self._build_pacing_hint()
            if hint:
                context = f"{hint}\n\n{context}"

            # Inject pending escalation beats
            if self._pending_escalation_beats:
                for ts, beat in self._pending_escalation_beats:
                    context = (
                        f"[ESCALATION] Trope '{ts.trope_definition_id}' at "
                        f"{beat.at:.0%}: {beat.event}"
                        f"{' (Stakes: ' + beat.stakes + ')' if beat.stakes else ''}"
                        f"\n\n{context}"
                    )
                self._pending_escalation_beats.clear()

        return context

    async def generate_scene_greeting(
        self, state: GameState, max_log_entries: int = 20,
    ) -> str:
        """Generate a narrator scene greeting from saved game state.

        If the state has no location (fresh start), returns a generic opening
        without invoking the narrator agent.
        """
        if not state.location:
            return "Your adventure is about to begin. What do you do?"

        # Build the narrator prompt with full session context
        parts: list[str] = []
        parts.append("The player is reconnecting to a session in progress.")
        parts.append(f"Current location: {state.location}")
        if state.atmosphere:
            parts.append(f"Atmosphere: {state.atmosphere}")
        if state.notes:
            parts.append("Notes: " + "; ".join(state.notes))

        # NPCs present — disambiguated roster so narrator doesn't replay introductions
        if state.npc_registry.npcs:
            npc_lines = []
            for npc in state.npc_registry.npcs:
                desc = f"{npc.name} ({npc.role}"
                if npc.location:
                    desc += f", {npc.location}"
                desc += f", {npc.attitude})"
                npc_lines.append(desc)
            parts.append("\nNPCs already known to the player:\n  " + "\n  ".join(npc_lines))

        # Active stakes and quests — what the player was working on
        if state.active_stakes:
            parts.append(f"\nActive stakes: {state.active_stakes}")
        if state.quest_log:
            quests = ", ".join(f"{k}: {v}" for k, v in state.quest_log.items())
            parts.append(f"Active quests: {quests}")

        # Established lore — what's already been revealed
        if state.lore_established:
            parts.append("\nEstablished lore: " + "; ".join(state.lore_established[-10:]))

        # Include recent narrative log as "Previously..." context
        if state.narrative_log:
            recent = state.narrative_log[-max_log_entries:]
            parts.append("\nPreviously:")
            for entry in recent:
                speaker = entry.speaker or "unknown"
                text = entry.description
                parts.append(f"  [{speaker}] {text}")

        parts.append(
            "\nDescribe the current scene to welcome the player back. "
            "Do NOT re-introduce NPCs the player already knows — they're listed above. "
            "Set the mood, remind them where they are, and what's at stake."
        )

        prompt = "\n".join(parts)
        log.info("[GREETING] calling narrator (system_prompt=%d chars, prompt=%d chars)...",
                 len(self.sessions["narrator"].system_prompt), len(prompt))
        import time as _time
        _t0 = _time.monotonic()
        response = await self.sessions["narrator"].send(prompt)
        log.info("[GREETING] narrator responded (%.1fs, %d chars)", _time.monotonic() - _t0, len(response))

        # Prepend session opener if available
        opener = self.get_session_opener_text()
        if opener:
            response = opener + "\n\n" + response

        return response

    def get_session_opener_text(self) -> str | None:
        """Return composed session opener text, consuming the result."""
        result = self._opener_result
        if result is None:
            return None
        self._opener_result = None
        return result if isinstance(result, str) else None

    async def generate_idle_nudge(self) -> str:
        """Generate a brief, scene-aware nudge for idle players.

        Called by the idle timer when no player input has been received
        for the configured threshold. Returns 1-2 sentences of ambient
        narration that reminds players the world is waiting.
        """
        fallback = "The story awaits your next move."
        try:
            parts: list[str] = []
            parts.append(f"Location: {self.state.location or 'unknown'}")
            if self.state.atmosphere:
                parts.append(f"Atmosphere: {self.state.atmosphere}")

            # Recent narrative for context
            if self.state.narrative_log:
                last = self.state.narrative_log[-1]
                parts.append(f"Last narration: {last.description[:200]}")

            parts.append(
                "\nThe players have been quiet for a while. "
                "Write a 1-2 sentence ambient nudge that reminds them the world is "
                "alive and waiting. Do NOT advance the plot. Do NOT introduce new threats. "
                "Just describe something small in the environment — a sound, a shift in "
                "light, an NPC glancing over — and end with an implicit invitation to act."
            )

            prompt = "\n".join(parts)
            response = await self.sessions["narrator"].send(prompt)
            return response.strip() if response and response.strip() else fallback
        except Exception:
            log.exception("generate_idle_nudge failed")
            return fallback

    async def handle_player_input(
        self, player_input: str, player_id: str | None = None,
    ) -> str:
        """Route player input to the right agent and return the Narrator response."""
        try:
            # Sanitize player input at entry — all downstream uses get clean text
            player_input = _sanitize_player_input(player_input)

            # Pacing telemetry: record time since last response
            self.pacing_telemetry.mark_input_received()

            # Cancel speculative work before any processing
            await self.playback_scheduler.on_player_input()

            # Short-circuit: slash commands bypass IntentRouter entirely
            if self.slash_command_router is not None:
                matched = self.slash_command_router.match(player_input)
                if matched is not None:
                    cmd_name, args = matched
                    return self.slash_command_router.dispatch(cmd_name, args, self.state)

            # Check speculative cache before calling narrator
            cache_key = f"player_action:{player_input}"
            cached = self.playback_scheduler.get_cached_response(cache_key)
            if cached is not None:
                return cached

            route = self._route(player_input)

            # Accusation interception — scenario pack mechanic
            if route.intent.value == "accuse" and self._scenario_assignment is not None:
                return await self._handle_accusation(player_input)

            agent_name = route.primary_agent
            session = self.sessions[agent_name]

            # Refresh system prompt per-turn via composer (fresh lore, tropes, state)
            active_idx = self._resolve_active_character_index(player_id)
            session.system_prompt = self.composer.compose_system_prompt(
                agent_name, self.state,
                active_character_index=active_idx,
                player_input=player_input,
            )

            # Inject scenario context into narrator/NPC prompts
            context = self._build_agent_context(agent_name, player_input, player_id)
            if self._scenario_pack is not None:
                context = self._inject_scenario_context(agent_name, context)
            # Inject pending NPC autonomous actions into narrator context
            if agent_name == "narrator" and self._pending_npc_actions:
                from sidequest.scenario.npc_actions import format_npc_actions_for_narrator
                npc_action_text = format_npc_actions_for_narrator(self._pending_npc_actions)
                if npc_action_text:
                    context += "\n\n" + npc_action_text
                self._pending_npc_actions = []
            if agent_name == "narrator":
                context += "\n\n[BREVITY: Respond in 3-5 sentences max. Keep it punchy. One vivid detail, not three.]"
            response = await session.send(context)

            # Fire pipelines — state update FIRST so render sees fresh state
            if self.sync_pipeline:
                try:
                    await self._bg_state_update(player_input, response)
                except Exception:
                    log.exception("Background state update failed")
                try:
                    await self._bg_render(response)
                except Exception:
                    log.exception("Background render failed")
                try:
                    await self._bg_audio(response)
                except Exception:
                    log.exception("Background audio failed")
                try:
                    await self._bg_voice(response)
                except Exception:
                    log.exception("Background voice failed")
                try:
                    await self._bg_document(response)
                except Exception:
                    log.exception("Background document render failed")
            else:
                # Fire render IMMEDIATELY — it only needs the narrator response,
                # not fresh state. State update runs in parallel.
                for coro in [
                    self._bg_state_update(player_input, response),
                    self._bg_render(response),
                    self._bg_audio(response),
                    self._bg_voice(response),
                    self._bg_document(response),
                ]:
                    task = asyncio.create_task(coro)
                    self._bg_tasks.add(task)
                    task.add_done_callback(self._bg_tasks.discard)
                    task.add_done_callback(self._bg_task_done)

            # Pacing telemetry: mark response delivery for next input timing
            self.pacing_telemetry.mark_response_sent()

            return response
        except Exception as exc:
            log.error("handle_player_input failed: %s", exc, exc_info=True)
            return sanitize_error_for_player(exc)

    async def handle_player_input_streaming(
        self, player_input: str, player_id: str | None = None,
    ) -> AsyncIterator[str]:
        """Streaming variant of handle_player_input — yields chunks as they arrive.

        After iteration completes, background pipelines are fired with the
        full concatenated response (same as the bulk path).
        """
        player_input = _sanitize_player_input(player_input)
        self.pacing_telemetry.mark_input_received()
        await self.playback_scheduler.on_player_input()

        # Slash commands — not streamable, yield the whole result
        if self.slash_command_router is not None:
            matched = self.slash_command_router.match(player_input)
            if matched is not None:
                cmd_name, args = matched
                yield self.slash_command_router.dispatch(cmd_name, args, self.state)
                return

        # Speculative cache hit — yield whole cached response
        cache_key = f"player_action:{player_input}"
        cached = self.playback_scheduler.get_cached_response(cache_key)
        if cached is not None:
            yield cached
            return

        import time as _time

        log.info("[STREAM] routing input: %r", player_input[:80])
        t0 = _time.monotonic()
        route = self._route(player_input)
        agent_name = route.primary_agent
        session = self.sessions[agent_name]
        log.info("[STREAM] routed to %s (%.0fms)", agent_name, (_time.monotonic() - t0) * 1000)

        # Refresh system prompt per-turn via composer (fresh lore, tropes, state)
        t1 = _time.monotonic()
        active_idx = self._resolve_active_character_index(player_id)
        log.info("[STREAM] composing system prompt for %s...", agent_name)
        session.system_prompt = self.composer.compose_system_prompt(
            agent_name, self.state,
            active_character_index=active_idx,
            player_input=player_input,
        )
        log.info("[STREAM] system prompt composed (%.0fms, %d chars)", (_time.monotonic() - t1) * 1000, len(session.system_prompt))

        t2 = _time.monotonic()
        log.info("[STREAM] building agent context...")
        context = self._build_agent_context(agent_name, player_input, player_id)
        if agent_name == "narrator":
            context += "\n\n[BREVITY: Respond in 3-5 sentences max. Keep it punchy. One vivid detail, not three.]"
        log.info("[STREAM] context built (%.0fms, %d chars)", (_time.monotonic() - t2) * 1000, len(context))

        # Stream chunks from the agent, buffering the full response
        log.info("[STREAM] calling claude -p for %s...", agent_name)
        t3 = _time.monotonic()
        full_parts: list[str] = []
        chunk_count = 0
        async for chunk in session.send_streaming(context):
            full_parts.append(chunk)
            chunk_count += 1
            if chunk_count == 1:
                log.info("[STREAM] first chunk received (%.1fs)", _time.monotonic() - t3)
            yield chunk

        response = "".join(full_parts)
        log.info("[STREAM] streaming complete: %d chunks, %d chars (%.1fs total)", chunk_count, len(response), _time.monotonic() - t3)

        # Continuity check: detect narrator drift for correction on next turn
        if agent_name == "narrator":
            try:
                t4 = _time.monotonic()
                result = self._continuity_validator.validate(response, self.state)
                self._continuity_corrections = result.format_corrections()
                log.info("[STREAM] continuity check (%.0fms)", (_time.monotonic() - t4) * 1000)
            except Exception:
                log.warning("Continuity validation failed — skipping")

        # Fire background pipelines with the complete response
        log.info("[STREAM] firing background pipelines...")
        if self.sync_pipeline:
            try:
                await self._bg_state_update(player_input, response)
            except Exception:
                log.exception("Background state update failed")
            try:
                await self._bg_render(response)
            except Exception:
                log.exception("Background render failed")
            try:
                await self._bg_audio(response)
            except Exception:
                log.exception("Background audio failed")
            try:
                await self._bg_voice(response)
            except Exception:
                log.exception("Background voice failed")
            try:
                await self._bg_document(response)
            except Exception:
                log.exception("Background document render failed")
        else:
            for coro in [
                self._bg_state_update(player_input, response),
                self._bg_render(response),
                self._bg_audio(response),
                self._bg_voice(response),
                self._bg_document(response),
            ]:
                task = asyncio.create_task(coro)
                self._bg_tasks.add(task)
                task.add_done_callback(self._bg_tasks.discard)
                task.add_done_callback(self._bg_task_done)

        self.pacing_telemetry.mark_response_sent()

    @staticmethod
    def _bg_task_done(t: asyncio.Task) -> None:  # type: ignore[type-arg]
        """Log exceptions from background tasks instead of swallowing them."""
        if not t.cancelled():
            exc = t.exception()
            if exc:
                log.error("BG_TASK_FAILED: %s — %s", t.get_name(), exc, exc_info=exc)

    # -- Scenario pack methods ------------------------------------------------

    def _inject_scenario_context(self, agent_name: str, context: str) -> str:
        """Inject scenario-specific context into agent prompts."""
        if self._scenario_pack is None or self._scenario_assignment is None:
            return context

        parts = [context]

        # Pacing status for narrator
        if agent_name == "narrator" and self._pacing_runtime is not None:
            act = self._pacing_runtime.current_act
            parts.append(f"\n\n<!-- SCENARIO PACING: scene {self._pacing_runtime.scenes_consumed}"
                         f"/{self._pacing_runtime.scenes_consumed + self._pacing_runtime.scenes_remaining}"
                         f" | act: {act.name if act else '?'}"
                         f" | tone: {act.narrator_tone if act else 'neutral'}"
                         f" | progression: {self._pacing_runtime.progression:.0%} -->")
            if self._pacing_runtime.is_finale():
                parts.append("\n<!-- SCENARIO: THIS IS THE FINALE. Maximum dramatic tension. -->")

        # Placed evidence for narrator (so it can describe discoverable clues)
        if agent_name == "narrator" and self._placed_evidence:
            obvious = [e for e in self._placed_evidence
                       if e.visibility == "obvious" and not e.is_red_herring]
            if obvious:
                clue_list = "; ".join(f"{e.description} (at {e.location})" for e in obvious[:3])
                parts.append(f"\n<!-- DISCOVERABLE EVIDENCE: {clue_list} -->")

        # NPC guilt/innocence context
        if agent_name == "npc" and self._npc_prompt_builder is not None:
            # Find which NPC is being talked to
            for snpc in self._scenario_pack.npcs:
                if snpc.id == self._scenario_assignment.suspect_id:
                    guilt_ctx = {
                        "truth": snpc.when_guilty.truth,
                        "cover_story": snpc.when_guilty.cover_story,
                        "breaking_point": snpc.when_guilty.breaking_evidence,
                    }
                    npc_dict = {"npc_id": snpc.id, "name": snpc.name,
                                "archetype_ref": snpc.archetype_ref}
                    parts.append("\n\n" + self._npc_prompt_builder.build_guilty(
                        npc=npc_dict, guilt_context=guilt_ctx))
                    break

        return "\n".join(parts)

    async def _handle_accusation(self, player_input: str) -> str:
        """Handle a player accusation in a scenario pack session."""
        if self._scenario_assignment is None or self._pacing_runtime is None:
            return "There's no investigation in progress."

        try:
            from sidequest.scenario.accusation import AccusationResolver, Accusation

            resolver = AccusationResolver(
                assignment=self._scenario_assignment,
                discovered_clues=self._placed_evidence,
                pacing=self._pacing_runtime,
                npcs=self._scenario_pack.npcs if self._scenario_pack else [],
            )

            if not resolver.can_accuse():
                prog = self._pacing_runtime.progression
                return (f"You haven't gathered enough evidence yet. "
                        f"The investigation is only {prog:.0%} complete. "
                        f"Keep searching — the truth is out there.")

            # Parse the accusation from player input — let the narrator dramatize it
            # For now, extract the accused name from input
            accused = player_input.lower()
            for keyword in ("accuse", "i accuse", "it was", "the killer is", "the murderer is", "the rat is"):
                accused = accused.replace(keyword, "").strip()
            accused = accused.strip("., !?")

            accusation = Accusation(
                accused_name=accused,
                reasoning=player_input,
                evidence_cited=[e.clue_id for e in self._placed_evidence if not e.is_red_herring][:3],
                confidence_level=0.7,
            )

            result = resolver.resolve(accusation)
            log.info("SCENARIO: accusation resolved — verdict=%s", result.verdict)

            # Let the narrator dramatize the result
            session = self.sessions["narrator"]
            drama_prompt = (
                f"The player has made their accusation: '{player_input}'\n"
                f"Verdict: {result.verdict.value}\n"
                f"Consequence: {result.consequence_description}\n\n"
                f"Narrate this dramatic revelation. If correct, unmask the killer. "
                f"If wrong, show the consequences. Make it cinematic."
            )
            response = await session.send(drama_prompt)
            return response

        except Exception as exc:
            log.error("SCENARIO: accusation handling failed: %s", exc, exc_info=True)
            return "Something went wrong with your accusation. Try again."

    # -- Background pipelines ------------------------------------------------

    async def _bg_render(self, response: str) -> None:
        """Background: emit StageCues to render queue.

        When the GameServer has already interpreted cues and submitted them
        (with render_id in metadata), this method is a no-op to avoid
        double-interpret and render_id mismatches.
        """
        if self.render_queue is None:
            log.warning("RENDER: skipped — no render queue")
            return
        # Server already submitted cues with render_ids — skip to avoid duplicates
        if getattr(self, "_server_submitted_render", False):
            self._server_submitted_render = False
            log.info("RENDER: skipped — server already submitted cues with render_ids")
            return
        try:
            if not should_generate(response, self.state, self._previous_location):
                log.info("RENDER: beat filter suppressed (location=%s)", self.state.location)
                self._previous_location = self.state.location
                return
            log.warning("RENDER: beat filter passed, interpreting scene...")
            cues = self.scene_interpreter.interpret(response, self.state)
            log.warning("RENDER: %d cues extracted", len(cues))
            for cue in cues:
                cue.turn_id = self.turn_count
                log.warning("RENDER: submitting tier=%s subject=%s", cue.tier, cue.subject[:80] if cue.subject else "None")
                await self.render_queue.submit(cue)
            self._previous_location = self.state.location
        except Exception as exc:
            log.warning("Render queue submission failed: %s", exc)

    async def _render_document(self, event) -> Path | None:
        """Render an in-game document and return the output path."""
        from sidequest.tools.document_renderer import render_document

        try:
            output_dir = Path(".sidequest") / "renders"
            output_dir.mkdir(parents=True, exist_ok=True)
            import uuid as _uuid

            output_path = output_dir / f"{_uuid.uuid4().hex}.png"
            render_document(
                event.genre,
                event.template_name,
                event.to_render_texts(),
                output_path=output_path,
            )
            log.info("DOCUMENT: rendered %s → %s", event.title, output_path)
            return output_path
        except Exception as exc:
            log.warning("Document rendering failed: %s", exc)
            return None

    async def rewrite_for_players(
        self, narration: str, characters: list | None = None
    ) -> dict[str, str]:
        """Rewrite narration per-player based on perception modifiers."""
        from sidequest.agents.perception_rewriter import PerceptionRewriter

        chars = characters or self.state.characters
        rewriter = PerceptionRewriter()
        return await rewriter.rewrite_for_players(narration, chars, self.state)

    async def _bg_audio(self, response: str) -> None:
        """Background: MusicDirector with AudioInterpreter fallback."""
        if self.audio_queue is None:
            log.debug("_bg_audio skipped: no audio_queue")
            return
        try:
            audio_cues = []
            if self.music_director is not None:
                try:
                    audio_cues = await self.music_director.interpret(response, self.state)
                    log.info("MusicDirector cues: %d", len(audio_cues))
                except Exception as exc:
                    log.warning("MusicDirector interpretation failed: %s", exc)
            if not audio_cues and self.audio_interpreter is not None:
                try:
                    audio_cues = self.audio_interpreter.interpret(
                        response,
                        self.genre_pack.audio,
                    )
                    log.info("AudioInterpreter fallback cues: %d", len(audio_cues))
                except Exception as exc:
                    log.warning("AudioInterpreter failed: %s", exc)
            for cue in audio_cues:
                await self.audio_queue.enqueue(cue)
        except Exception as exc:
            log.warning("Audio pipeline failed: %s", exc)

    async def _bg_voice(self, response: str) -> None:
        """Background: TTS pipeline via _process_voice_narration."""
        try:
            await self._process_voice_narration(response)
        except Exception as exc:
            log.warning("Voice pipeline failed: %s", exc)

    # ── Document triggers ─────────────────────────────────────────────
    # Patterns that indicate a document is being presented in the narrative.
    # Each maps to a template name. Only fires on explicit document delivery —
    # "Cost Scales with Drama" (SOUL.md).
    _DOCUMENT_TRIGGERS: dict[str, str] = {
        # low_fantasy
        "hands you a scroll": "scroll",
        "hands you a letter": "letter",
        "unfurls a scroll": "scroll",
        "reads from a scroll": "scroll",
        "a posted notice": "scroll",
        "nailed to the door": "scroll",
        "opens the letter": "letter",
        "sealed letter": "letter",
        "royal decree": "scroll",
        "wanted poster": "scroll",
        # mutant_wasteland
        "terminal flickers": "terminal",
        "terminal displays": "terminal",
        "screen reads": "terminal",
        "cracked screen": "terminal",
        "data pad": "terminal",
        "holographic display": "terminal",
        # generic
        "inscription reads": "scroll",
        "carved into the stone": "scroll",
        "written on the wall": "scroll",
    }

    def _detect_document(self, response: str) -> tuple[str, str, str] | None:
        """Detect if the narrator response contains a document delivery.

        Returns (template_name, title, body) or None.
        """
        response_lower = response.lower()
        matched_template = None
        for trigger, template in self._DOCUMENT_TRIGGERS.items():
            if trigger in response_lower:
                matched_template = template
                break

        if matched_template is None:
            return None

        # Extract quoted or formatted text as the document content.
        # Look for text between quotes, or after "reads:" / "says:"
        import re

        # Try to find quoted document text
        quoted = re.findall(r'"([^"]{20,})"', response)
        if not quoted:
            # Try text after a colon on the trigger line
            quoted = re.findall(r'(?:reads?|says?|displays?|states?):\s*(.{20,}?)(?:\.|$)', response, re.IGNORECASE)

        if not quoted:
            return None

        body = quoted[0].strip()

        # Extract a title if there's a short phrase before longer text
        title = ""
        lines = body.split("\n")
        if len(lines) > 1 and len(lines[0]) < 40:
            title = lines[0].strip()
            body = "\n".join(lines[1:]).strip()

        if not title:
            # Generate a generic title from template
            title_map = {
                "scroll": "Notice",
                "letter": "Letter",
                "terminal": "SYSTEM MESSAGE",
            }
            title = title_map.get(matched_template, "Document")

        return matched_template, title, body

    async def _bg_document(self, response: str) -> None:
        """Background: detect and render in-game documents from narrator response."""
        if self._on_render_complete is None:
            log.debug("DOCUMENT: skipped — no render callback wired")
            return

        result = self._detect_document(response)
        if result is None:
            log.debug("DOCUMENT: no document triggers matched in narration")
            return

        template_name, title, body = result

        genre_slug = self.state.genre_slug or "low_fantasy"

        try:
            from sidequest.tools.document_renderer import render_document, list_templates

            # Check template exists for this genre
            available = list_templates(genre_slug)
            if template_name not in available:
                log.warning("DOCUMENT: template '%s' not found for genre '%s' (available: %s)",
                            template_name, genre_slug, available)
                return

            from pathlib import Path
            import tempfile

            # Render to temp file
            out_path = Path(tempfile.mktemp(suffix=".png", prefix=f"doc_{template_name}_"))
            render_document(
                genre=genre_slug,
                template_name=template_name,
                texts={"title": title, "body": body},
                output_path=out_path,
            )

            log.info("Document rendered: %s (%s)", template_name, out_path)

            # Deliver via the render callback
            await self._on_render_complete({"image_path": str(out_path), "type": "document"})

        except Exception as exc:
            log.warning("Document rendering failed: %s", exc)

    _TIER_NAMES = ["Unawakened", "Novice", "Adept", "Master"]

    def _resolve_tier_label(self, event) -> str:
        """Get a human-readable tier label from unlock data or fallback names."""
        if self.genre_pack and self.genre_pack.progression:
            for aff_def in self.genre_pack.progression.affinities:
                if aff_def.name == event.affinity_name:
                    unlocks = getattr(aff_def, "unlocks", None)
                    if unlocks is None and hasattr(aff_def, "model_extra"):
                        unlocks = aff_def.model_extra.get("unlocks")
                    if unlocks:
                        tier_data = unlocks.get(f"tier_{event.new_tier}", {})
                        name = tier_data.get("name")
                        if name:
                            return name
        if 0 <= event.new_tier < len(self._TIER_NAMES):
            return self._TIER_NAMES[event.new_tier]
        return f"Tier {event.new_tier}"

    async def _bg_state_update(self, player_input: str, response: str) -> None:
        """Background: world_state agent update, sync, auto-save, passive trope tick."""
        import time as _time

        try:
            t0 = _time.monotonic()
            log.info("[BG_STATE] composing world_state system prompt...")
            # Refresh world_state system prompt per-turn
            self.sessions["world_state"].system_prompt = self.composer.compose_system_prompt(
                "world_state", self.state, player_input=player_input,
            )
            log.info("[BG_STATE] system prompt composed (%.0fms)", (_time.monotonic() - t0) * 1000)

            # Build context matching _build_agent_context("world_state")
            state_block = format_world_state_context(self.state)
            if self.genre_pack:
                carto_block = format_cartography_context(self.state, self.genre_pack)
                if carto_block:
                    state_block = state_block + "\n" + carto_block

            log.info("[BG_STATE] calling claude -p for world_state (%d char context)...", len(state_block))
            t1 = _time.monotonic()
            state_update = await self.sessions["world_state"].send(
                f"{state_block}\n\n"
                f"Given this player action and Narrator response, output ONLY a JSON "
                f"patch to the game state. Action: {player_input} | "
                f"Response: {response}"
            )
            log.info("[BG_STATE] world_state responded (%.1fs, %d chars)", _time.monotonic() - t1, len(state_update))
            patch_ok = self._apply_state_update(state_update)
            log.info("[BG_STATE] patch applied: %s", "OK" if patch_ok else "FAILED")

            # When patch fails, preserve current location — don't guess from regex
            if not patch_ok:
                log.warning("State patch failed; location unchanged at %s", self.state.location)

            # Passive trope tick — pure computation, zero API cost
            self.turn_count += 1

            # Scenario pacing — advance scene counter, fire pressure events
            if self._pacing_runtime is not None:
                pressure_events = self._pacing_runtime.advance_scene()
                if pressure_events:
                    log.info("SCENARIO: pressure events fired at scene %d: %s",
                             self._pacing_runtime.scenes_consumed,
                             [e.event for e in pressure_events])
                beats = self._pacing_runtime.active_escalation_beats()
                if beats:
                    log.info("SCENARIO: escalation beats active: %s",
                             [b.event if hasattr(b, 'event') else str(b) for b in beats])
                log.info("SCENARIO: scene %d/%d (%.0f%% progression, act=%s)",
                         self._pacing_runtime.scenes_consumed,
                         self._pacing_runtime.scenes_consumed + self._pacing_runtime.scenes_remaining,
                         self._pacing_runtime.progression * 100,
                         self._pacing_runtime.current_act.name if self._pacing_runtime.current_act else "?")

                # Evaluate autonomous NPC actions based on beliefs + pacing act
                if self._npc_action_evaluator is not None and self._pacing_runtime.current_act:
                    from sidequest.scenario.npc_actions import format_npc_actions_for_narrator
                    actions = self._npc_action_evaluator.evaluate_all(
                        self._npc_beliefs, self._pacing_runtime.current_act
                    )
                    if actions:
                        self._pending_npc_actions = actions
                        log.info("SCENARIO: %d NPC autonomous actions queued: %s",
                                 len(actions), [a.action_type for a in actions])

            # Session stats — record this turn
            self.session_stats.record_turn(
                actions={"player": player_input}, turn_number=self.turn_count,
            )

            if self.genre_pack and self.genre_pack.tropes:
                # Snapshot trope statuses before mutation for achievement checks
                old_statuses = {ts.trope_definition_id: ts.status for ts in self.state.active_tropes}

                # Event-driven trope activation: detect triggers in narration
                combined_text = (player_input + " " + response).lower()
                try:
                    from sidequest.agents.world_state import evaluate_trope_triggers

                    events = combined_text.split()
                    new_tropes = evaluate_trope_triggers(
                        self.genre_pack.tropes, events, self.state,
                    )
                    for td in new_tropes:
                        try:
                            self.state.activate_trope(td.id)
                            log.info("Trope activated via event trigger: %s", td.id)
                        except ValueError:
                            log.debug("Trope %s already active — skipping activation", td.id)
                except Exception:
                    log.warning("Trope trigger evaluation failed")

                # Accelerator/decelerator keyword matching
                for ts in self.state.active_tropes:
                    if ts.status.value in ("resolved", "dormant"):
                        continue
                    td = next(
                        (t for t in self.genre_pack.tropes
                         if t.id == ts.trope_definition_id),
                        None,
                    )
                    if td is None or td.passive_progression is None:
                        continue
                    pp = td.passive_progression
                    for keyword in pp.accelerators:
                        if keyword.lower() in combined_text:
                            ts.progression = min(1.0, ts.progression + pp.accelerator_bonus)
                            break
                    for keyword in pp.decelerators:
                        if keyword.lower() in combined_text:
                            ts.progression = max(0.0, ts.progression - pp.decelerator_penalty)
                            break

                fired = self.state.tick_passive_progression(self.genre_pack.tropes)
                if fired:
                    self._pending_escalation_beats.extend(fired)

                # Achievement checks — fire on any trope status change
                for ts in self.state.active_tropes:
                    old_status = old_statuses.get(ts.trope_definition_id, ts.status)
                    if ts.status != old_status:
                        earned = self.achievement_tracker.check(ts, old_status=old_status)
                        if earned:
                            self._progression_events.extend(earned)

            # Affinity tier checks — 37-8: detect tier-ups and announce abilities
            if self.genre_pack and self.state.characters:
                for char in self.state.characters:
                    tier_events = check_affinity_thresholds(char, self.genre_pack)
                    for evt in tier_events:
                        new_abilities = update_abilities_on_tier_up(
                            char, evt, self.genre_pack
                        )
                        # Resolve tier label from unlock data or fallback
                        tier_label = self._resolve_tier_label(evt)
                        self._ability_announcements.append(
                            AbilityAnnouncement(
                                character_name=evt.character_name,
                                affinity_name=evt.affinity_name,
                                old_tier=evt.old_tier,
                                new_tier=evt.new_tier,
                                tier_label=tier_label,
                                new_abilities=new_abilities,
                            )
                        )
                        self._progression_events.append(
                            ProgressionEvent(
                                char_name=evt.character_name,
                                event_type="affinity_tier_up",
                                detail=f"{evt.affinity_name} tier advanced",
                                before=str(evt.old_tier),
                                after=str(evt.new_tier),
                            )
                        )

            # Milestone level-up checks — replicate affinity tier-up pattern
            if self.genre_pack and self.state.characters:
                from sidequest.game.progression import check_milestone_level_up

                for char in self.state.characters:
                    level_event = check_milestone_level_up(char, self.genre_pack)
                    if level_event is not None:
                        self._progression_events.append(
                            ProgressionEvent(
                                char_name=char.name,
                                event_type="level_up",
                                detail=f"Reached level {level_event.new_level}",
                                before=str(level_event.old_level),
                                after=str(level_event.new_level),
                            )
                        )
                        log.info(
                            "Level up: %s %d → %d (+%d HP)",
                            char.name,
                            level_event.old_level,
                            level_event.new_level,
                            level_event.hp_delta,
                        )

            self._sync_state()
            self._auto_save()
            self.audio_snapshot()
        except Exception as exc:
            log.warning("Background world_state update failed: %s", exc)

    async def _process_voice_narration(self, narration: str) -> None:
        """Route narration text through TTS pipeline to voice adapter."""
        if not narration or not narration.strip():
            log.warning("TTS: skipped — empty narration")
            return
        if self.voice_adapter is None or self.voice_router is None:
            log.info("TTS: skipped — no server-side voice adapter (adapter=%s, router=%s)",
                     type(self.voice_adapter).__name__ if self.voice_adapter else "None",
                     type(self.voice_router).__name__ if self.voice_router else "None")
            return
        if not getattr(self.voice_adapter, "is_connected", False):
            log.info("TTS: skipped — server voice adapter not connected")
            return
        log.info("TTS: starting server-side synthesis for %d chars", len(narration))

        try:
            # Digest: condense long narration before TTS
            # Pass drama_weight from combat state when available
            drama_weight = self.state.combat.drama_weight
            tts_text = narration
            if self.digest_processor is not None:
                if self.digest_processor.should_digest(narration, drama_weight=drama_weight):
                    tts_text = await self.digest_processor.digest(narration)
                    log.info(
                        "Digest: %d chars → %d chars",
                        len(narration),
                        len(tts_text),
                    )

            pairs = self.voice_router.route(tts_text)
            if not pairs:
                log.warning("TTS: voice router produced 0 pairs for %d char text", len(tts_text))
                return

            # Collect all synthesized segments to compute actual voice duration
            audio_segments: list[bytes] = []
            total_voice_duration_ms = 0
            for text, preset in pairs:
                if self._synthesis_stream is not None:
                    async for _text, audio, _preset in self._synthesis_stream.synthesize(
                        [(text, preset)]
                    ):
                        audio_segments.append(audio)
                        seg_duration = getattr(audio, "duration_ms", 0)
                        if isinstance(seg_duration, (int, float)):
                            total_voice_duration_ms += int(seg_duration)

            if not audio_segments:
                log.warning("TTS: synthesis produced 0 audio segments from %d text pairs", len(pairs))
                return

            async def _segment_gen():
                for audio in audio_segments:
                    yield audio

            # Ducking: activate before voice, deactivate after
            self.voice_adapter.set_ducking(True)

            # Trigger speculative pre-generation with actual TTS duration
            dw = drama_weight if isinstance(drama_weight, (int, float)) else 0.5
            await self.playback_scheduler.on_playback_start(
                duration_ms=total_voice_duration_ms,
                drama_weight=dw,
            )

            try:
                await self.voice_adapter.stream_voice(_segment_gen())
            finally:
                self.voice_adapter.set_ducking(False)
        except Exception as exc:
            log.warning("Voice narration failed: %s", exc)
            try:
                self.voice_adapter.set_ducking(False)
            except Exception:
                log.exception("Failed to reset voice ducking after error")

    def _auto_save(self) -> None:
        """Save game state to save_dir after each turn."""
        if self.save_dir is not None:
            self.save_dir.mkdir(parents=True, exist_ok=True)
            self.state.save(self.save_dir / "state.json", backup_dir=self.save_dir)

            # Sync new narrative log entries to JSONL for session recap
            new_entries = self.state.narrative_log[self._narrative_log_hwm:]
            if new_entries:
                from sidequest.game.persistence import NarrativeLog

                jsonl = NarrativeLog(self.save_dir / "narrative_log.jsonl")
                for entry in new_entries:
                    jsonl.append(entry.model_dump() if hasattr(entry, "model_dump") else entry)
                self._narrative_log_hwm = len(self.state.narrative_log)

    def _apply_combat_update(self, raw_update: str) -> None:
        """Validate and apply a combat-specific patch, then notify UI."""
        from sidequest.agents.combat import validate_combat_patch

        try:
            patch = validate_combat_patch(raw_update)
            self.state.apply_combat_patch(patch)
            if self.renderer and hasattr(self.renderer, "update_combat_ui"):
                self.renderer.update_combat_ui()
        except Exception as exc:
            log.warning("Failed to apply combat update: %s", exc)

    def _apply_state_update(self, raw_update: str) -> bool:
        """Validate and apply a JSON state patch from the world_state agent.

        Returns True if the patch was applied successfully, False otherwise.
        """
        try:
            validated = validate_patch(raw_update)
            self.state.apply_patch(validated.model_dump(exclude_none=True), genre_pack=self.genre_pack)
            return True
        except Exception as exc:
            log.warning(
                "Failed to apply state update: %s | raw output: %.500s",
                exc,
                raw_update,
            )
            return False

