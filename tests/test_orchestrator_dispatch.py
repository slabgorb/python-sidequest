"""Integration tests for Orchestrator service dispatch chain.

Story 58-9: WIRING — Slim orchestrator dispatches through extracted services.
Verifies all integration points work end-to-end after Epic 58 decomposition.

AC mapping:
  AC1: Orchestrator constructor is genre-agnostic
  AC2: Extracted services initialize lazily
  AC3: Session manager loads saved games and restores state
  AC4: Genre pack swap works (unload old, load new, reinitialize)
  AC5: PromptBuilder builds context without duplicating orchestrator logic
  AC6: StateUpdateProcessor handles background state updates
  AC7: MediaPipelineFactory lazy-initializes pipelines
  AC8: ScenarioInitializer lazy-initializes scenario packs
  AC9: All existing tests pass (no regressions)
  AC10: Integration tests verify orchestrator → service dispatch chain
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_state(
    genre_slug: str = "low_fantasy",
    world_slug: str = "default",
    location: str = "The Tavern",
) -> GameState:
    """Create a minimal GameState for testing."""
    return GameState(
        genre_slug=genre_slug,
        world_slug=world_slug,
        location=location,
    )


def _seed_save(saves_root: Path, genre_slug: str, world_slug: str, location: str) -> Path:
    """Create a valid save directory with state.json and narrative_log.jsonl."""
    from sidequest.game.persistence import NarrativeLog

    save_dir = saves_root / genre_slug / world_slug
    save_dir.mkdir(parents=True, exist_ok=True)
    state = _make_state(genre_slug=genre_slug, world_slug=world_slug, location=location)
    state.last_saved_at = datetime.now(tz=timezone.utc)
    (save_dir / "state.json").write_text(state.model_dump_json(indent=2))
    log = NarrativeLog(save_dir / "narrative_log.jsonl")
    log.append({"description": f"Arrived at {location}"})
    return save_dir


# ===========================================================================
# AC1: Orchestrator constructor is genre-agnostic
# ===========================================================================


class TestGenreAgnosticStartup:
    """AC1: Orchestrator starts without a genre pack."""

    def test_orchestrator_starts_without_genre_pack(self) -> None:
        """Orchestrator must construct successfully with no genre_pack argument."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert orch.genre_pack is None

    def test_genre_pack_none_at_startup(self) -> None:
        """genre_pack attribute must be None before bind_genre is called."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert orch.genre_pack is None
        assert orch.sessions == {}

    def test_require_genre_raises_before_bind(self) -> None:
        """_require_genre() must raise RuntimeError when no genre is bound."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        with pytest.raises(RuntimeError, match="No genre pack bound"):
            orch._require_genre()


# ===========================================================================
# AC2: Extracted services initialize lazily
# ===========================================================================


class TestLazyServiceInitialization:
    """AC2: Services initialize lazily — not at construction, but at bind_genre."""

    def test_prompt_builder_exists_before_genre(self) -> None:
        """PromptBuilder must exist at construction but with genre_pack=None."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert orch.prompt_builder is not None
        assert orch.prompt_builder.genre_pack is None

    def test_state_processor_exists_before_genre(self) -> None:
        """StateUpdateProcessor must exist at construction but with genre_pack=None."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert orch.state_processor is not None

    def test_media_factory_none_before_genre(self) -> None:
        """MediaPipelineFactory must be None before genre binding."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert orch._media_factory is None

    def test_scenario_initializer_none_before_genre(self) -> None:
        """ScenarioInitializer must be None before genre binding."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert orch._scenario_initializer is None

    def test_no_agent_sessions_before_genre(self) -> None:
        """Agent sessions (ClaudeAgent) must be empty before genre binding."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert orch.sessions == {}


# ===========================================================================
# AC3: Session manager loads saved games and restores state
# ===========================================================================


class TestSessionManagerIntegration:
    """AC3: SessionManager integration with Orchestrator."""

    def test_session_manager_attached_to_orchestrator(self) -> None:
        """Orchestrator must have a session_manager attribute."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert hasattr(orch, "session_manager")
        assert orch.session_manager is not None

    def test_session_manager_saves_root_from_save_dir(self, tmp_path: Path) -> None:
        """When save_dir is provided, session_manager.saves_root must be its parent."""
        from sidequest.orchestrator import Orchestrator

        save_dir = tmp_path / "saves" / "low_fantasy" / "default"
        save_dir.mkdir(parents=True)
        state = _make_state()
        orch = Orchestrator(game_state=state, save_dir=save_dir)

        assert orch.session_manager.saves_root == save_dir.parent

    def test_switch_session_loads_state(self, tmp_path: Path) -> None:
        """switch_session must load state from the target save."""
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a", "The Tavern")
        _seed_save(saves_root, "low_fantasy", "campaign_b", "The Castle")

        state = _make_state(location="The Tavern")
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "campaign_a")
        orch.session_manager.saves_root = saves_root

        orch.switch_session("low_fantasy/campaign_b")

        assert orch.state.location == "The Castle"


# ===========================================================================
# AC4: Genre pack swap works
# ===========================================================================


class TestGenrePackSwap:
    """AC4: Genre pack swap reinitializes all genre-dependent services."""

    def test_bind_genre_sets_genre_pack(self) -> None:
        """bind_genre must set the genre_pack attribute."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.genre.loader import GenrePackLoader

        state = _make_state()
        orch = Orchestrator(game_state=state)

        pack = GenrePackLoader().load("low_fantasy")
        orch.bind_genre(pack)

        assert orch.genre_pack is pack

    def test_bind_genre_creates_agent_sessions(self) -> None:
        """bind_genre must create ClaudeAgent sessions for all agent roles."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.genre.loader import GenrePackLoader

        state = _make_state()
        orch = Orchestrator(game_state=state)

        pack = GenrePackLoader().load("low_fantasy")
        orch.bind_genre(pack)

        expected_agents = {"narrator", "combat", "npc", "world_state"}
        assert set(orch.sessions.keys()) == expected_agents

    def test_bind_genre_initializes_media_factory(self) -> None:
        """bind_genre must create a MediaPipelineFactory."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.genre.loader import GenrePackLoader

        state = _make_state()
        orch = Orchestrator(game_state=state, enable_tts=False)

        pack = GenrePackLoader().load("low_fantasy")
        orch.bind_genre(pack)

        assert orch._media_factory is not None

    def test_bind_genre_updates_prompt_builder(self) -> None:
        """bind_genre must update PromptBuilder's genre_pack reference."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.genre.loader import GenrePackLoader

        state = _make_state()
        orch = Orchestrator(game_state=state)

        pack = GenrePackLoader().load("low_fantasy")
        orch.bind_genre(pack)

        assert orch.prompt_builder.genre_pack is pack

    def test_bind_genre_rebuilds_state_processor(self) -> None:
        """bind_genre must rebuild StateUpdateProcessor with genre-aware deps."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.genre.loader import GenrePackLoader

        state = _make_state()
        orch = Orchestrator(game_state=state)
        old_processor = orch.state_processor

        pack = GenrePackLoader().load("low_fantasy")
        orch.bind_genre(pack)

        # StateUpdateProcessor is rebuilt — new instance
        assert orch.state_processor is not old_processor

    def test_rebind_genre_reinitializes_cleanly(self) -> None:
        """Calling bind_genre a second time must cleanly reinitialize."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.genre.loader import GenrePackLoader

        state = _make_state()
        orch = Orchestrator(game_state=state, enable_tts=False)

        pack = GenrePackLoader().load("low_fantasy")
        orch.bind_genre(pack)
        first_sessions = orch.sessions

        # Rebind the same pack — should reinitialize
        orch.bind_genre(pack)
        assert orch.sessions is not first_sessions
        assert set(orch.sessions.keys()) == {"narrator", "combat", "npc", "world_state"}


# ===========================================================================
# AC5: PromptBuilder builds context without duplicating logic
# ===========================================================================


class TestPromptBuilderDispatch:
    """AC5: Orchestrator delegates to PromptBuilder for context assembly."""

    def test_prompt_builder_is_separate_object(self) -> None:
        """PromptBuilder must be a separate class, not inline in Orchestrator."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.prompt_builder import PromptBuilder

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert isinstance(orch.prompt_builder, PromptBuilder)

    def test_prompt_builder_shares_state_reference(self) -> None:
        """PromptBuilder.state must reference the same GameState as Orchestrator."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert orch.prompt_builder.state is orch.state


# ===========================================================================
# AC6: StateUpdateProcessor handles background state updates
# ===========================================================================


class TestStateProcessorDispatch:
    """AC6: Orchestrator delegates background state updates to StateUpdateProcessor."""

    def test_state_processor_is_separate_object(self) -> None:
        """StateUpdateProcessor must be a separate class."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.state_processor import StateUpdateProcessor

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert isinstance(orch.state_processor, StateUpdateProcessor)

    def test_state_processor_shares_state_reference(self) -> None:
        """StateUpdateProcessor.state must reference the same GameState."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert orch.state_processor.state is orch.state

    def test_state_processor_has_auto_save(self) -> None:
        """StateUpdateProcessor must have _auto_save method for persistence."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert hasattr(orch.state_processor, "_auto_save")


# ===========================================================================
# AC7: MediaPipelineFactory lazy-initializes pipelines
# ===========================================================================


class TestMediaFactoryDispatch:
    """AC7: MediaPipelineFactory is lazy — None until genre bound."""

    def test_media_factory_none_before_bind(self) -> None:
        """_media_factory must be None before bind_genre."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert orch._media_factory is None
        assert orch.audio_mixer is None

    def test_media_factory_created_after_bind(self) -> None:
        """_media_factory must be initialized after bind_genre."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.genre.loader import GenrePackLoader
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        state = _make_state()
        orch = Orchestrator(game_state=state, enable_tts=False)

        pack = GenrePackLoader().load("low_fantasy")
        orch.bind_genre(pack)

        assert isinstance(orch._media_factory, MediaPipelineFactory)


# ===========================================================================
# AC8: ScenarioInitializer lazy-initializes scenario packs
# ===========================================================================


class TestScenarioInitializerDispatch:
    """AC8: ScenarioInitializer is lazy — None until needed."""

    def test_scenario_initializer_none_without_scenario(self) -> None:
        """Without scenario_name, _scenario_initializer must remain None."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert orch._scenario_initializer is None
        assert orch._scenario_pack is None


# ===========================================================================
# AC10: Integration — full dispatch chain verification
# ===========================================================================


class TestFullDispatchChain:
    """AC10: End-to-end integration test for the orchestrator dispatch chain."""

    def test_constructor_to_bind_genre_to_sessions(self) -> None:
        """Full chain: construct → bind_genre → verify all services initialized."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.genre.loader import GenrePackLoader
        from sidequest.prompt_builder import PromptBuilder
        from sidequest.state_processor import StateUpdateProcessor
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        state = _make_state()
        orch = Orchestrator(game_state=state, enable_tts=False)

        # Pre-bind: genre-agnostic state
        assert orch.genre_pack is None
        assert orch.sessions == {}
        assert orch._media_factory is None

        # Bind genre
        pack = GenrePackLoader().load("low_fantasy")
        orch.bind_genre(pack)

        # Post-bind: all services initialized
        assert orch.genre_pack is pack
        assert isinstance(orch.prompt_builder, PromptBuilder)
        assert orch.prompt_builder.genre_pack is pack
        assert isinstance(orch.state_processor, StateUpdateProcessor)
        assert isinstance(orch._media_factory, MediaPipelineFactory)
        assert len(orch.sessions) == 4
        assert orch.composer is not None

    def test_auto_save_delegates_to_state(self, tmp_path: Path) -> None:
        """_auto_save must persist state to save_dir."""
        from sidequest.orchestrator import Orchestrator

        save_dir = tmp_path / "save"
        save_dir.mkdir()
        state = _make_state(location="The Dungeon")
        orch = Orchestrator(game_state=state, save_dir=save_dir)

        orch._auto_save()

        state_file = save_dir / "state.json"
        assert state_file.exists()
        data = json.loads(state_file.read_text())
        assert data["location"] == "The Dungeon"

    def test_sync_state_writes_to_workdir(self) -> None:
        """_sync_state must write game state to workdir for agent coordination."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state(location="The Market")
        orch = Orchestrator(game_state=state)

        # _sync_state is called during construction, verify the file exists
        state_file = orch.workdir / "game_state.json"
        assert state_file.exists()
        data = json.loads(state_file.read_text())
        assert data["location"] == "The Market"
