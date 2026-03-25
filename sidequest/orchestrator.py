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
import logging
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from collections.abc import AsyncIterator
from typing import Any, TypedDict, TYPE_CHECKING

from sidequest.renderer.null import NullRenderer

from sidequest.agents.world_state import (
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
from sidequest.media.pipeline_factory import MediaPipelineFactory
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
from sidequest.game.session import SessionManager
from sidequest.game.playback_scheduler import PlaybackScheduler
from sidequest.game.progression import (
    generate_journey_summary,
)
from sidequest.game.session_stats import SessionStats
from sidequest.renderer.beat_filter import should_generate
from sidequest.action_preprocessor import ActionPreprocessor
from sidequest.slash_commands.tone import register_tone_command
from sidequest.slash_commands.gm import register_gm_command
from sidequest.slash_commands.inventory import register_inventory_command
from sidequest.slash_commands.status import register_status_command


from collections.abc import Awaitable, Callable

if TYPE_CHECKING:
    from sidequest.game.state import GameState
    from sidequest.genre.models import GenrePack, GenreTheme, IntentRoutingConfig
    from sidequest.scenario.initializer import ScenarioInitializer


@dataclass
class AbilityAnnouncement:
    """A tier-up ability announcement."""

    character_name: str
    affinity_name: str
    old_tier: int
    new_tier: int
    tier_label: str
    new_abilities: list[str] = field(default_factory=list)


from sidequest.agents.claude_agent import (  # noqa: E402, F401
    RESPONSE_TIMEOUT,
    AgentError,
    AgentSession,
    AgentTimeoutError,
    ClaudeAgent,
    ExecutionMode,
    _strip_shell_noise,
)

log = logging.getLogger(__name__)

# Section tags that must not appear unescaped in player input
_SECTION_TAGS = re.compile(r"<(/?)(?:system|context|user-input)(?:\s[^>]*)?>", re.IGNORECASE)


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




class Orchestrator:
    """Manages the council of Claude agents that collectively act as Narrator."""

    def __init__(
        self,
        state: GameState | None = None,
        genre_pack: GenrePack | None = None,
        renderer: Any | None = None,
        save_dir: Path | None = None,
        *,
        game_state: GameState | None = None,
        mode: ExecutionMode = ExecutionMode.HEADLESS,
        lore_config: dict[str, bool] | None = None,
        audio_base_path: Path | None = None,
        on_render_complete: Callable[[Any], Awaitable[None]] | None = None,
        voice_adapter: Any | None = None,
        enable_tts: bool = True,
        scene_cache_dir: Path | None = None,
        scenario_name: str | None = None,
    ) -> None:
        # --- Genre-independent init ---
        # Accept both state= (positional) and game_state= (keyword) for flexibility
        resolved_state = state or game_state
        if resolved_state is None:
            raise TypeError("Orchestrator requires a state or game_state argument")
        self.state = resolved_state
        self.genre_pack: GenrePack | None = None  # Set by bind_genre()
        self.renderer = renderer
        self.save_dir = save_dir
        self.session_manager = SessionManager(save_dir or Path("."))
        if save_dir is not None:
            self.session_manager.saves_root = save_dir.parent
        self.mode = mode
        self.lore_config = lore_config
        self.audio_base_path = audio_base_path
        self.workdir = Path(tempfile.mkdtemp(prefix="sidequest_"))
        self.channel = Channel(self.workdir / "channel")
        self.sync_pipeline: bool = False
        self._previous_location: str | None = None
        self._combat_exit_summary: str = ""
        self._chase_exit_summary: str = ""
        self._on_render_complete = on_render_complete
        self._scene_cache_dir = scene_cache_dir
        self._enable_tts = enable_tts

        # Write initial game state so agents can read it
        self._sync_state()

        # RAG lore retriever: will be initialized async in start()
        self._lore_retriever: Any = None
        self._lore_store: Any = None

        # Genre-agnostic composer (no genre pack yet)
        from sidequest.genre.config_resolver import ConfigResolver

        self._resolved = ConfigResolver(None).resolve()
        soul_path = Path(__file__).resolve().parent.parent / "SOUL.md"
        self._soul_path = soul_path if soul_path.is_file() else None
        self.composer = GamePromptComposer(
            genre_pack=None,
            soul_path=self._soul_path,
            lore_config=lore_config,
            resolved_config=self._resolved,
        )

        # Pacing tracker: count quiet turns and inject escalation hints
        self.quiet_turn_count: int = 0
        self.pacing_threshold: int = 3

        # Pacing telemetry: track time_to_next_input
        from sidequest.game.tension import PacingTelemetry
        self.pacing_telemetry = PacingTelemetry()

        # Narrator continuity validator: detects drift (dead NPCs, wrong locations)
        from sidequest.agents.narrator_continuity import NarratorStateValidator

        self._continuity_validator = NarratorStateValidator()
        self._continuity_corrections: str = ""

        # Genie wish consequence engine: detects power grabs, applies monkey's paw
        from sidequest.game.consequence import WishConsequenceEngine

        self._wish_engine = WishConsequenceEngine()

        # Action preprocessor: cleans STT transcripts, reframes per viewer
        self._action_preprocessor = ActionPreprocessor()

        # Active trope system: track turn count and pending escalation beats
        self._narrative_log_hwm: int = len(self.state.narrative_log)
        self.turn_count: int = 0
        self._pending_escalation_beats: list[tuple] = []

        # Genre-dependent defaults (overwritten by bind_genre)
        self._theme: GenreTheme | None = None
        self.intent_router = IntentRouter(llm_enabled=False)
        self._routing_config: IntentRoutingConfig | None = None

        # Scenario pack state (whodunit/rat-hunt bottle episodes)
        self._scenario_name = scenario_name
        self._scenario_initializer: ScenarioInitializer | None = None
        self._scenario_pack = None
        self._scenario_assignment = None
        self._placed_evidence: list = []
        self._pacing_runtime = None
        self._depth_tracker = None
        self._npc_prompt_builder = None
        self._npc_action_evaluator = None
        self._npc_beliefs: dict = {}
        self._pending_npc_actions: list = []
        self._scenario_turn_count: int = 0
        self._scene_turns: int = 3           # turns per scene (configurable)
        self._false_accusations: int = 0
        self._scenario_outcome: str = "completed"
        self._belief_snapshots: dict = {}     # before-snapshots for cue deltas
        self._pending_gossip_text: str = ""
        self._pending_belief_cues_text: str = ""

        # PromptBuilder: extracted context assembly
        from sidequest.prompt_builder import PromptBuilder

        self.prompt_builder = PromptBuilder(
            genre_pack=None,  # set by bind_genre()
            state=self.state,
            wish_engine=self._wish_engine,
            lore_retriever=self._lore_retriever,
            npc_prompt_builder=self._npc_prompt_builder,
            intent_router=self.intent_router,
        )

        # No agent sessions until genre is bound
        self.sessions: dict[str, ClaudeAgent] = {}

        # Renderer pipeline: SceneInterpreter starts genre-agnostic
        self.scene_interpreter = SceneInterpreter(
            None, extractor=SubjectExtractor()
        )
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

        # Media pipeline factory (initialized by bind_genre)
        self._media_factory: MediaPipelineFactory | None = None
        # Audio/voice pipelines default to None (initialized by bind_genre via factory)
        self.audio_mixer: AudioMixer | None = None
        self.audio_backend: LibraryBackend | None = None
        self.audio_interpreter: AudioInterpreter | None = None
        self.music_director: MusicDirector | None = None
        self.audio_queue: AudioQueue | None = None
        self.effects_library: EffectsPresetLibrary | None = None
        self._audio_was_configured = False
        self.voice_router: VoiceRouter | None = None
        self.voice_registry: VoicePresetRegistry | None = None
        self._synthesis_stream = None
        self.digest_processor = None

        # Achievement tracker: empty until genre bound
        self.achievement_tracker = AchievementTracker(achievements=[])

        # Playback scheduler: speculative pre-generation during voice windows
        self.playback_scheduler = PlaybackScheduler(
            composer=self.composer,
            state=self.state,
        )

        # Slash commands (genre-independent commands registered here)
        self.slash_command_router = self._init_slash_commands()

        # Session stats: per-turn metrics for /stats command
        self.session_stats = SessionStats()

        # Session-end ceremony event buffer
        self._progression_events: list = []

        # Ability announcements buffer — drained by Discord bot after each turn
        self._ability_announcements: list = []

        # Background task retention: prevent GC of fire-and-forget tasks
        self._bg_tasks: set[asyncio.Task] = set()

        # StateUpdateProcessor: extracted background state processing (58-4)
        from sidequest.state_processor import StateUpdateProcessor

        self.state_processor = StateUpdateProcessor(
            state=self.state,
            genre_pack=None,
            composer=self.composer,
            sessions=self.sessions,
            save_dir=self.save_dir,
            workdir=self.workdir,
            session_stats=self.session_stats,
            achievement_tracker=self.achievement_tracker,
        )

        # Auto-bind genre if provided (backward compatibility)
        if genre_pack is not None:
            self.bind_genre(genre_pack)

    def bind_genre(self, genre_pack: GenrePack) -> None:
        """Bind a genre pack, performing all genre-dependent initialization.

        Can be called after construction to defer genre selection (e.g. lobby),
        or is called automatically when genre_pack is passed to __init__().
        Idempotent for the same pack; reinitializes cleanly for a different pack.
        """
        self.genre_pack = genre_pack
        self.prompt_builder.genre_pack = genre_pack

        # Re-resolve genre config
        from sidequest.genre.config_resolver import ConfigResolver

        self._resolved = ConfigResolver(genre_pack).resolve()

        # Update composer with genre
        self.composer = GamePromptComposer(
            genre_pack=genre_pack,
            soul_path=self._soul_path,
            lore_config=self.lore_config,
            resolved_config=self._resolved,
        )

        # Compose agent prompts and create sessions
        agent_names = ("narrator", "combat", "npc", "world_state", "chase")
        prompts: dict[str, str] = {}
        for name in agent_names:
            prompts[name] = self.composer.compose_system_prompt(name, self.state)
        saved = self.state.agent_sessions
        self.sessions = {
            name: ClaudeAgent(
                name,
                prompt,
                mode=self.mode,
                session_id=saved.get(name),
            )
            for name, prompt in prompts.items()
        }
        self.state.agent_sessions = {
            name: session.session_id for name, session in self.sessions.items()
        }

        # Pacing threshold from genre pack
        self.pacing_threshold = getattr(genre_pack, "pacing_threshold", 3)

        # Log encounter_base_tension
        ebt = genre_pack.rules.encounter_base_tension
        if ebt:
            log.info("Genre encounter_base_tension: %s", ebt)

        # Theme + routing
        self._theme = genre_pack.theme
        self.intent_router = IntentRouter(llm_enabled=True)
        self._routing_config = genre_pack.intent_routing

        # Scene interpreter: wire genre pack
        self.scene_interpreter = SceneInterpreter(
            genre_pack, extractor=SubjectExtractor()
        )

        # Media pipelines via factory (58-5)
        self._media_factory = MediaPipelineFactory(
            genre_pack=genre_pack,
            audio_base_path=self.audio_base_path,
            voice_adapter=self._voice_adapter,
            enable_tts=True,
        )
        self._media_factory.init_audio()
        self._media_factory.init_voice()
        # Backward-compat: copy factory attributes to Orchestrator
        self.audio_mixer = self._media_factory.audio_mixer
        self.audio_backend = self._media_factory.audio_backend
        self.audio_interpreter = self._media_factory.audio_interpreter
        self.music_director = self._media_factory.music_director
        self.audio_queue = self._media_factory.audio_queue
        self.effects_library = self._media_factory.effects_library
        self._audio_was_configured = self._media_factory.audio_was_configured
        self.voice_router = self._media_factory.voice_router
        self.voice_registry = self._media_factory.voice_registry
        self._synthesis_stream = self._media_factory._synthesis_stream
        self.digest_processor = self._media_factory.digest_processor

        # Voice assignment
        if self.state.npc_registry.npcs:
            try:
                from sidequest.voice.assignment import assign_voices

                assign_voices(self.state.npc_registry.npcs)
            except Exception:
                log.warning("FALLBACK: voice assignment failed — NPCs will use default voices")

        # Achievement tracker
        pack_defs = genre_pack.achievements if genre_pack else []
        self.achievement_tracker = AchievementTracker(
            achievements=[Achievement(**d.model_dump()) for d in pack_defs]
        )

        # Rebuild playback scheduler with genre-aware composer
        self.playback_scheduler = PlaybackScheduler(
            composer=self.composer,
            state=self.state,
        )

        # Re-init slash commands (picks up genre-dependent commands like /tone)
        self.slash_command_router = self._init_slash_commands()

        # Rebuild StateUpdateProcessor with genre-aware deps (58-4)
        from sidequest.state_processor import StateUpdateProcessor

        self.state_processor = StateUpdateProcessor(
            state=self.state,
            genre_pack=genre_pack,
            composer=self.composer,
            sessions=self.sessions,
            save_dir=self.save_dir,
            workdir=self.workdir,
            session_stats=self.session_stats,
            achievement_tracker=self.achievement_tracker,
            pacing_runtime=self._pacing_runtime,
            npc_action_evaluator=self._npc_action_evaluator,
            npc_beliefs=self._npc_beliefs,
        )

    def switch_session(self, session_id: str) -> None:
        """Switch to a different saved session, rebinding genre if it changed."""
        old_genre = self.state.genre_slug
        result = self.session_manager.switch_session(session_id)
        self.state = result.state
        self.save_dir = self.session_manager.session_dir

        # Propagate new state to all subsystems
        self.prompt_builder.state = self.state
        self._narrative_log_hwm = len(self.state.narrative_log)
        self._sync_state()

        if result.state.genre_slug != old_genre:
            from sidequest.genre.loader import GenrePackLoader
            new_pack = GenrePackLoader().load(result.state.genre_slug)
            self.bind_genre(new_pack)

    # --- Lobby API (58-8) ---

    def get_available_saves(self) -> list:
        """Return available saves from SessionManager."""
        return self.session_manager.list_saves()

    def get_available_genres(self) -> list[str]:
        """Return installed genre pack slugs from GenrePackLoader."""
        from sidequest.genre.loader import GenrePackLoader
        return GenrePackLoader().list_packs()

    def select_save(self, save_id: str):
        """Load a saved game, bind its genre, return SessionResult."""
        result = self.session_manager.switch_session(save_id)
        self.state = result.state
        self.save_dir = self.session_manager.session_dir

        # Propagate new state to all subsystems
        self.prompt_builder.state = self.state
        self._narrative_log_hwm = len(self.state.narrative_log)
        self._sync_state()

        return result

    def select_genre(self, genre_slug: str) -> None:
        """Validate genre exists, load it, and bind it."""
        from sidequest.genre.loader import GenrePackLoader
        pack = GenrePackLoader().load(genre_slug)
        self.bind_genre(pack)

    def _require_genre(self) -> GenrePack:
        """Guard: raise RuntimeError if no genre pack is bound."""
        if self.genre_pack is None:
            raise RuntimeError("No genre pack bound — call bind_genre() first")
        return self.genre_pack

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
        # TODO(58-7): voice_adapter setter should use factory instead of _init_voice_pipeline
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
            log.warning("FALLBACK: Kokoro TTS unavailable, falling back to Piper: %s", exc)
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
        self._require_genre()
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
                log.warning("DEGRADED: TTS engine warm-up failed: %s", exc)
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
                log.warning("DEGRADED: session-end ceremony failed (non-fatal): %s", exc)

        # Archive scenario session if one was active
        if self._scenario_assignment is not None and self.save_dir is not None:
            try:
                from sidequest.scenario.archiver import SessionArchiver
                cumulative_dir = self.save_dir / "cumulative"
                cumulative_dir.mkdir(parents=True, exist_ok=True)
                archiver = SessionArchiver(cumulative_dir)
                from sidequest.scenario.scoring import ScenarioScorer
                real_clues = [e for e in self._placed_evidence if not e.is_red_herring]
                if self._pacing_runtime is not None:
                    scorer = ScenarioScorer(scene_budget=self._pacing_runtime._config.scene_budget)
                    session_score = scorer.score(
                        scenes_used=self._pacing_runtime.scenes_consumed,
                        false_accusations=self._false_accusations,
                        clues_found=len(real_clues),
                        total_clues=len(self._placed_evidence),
                        outcome=self._scenario_outcome,
                        assignment=self._scenario_assignment,
                    )
                else:
                    session_score = 0
                archiver.archive(
                    assignment=self._scenario_assignment,
                    outcome=self._scenario_outcome,
                    clues_found=real_clues,
                    clues_missed=[],
                    npc_interrogation_counts={},
                    score=session_score,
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
                log.warning("DEGRADED: renderer shutdown failed: %s", exc)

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
        from sidequest.scenario.initializer import ScenarioInitializer

        self._scenario_initializer = ScenarioInitializer(
            genre_pack=self.genre_pack,
            state=self.state,
            scenario_name=self._scenario_name,
            save_dir=self.save_dir,
        )
        await self._scenario_initializer.init()

        # Backward-compat: mirror scenario state onto Orchestrator attributes
        self._scenario_pack = self._scenario_initializer.scenario_pack
        self._scenario_assignment = self._scenario_initializer.scenario_assignment
        self._placed_evidence = self._scenario_initializer.placed_evidence
        self._pacing_runtime = self._scenario_initializer.pacing_runtime
        self._depth_tracker = self._scenario_initializer.depth_tracker
        self._npc_prompt_builder = self._scenario_initializer.npc_prompt_builder
        self._npc_action_evaluator = self._scenario_initializer.npc_action_evaluator
        self._npc_beliefs = self._scenario_initializer.npc_beliefs

    def _route(self, player_input: str) -> IntentRoute:
        """Classify player input via IntentRouter and apply genre config."""
        try:
            route = self.intent_router.classify(player_input, self.state)
        except Exception as exc:
            log.warning(
                "FALLBACK: intent classification failed, routing to narrator: %s", exc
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
        """Backward-compat shim — delegates to PromptBuilder._build_pacing_hint."""
        self._sync_prompt_builder_state()
        return self.prompt_builder._build_pacing_hint()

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
        """Resolve the active character index from player_id.

        NOTE: Duplicated in PromptBuilder._resolve_active_character_index (58-3).
        Both must stay in sync until callers outside context-building are migrated.
        """
        if player_id is not None and self.state.characters:
            for i, c in enumerate(self.state.characters):
                if getattr(c, "player_name", None) == player_id:
                    return i
        return 0

    def _resolve_character_name(self, player_id: str | None) -> str:
        """Resolve the character name for a player_id, or empty string if unknown."""
        if player_id is not None and self.state.characters:
            for c in self.state.characters:
                if getattr(c, "player_name", None) == player_id:
                    return c.name
        # Fallback: use first character's name if only one exists
        if self.state.characters:
            return self.state.characters[0].name
        return ""

    def _sync_prompt_builder_state(self) -> None:
        """Sync mutable orchestrator state into the prompt builder before use."""
        pb = self.prompt_builder
        pb.genre_pack = self.genre_pack
        pb.state = self.state
        pb.lore_retriever = self._lore_retriever
        pb.intent_router = self.intent_router
        pb.npc_prompt_builder = self._npc_prompt_builder
        pb.wish_engine = self._wish_engine
        pb.continuity_corrections = self._continuity_corrections
        pb.quiet_turn_count = self.quiet_turn_count
        pb.pacing_threshold = self.pacing_threshold
        pb.pending_escalation_beats = self._pending_escalation_beats
        pb.scenario_pack = self._scenario_pack
        pb.scenario_assignment = self._scenario_assignment
        pb.pacing_runtime = self._pacing_runtime
        pb.placed_evidence = self._placed_evidence
        if self.save_dir is not None:
            pb.cumulative_dir = self.save_dir / "cumulative"

    async def _build_agent_context(
        self, agent_name: str, player_input: str, player_id: str | None = None,
    ) -> str:
        """Build role-specific context for the given agent.

        Delegates to self.prompt_builder.build_context(). Kept as a backward-
        compatibility shim during the extraction transition (Story 58-3).
        """
        self._sync_prompt_builder_state()
        result = await self.prompt_builder.build_context(agent_name, player_input, player_id)
        # Sync back mutable state that build_context may have modified
        self._continuity_corrections = self.prompt_builder.continuity_corrections
        return result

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
        self._require_genre()
        try:
            # Sanitize player input at entry — all downstream uses get clean text
            player_input = _sanitize_player_input(player_input)

            # Pacing telemetry: record time since last response
            self.pacing_telemetry.mark_input_received()

            # Snapshot NPC beliefs before processing (for belief shift cues)
            if self._scenario_assignment is not None and self._npc_beliefs:
                self._belief_snapshots = {
                    nid: bs.model_copy(deep=True) for nid, bs in self._npc_beliefs.items()
                }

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

            # Clean STT transcript and reframe per viewer (graceful fallback on failure)
            char_name = self._resolve_character_name(player_id)
            if char_name and not player_input.strip().startswith("/"):
                preprocessed = self._action_preprocessor.preprocess(player_input, char_name)
                player_input = preprocessed.intent
                log.info("PREPROCESS: %r → %r", preprocessed.intent[:80], player_input[:80])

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
            context = await self._build_agent_context(agent_name, player_input, player_id)
            if self._scenario_pack is not None:
                context = self._inject_scenario_context(agent_name, context)
            # Inject pending NPC autonomous actions into narrator context
            if agent_name == "narrator" and self._pending_npc_actions:
                from sidequest.scenario.npc_actions import format_npc_actions_for_narrator
                npc_action_text = format_npc_actions_for_narrator(self._pending_npc_actions)
                if npc_action_text:
                    context += "\n\n" + npc_action_text
                self._pending_npc_actions = []
            # Inject aside routing for scenario hidden-role play
            if self._scenario_assignment is not None:
                aside_text = self._extract_aside(player_input)
                if aside_text:
                    from sidequest.scenario.context import build_aside_context
                    context += "\n\n" + build_aside_context(aside_text, self._scenario_assignment)

            if agent_name == "narrator":
                # Inject pending belief shift cues
                if self._pending_belief_cues_text:
                    context += "\n\n" + self._pending_belief_cues_text
                    self._pending_belief_cues_text = ""
                # Inject pending gossip text
                if self._pending_gossip_text:
                    context += "\n\n" + self._pending_gossip_text
                    self._pending_gossip_text = ""
                context += "\n\n[BREVITY: Respond in 3-5 sentences max. Keep it punchy. One vivid detail, not three.]"
                # Inject combat summary if combat just ended
                if self._combat_exit_summary:
                    context += f"\n\n[COMBAT ENDED]\n{self._combat_exit_summary}"
                    self._combat_exit_summary = ""
                # Inject chase summary if chase just ended
                if self._chase_exit_summary:
                    context += f"\n\n[CHASE ENDED]\n{self._chase_exit_summary}"
                    self._chase_exit_summary = ""
            response = await session.send(context)

            # Extract and apply CombatPatch from combat agent response
            if agent_name == "combat":
                response = self._extract_and_apply_combat_patch(response)

            # Extract and apply ChasePatch from chase agent response
            if agent_name == "chase":
                response = self._extract_and_apply_chase_patch(response)

            # Fire pipelines — state update FIRST so render sees fresh state
            if self.sync_pipeline:
                try:
                    await self._bg_state_update(player_input, response)
                except Exception:
                    log.exception("DEGRADED: background state update failed")
                try:
                    await self._bg_render(response)
                except Exception:
                    log.exception("DEGRADED: background render pipeline failed")
                try:
                    await self._bg_audio(response)
                except Exception:
                    log.exception("DEGRADED: background audio pipeline failed")
                try:
                    await self._bg_voice(response)
                except Exception:
                    log.exception("DEGRADED: background voice pipeline failed")
                try:
                    await self._bg_document(response)
                except Exception:
                    log.exception("DEGRADED: background document render failed")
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

            # Compute belief shift cues for next narrator turn
            if self._scenario_assignment is not None and self._npc_beliefs:
                try:
                    from sidequest.scenario.belief_shift_cues import (
                        compute_behavioral_delta, BeliefShiftCueGenerator,
                        format_belief_shift_cues_for_narrator,
                    )
                    cues = []
                    gen = BeliefShiftCueGenerator()
                    for npc_id, after in self._npc_beliefs.items():
                        before = self._belief_snapshots.get(npc_id)
                        delta = compute_behavioral_delta(npc_id, before, after)
                        if delta.magnitude > 0:
                            cues.extend(gen.generate(delta))
                    self._pending_belief_cues_text = format_belief_shift_cues_for_narrator(cues)
                except Exception as exc:
                    log.warning("SCENARIO: belief shift cue computation failed (non-fatal): %s", exc)

            # Scene boundary hook — advance scene and propagate gossip
            self._maybe_advance_scene()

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

        # Clean STT transcript and reframe per viewer (graceful fallback on failure)
        char_name = self._resolve_character_name(player_id)
        if char_name and not player_input.strip().startswith("/"):
            preprocessed = self._action_preprocessor.preprocess(player_input, char_name)
            player_input = preprocessed.intent
            log.info("PREPROCESS: %r → %r", preprocessed.intent[:80], player_input[:80])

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
        context = await self._build_agent_context(agent_name, player_input, player_id)
        if agent_name == "narrator":
            context += "\n\n[BREVITY: Respond in 3-5 sentences max. Keep it punchy. One vivid detail, not three.]"
            if self._combat_exit_summary:
                context += f"\n\n[COMBAT ENDED]\n{self._combat_exit_summary}"
                self._combat_exit_summary = ""
            if self._chase_exit_summary:
                context += f"\n\n[CHASE ENDED]\n{self._chase_exit_summary}"
                self._chase_exit_summary = ""
        log.info("[STREAM] context built (%.0fms, %d chars)", (_time.monotonic() - t2) * 1000, len(context))

        # Stream chunks from the agent, buffering the full response
        log.info("[STREAM] calling claude -p for %s...", agent_name)
        t3 = _time.monotonic()
        full_parts: list[str] = []
        chunk_count = 0
        is_combat = agent_name == "combat"
        is_chase = agent_name == "chase"
        async for chunk in session.send_streaming(context):
            full_parts.append(chunk)
            chunk_count += 1
            if chunk_count == 1:
                log.info("[STREAM] first chunk received (%.1fs)", _time.monotonic() - t3)
            # Buffer combat/chase agent chunks — don't yield until we strip JSON patch
            if not is_combat and not is_chase:
                yield chunk

        response = "".join(full_parts)
        log.info("[STREAM] streaming complete: %d chunks, %d chars (%.1fs total)", chunk_count, len(response), _time.monotonic() - t3)

        # Extract combat patch and yield clean narrative (without JSON block)
        if is_combat:
            response = self._extract_and_apply_combat_patch(response)
            yield response

        # Extract chase patch and yield clean narrative (without JSON block)
        if is_chase:
            response = self._extract_and_apply_chase_patch(response)
            yield response

        # Continuity check: detect narrator drift for correction on next turn
        if agent_name == "narrator":
            try:
                t4 = _time.monotonic()
                result = self._continuity_validator.validate(response, self.state)
                self._continuity_corrections = result.format_corrections()
                log.info("[STREAM] continuity check (%.0fms)", (_time.monotonic() - t4) * 1000)
            except Exception:
                log.warning("SKIP: continuity validation failed")

        # Fire background pipelines with the complete response
        log.info("[STREAM] firing background pipelines...")
        if self.sync_pipeline:
            try:
                await self._bg_state_update(player_input, response)
            except Exception:
                log.exception("DEGRADED: background state update failed")
            try:
                await self._bg_render(response)
            except Exception:
                log.exception("DEGRADED: background render pipeline failed")
            try:
                await self._bg_audio(response)
            except Exception:
                log.exception("DEGRADED: background audio pipeline failed")
            try:
                await self._bg_voice(response)
            except Exception:
                log.exception("DEGRADED: background voice pipeline failed")
            try:
                await self._bg_document(response)
            except Exception:
                log.exception("DEGRADED: background document render failed")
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
        """Inject scenario-specific context into agent prompts.

        Delegates to self.prompt_builder.inject_scenario_context(). Kept as a
        backward-compatibility shim during the extraction transition (Story 58-3).
        """
        self._sync_prompt_builder_state()
        return self.prompt_builder.inject_scenario_context(agent_name, context)

    def _npc_locations(self) -> dict[str, str]:
        """Read NPC locations from the NPC registry."""
        result: dict[str, str] = {}
        if self.state and self.state.npc_registry and self.state.npc_registry.npcs:
            for npc in self.state.npc_registry.npcs:
                if npc.location:
                    result[npc.name] = npc.location
        return result

    def _maybe_advance_scene(self) -> None:
        """Advance scene boundary and run gossip propagation when due.

        Called at end of handle_player_input() when a scenario is active.
        Fires every self._scene_turns turns.
        """
        if self._scenario_assignment is None:
            return

        self._scenario_turn_count += 1
        if self._scenario_turn_count % self._scene_turns != 0:
            return

        # Advance the pacing clock
        if self._pacing_runtime is not None:
            try:
                pressure_events = self._pacing_runtime.advance_scene()
                if pressure_events:
                    log.info("SCENARIO: scene advanced — %d pressure events", len(pressure_events))
            except Exception as exc:
                log.warning("SCENARIO: scene advance failed (non-fatal): %s", exc)

        # Run gossip propagation between colocated NPCs
        if self._npc_beliefs:
            try:
                from sidequest.scenario.gossip import GossipEngine

                locations = self._npc_locations()
                scene_num = self._pacing_runtime.scenes_consumed if self._pacing_runtime else 0
                gossip_result = GossipEngine().propagate(
                    self._npc_beliefs, locations, scene_num,
                )
                gossip_text = gossip_result.format_for_narrator()
                if gossip_text:
                    self._pending_gossip_text = gossip_text
                    log.info("SCENARIO: gossip propagated — %d exchanges", gossip_result.total_exchanges)
            except Exception as exc:
                log.warning("SCENARIO: gossip propagation failed (non-fatal): %s", exc)

    def _extract_aside(self, player_input: str) -> str | None:
        """Extract aside text from player input, if present.

        Recognizes `/aside <text>` and `(aside: <text>)` patterns.
        Returns None if no aside is detected.
        """
        stripped = player_input.strip()
        if stripped.lower().startswith("/aside "):
            return stripped[7:].strip()
        m = re.match(r"\(aside:\s*(.*?)\)\s*$", stripped, re.IGNORECASE | re.DOTALL)
        if m:
            return m.group(1).strip()
        return None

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

            # Track outcome and false accusations for scoring
            from sidequest.scenario.accusation import Verdict
            if result.verdict == Verdict.CORRECT:
                self._scenario_outcome = "solved"
            else:
                self._false_accusations += 1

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
            log.warning("DEGRADED: render queue submission failed: %s", exc)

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
            log.warning("DEGRADED: document rendering failed: %s", exc)
            return None

    async def rewrite_for_players(
        self, narration: str, characters: list | None = None
    ) -> dict[str, str]:
        """Rewrite narration per-player based on perception modifiers."""
        from sidequest.agents.perception_rewriter import PerceptionRewriter

        chars = characters or self.state.characters
        rewriter = PerceptionRewriter()
        if self._scenario_assignment is not None:
            return await rewriter.rewrite_for_players_scenario(
                narration, chars, self.state, self._scenario_assignment,
            )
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
                    log.warning("FALLBACK: MusicDirector interpretation failed, trying AudioInterpreter: %s", exc)
            if not audio_cues and self.audio_interpreter is not None:
                try:
                    audio_cues = self.audio_interpreter.interpret(
                        response,
                        self.genre_pack.audio,
                    )
                    log.info("AudioInterpreter fallback cues: %d", len(audio_cues))
                except Exception as exc:
                    log.warning("DEGRADED: AudioInterpreter fallback also failed: %s", exc)
            for cue in audio_cues:
                await self.audio_queue.enqueue(cue)
        except Exception as exc:
            log.warning("DEGRADED: audio pipeline failed: %s", exc)

    async def _bg_voice(self, response: str) -> None:
        """Background: TTS pipeline via _process_voice_narration."""
        try:
            await self._process_voice_narration(response)
        except Exception as exc:
            log.warning("DEGRADED: voice pipeline failed: %s", exc)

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
            log.warning("DEGRADED: document rendering failed: %s", exc)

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
        """Background: world_state agent update, sync, auto-save, passive trope tick.

        Delegates to StateUpdateProcessor (58-4 extraction). Kept as backward-compat shim.
        """
        await self.state_processor.process_turn(player_input, response)
        # Sync processor state back to Orchestrator for backward compat
        self.turn_count = self.state_processor.turn_count
        self._pending_escalation_beats = self.state_processor._pending_escalation_beats
        self._pending_npc_actions = self.state_processor._pending_npc_actions
        self._progression_events = self.state_processor.progression_events
        self._ability_announcements = self.state_processor._ability_announcements
        self.audio_snapshot()

    async def _process_voice_narration(self, narration: str) -> None:
        """Route narration text through TTS pipeline to voice adapter."""
        if not narration or not narration.strip():
            log.warning("SKIP: TTS — empty narration")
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
                log.warning("SKIP: TTS voice router produced 0 pairs for %d char text", len(tts_text))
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
                log.warning("SKIP: TTS synthesis produced 0 audio segments from %d text pairs", len(pairs))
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
            log.warning("DEGRADED: voice narration failed: %s", exc)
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

    def _extract_and_apply_combat_patch(self, response: str) -> str:
        """Extract JSON combat patch from combat agent response, apply it, return clean narrative."""
        import re as _re

        # Find ```json ... ``` block in response
        match = _re.search(r"```json\s*\n?(.*?)\n?\s*```", response, _re.DOTALL)
        if not match:
            log.warning("SKIP: combat agent response has no JSON combat patch")
            return response

        json_str = match.group(1).strip()
        narrative = response[:match.start()].strip()

        try:
            self._apply_combat_update(json_str)
            log.info("COMBAT: applied combat patch from agent response")

            # Check if combat just ended
            if not self.state.combat.in_combat:
                import json as _json
                try:
                    patch_data = _json.loads(json_str)
                    summary = patch_data.get("summary", "")
                except _json.JSONDecodeError:
                    summary = ""
                # Build exit summary for narrator
                char_status = "; ".join(
                    f"{c.name} {c.hp}/{c.max_hp} HP"
                    for c in self.state.characters
                )
                self._combat_exit_summary = (
                    f"Combat has ended. {summary} "
                    f"Party status: {char_status}."
                ).strip()
                log.info("COMBAT: exiting combat — %s", self._combat_exit_summary)
        except Exception as exc:
            log.warning("DEGRADED: combat patch extraction failed: %s", exc)

        return narrative

    def _apply_combat_update(self, raw_update: str) -> None:
        """Validate and apply a combat-specific patch, then notify UI."""
        from sidequest.agents.combat import validate_combat_patch

        try:
            patch = validate_combat_patch(raw_update)
            self.state.apply_combat_patch(patch)
            if self.renderer and hasattr(self.renderer, "update_combat_ui"):
                self.renderer.update_combat_ui()
        except Exception as exc:
            log.warning("DEGRADED: failed to apply combat update: %s", exc)

    def _extract_and_apply_chase_patch(self, response: str) -> str:
        """Extract JSON chase patch from chase agent response, apply it, return clean narrative."""
        import re as _re

        match = _re.search(r"```json\s*\n?(.*?)\n?\s*```", response, _re.DOTALL)
        if not match:
            log.warning("SKIP: chase agent response has no JSON chase patch")
            return response

        json_str = match.group(1).strip()
        narrative = response[:match.start()].strip()

        try:
            self._apply_chase_update(json_str)
            log.info("CHASE: applied chase patch from agent response")

            if not self.state.chase.in_chase:
                import json as _json
                try:
                    patch_data = _json.loads(json_str)
                    summary = patch_data.get("summary", "")
                except _json.JSONDecodeError:
                    summary = ""
                char_status = "; ".join(
                    f"{c.name} {c.hp}/{c.max_hp} HP"
                    for c in self.state.characters
                )
                self._chase_exit_summary = (
                    f"Chase has ended. {summary} "
                    f"Party status: {char_status}."
                ).strip()
                log.info("CHASE: exiting chase — %s", self._chase_exit_summary)
        except Exception as exc:
            log.warning("DEGRADED: chase patch extraction failed: %s", exc)

        return narrative

    def _apply_chase_update(self, raw_update: str) -> None:
        """Validate and apply a chase-specific patch."""
        from sidequest.game.chase import validate_chase_patch

        try:
            patch = validate_chase_patch(raw_update)
            self.state.apply_chase_patch(patch)
        except Exception as exc:
            log.warning("DEGRADED: failed to apply chase update: %s", exc)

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
                "DEGRADED: failed to apply state update: %s | raw output: %.500s",
                exc,
                raw_update,
            )
            return False

