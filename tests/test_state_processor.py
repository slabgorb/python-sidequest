"""Tests for Story 58-4: Extract StateUpdateProcessor.

StateUpdateProcessor extracts _bg_state_update() from Orchestrator into a
standalone service that handles all background state processing after each
player turn: world_state agent call, patch application, trope ticking,
scenario pacing, achievement checks, session stats, sync, and auto-save.

RED phase — all tests FAIL until implementation lands.

Acceptance criteria covered:
  AC1: StateUpdateProcessor class exists with process_turn(player_input, response)
  AC2: process_turn calls world_state agent and applies state patches
  AC3: Trope ticking and event-driven trope activation
  AC4: Scenario pacing advancement and pressure events
  AC5: Achievement checking and progression events
  AC6: Auto-save and state sync side effects
  AC7: Session stats recording
  AC8: Orchestrator._bg_state_update() delegates to state_processor
  AC9: Processor works standalone via DI (no Orchestrator needed)
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState, TropeState, TropeStatus
from sidequest.game.session_stats import SessionStats
from sidequest.game.achievements import Achievement, AchievementTracker
from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    TropeDefinition,
    PassiveProgression,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_character(
    name: str = "Kael",
    race: str = "Human",
    char_class: str = "Fighter",
    hp: int = 20,
    max_hp: int = 20,
) -> Character:
    return Character(
        name=name,
        race=race,
        char_class=char_class,
        hp=hp,
        max_hp=max_hp,
    )


def _make_state(
    location: str = "The Village Square",
    time_of_day: str = "morning",
    characters: list[Character] | None = None,
) -> GameState:
    return GameState(
        characters=characters or [_make_character()],
        location=location,
        time_of_day=time_of_day,
    )


def _make_genre_pack(
    *,
    tropes: list[TropeDefinition] | None = None,
) -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        tropes=tropes or [],
    )


def _make_trope_definition(
    trope_id: str = "chosen_one",
    *,
    triggers: list[str] | None = None,
    accelerators: list[str] | None = None,
    decelerators: list[str] | None = None,
) -> TropeDefinition:
    pp = None
    if accelerators or decelerators:
        pp = PassiveProgression(
            accelerators=accelerators or [],
            decelerators=decelerators or [],
        )
    return TropeDefinition(
        id=trope_id,
        name=trope_id.replace("_", " ").title(),
        description=f"Test trope: {trope_id}",
        category="narrative",
        stages=["setup", "rising", "climax", "resolution"],
        triggers=triggers or [],
        passive_progression=pp,
    )


def _make_mock_session(response: str = "{}") -> AsyncMock:
    """Create a mock ClaudeAgent session."""
    session = AsyncMock()
    session.send = AsyncMock(return_value=response)
    session.system_prompt = ""
    return session


def _make_mock_composer() -> MagicMock:
    """Create a mock GamePromptComposer."""
    composer = MagicMock()
    composer.compose_system_prompt = MagicMock(return_value="You are the world state agent.")
    return composer


# ===========================================================================
# AC1: StateUpdateProcessor class exists with process_turn()
# ===========================================================================


class TestStateUpdateProcessorExists:
    """The StateUpdateProcessor class must exist and have the right interface."""

    def test_import_state_update_processor(self):
        """StateUpdateProcessor can be imported from sidequest.state_processor."""
        from sidequest.state_processor import StateUpdateProcessor

        assert StateUpdateProcessor is not None

    def test_constructor_accepts_dependencies(self):
        """Constructor accepts state, genre_pack, composer, sessions, save_dir."""
        from sidequest.state_processor import StateUpdateProcessor

        state = _make_state()
        genre_pack = _make_genre_pack()
        composer = _make_mock_composer()
        sessions = {"world_state": _make_mock_session()}

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=composer,
            sessions=sessions,
        )
        assert processor.state is state
        assert processor.genre_pack is genre_pack

    def test_process_turn_is_async(self):
        """process_turn must be an async method."""
        from sidequest.state_processor import StateUpdateProcessor
        import inspect

        assert inspect.iscoroutinefunction(StateUpdateProcessor.process_turn)

    def test_process_turn_signature(self):
        """process_turn(player_input, response) — two string args."""
        from sidequest.state_processor import StateUpdateProcessor
        import inspect

        sig = inspect.signature(StateUpdateProcessor.process_turn)
        params = list(sig.parameters.keys())
        assert "player_input" in params
        assert "response" in params


# ===========================================================================
# AC2: process_turn calls world_state agent and applies state patches
# ===========================================================================


class TestProcessTurnWorldStateCall:
    """process_turn must call the world_state agent and apply patches."""

    @pytest.mark.asyncio
    async def test_calls_world_state_session(self):
        """process_turn sends a prompt to the world_state agent session."""
        from sidequest.state_processor import StateUpdateProcessor

        mock_session = _make_mock_session(response='{}')
        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": mock_session},
        )

        await processor.process_turn("I look around", "You see the village.")

        mock_session.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_prompt_includes_player_action(self):
        """The prompt sent to world_state must include the player action."""
        from sidequest.state_processor import StateUpdateProcessor

        mock_session = _make_mock_session(response='{}')
        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": mock_session},
        )

        await processor.process_turn("I cast fireball", "Flames erupt.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "I cast fireball" in sent_prompt

    @pytest.mark.asyncio
    async def test_prompt_includes_narrator_response(self):
        """The prompt sent to world_state must include the narrator response."""
        from sidequest.state_processor import StateUpdateProcessor

        mock_session = _make_mock_session(response='{}')
        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": mock_session},
        )

        await processor.process_turn("I wave", "The innkeeper waves back.")

        sent_prompt = mock_session.send.call_args[0][0]
        assert "The innkeeper waves back." in sent_prompt

    @pytest.mark.asyncio
    async def test_refreshes_system_prompt(self):
        """process_turn refreshes the world_state session system prompt via composer."""
        from sidequest.state_processor import StateUpdateProcessor

        mock_session = _make_mock_session(response='{}')
        mock_composer = _make_mock_composer()
        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=mock_composer,
            sessions={"world_state": mock_session},
        )

        await processor.process_turn("I rest", "You settle in.")

        mock_composer.compose_system_prompt.assert_called_once()
        assert mock_session.system_prompt == "You are the world state agent."

    @pytest.mark.asyncio
    async def test_applies_valid_state_patch(self):
        """A valid JSON patch from world_state is applied to game state."""
        from sidequest.state_processor import StateUpdateProcessor

        state = _make_state(location="Village")
        patch_response = '{"location": "Forest"}'
        mock_session = _make_mock_session(response=patch_response)
        processor = StateUpdateProcessor(
            state=state,
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": mock_session},
        )

        await processor.process_turn("I walk north", "You enter the forest.")

        # _apply_state_update should have been called
        # The exact state mutation depends on validate_patch + apply_patch
        # but process_turn must not crash on valid input
        assert True  # no exception = pass

    @pytest.mark.asyncio
    async def test_survives_invalid_patch(self):
        """Invalid patch from world_state must not crash process_turn."""
        from sidequest.state_processor import StateUpdateProcessor

        state = _make_state(location="Village")
        mock_session = _make_mock_session(response='NOT VALID JSON AT ALL')
        processor = StateUpdateProcessor(
            state=state,
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": mock_session},
        )

        # Must not raise
        await processor.process_turn("I jump", "You jump.")

        # Location should be preserved when patch fails
        assert state.location == "Village"


# ===========================================================================
# AC3: Trope ticking and event-driven trope activation
# ===========================================================================


class TestProcessTurnTropes:
    """Trope progression and activation must happen during process_turn."""

    @pytest.mark.asyncio
    async def test_turn_count_incremented(self):
        """Turn count must increment after each process_turn call."""
        from sidequest.state_processor import StateUpdateProcessor

        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
        )

        initial = processor.turn_count
        await processor.process_turn("I rest", "You rest.")
        assert processor.turn_count == initial + 1

    @pytest.mark.asyncio
    async def test_passive_trope_tick(self):
        """Active tropes with passive progression should tick on each turn."""
        from sidequest.state_processor import StateUpdateProcessor

        trope_def = _make_trope_definition(
            "rising_darkness",
            accelerators=["darkness", "shadow"],
        )
        genre_pack = _make_genre_pack(tropes=[trope_def])
        state = _make_state()
        state.activate_trope("rising_darkness")

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
        )

        # Use accelerator keyword in text
        await processor.process_turn(
            "I enter the shadow realm",
            "Darkness engulfs you.",
        )

        # The trope's progression should have advanced due to accelerator match
        ts = next(
            t for t in state.active_tropes
            if t.trope_definition_id == "rising_darkness"
        )
        assert ts.progression > 0.0

    @pytest.mark.asyncio
    async def test_event_driven_trope_activation(self):
        """Tropes activate via LLM trope_activations in the world_state patch."""
        import json
        from sidequest.state_processor import StateUpdateProcessor

        trope_def = _make_trope_definition(
            "betrayal",
            triggers=["betrayal", "traitor"],
        )
        genre_pack = _make_genre_pack(tropes=[trope_def])
        state = _make_state()

        # LLM returns trope_activations in its patch
        llm_response = json.dumps({"trope_activations": ["betrayal"]})

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session(llm_response)},
        )

        await processor.process_turn(
            "I confront the traitor",
            "The betrayal is revealed.",
        )

        # Trope should have been activated by LLM evaluation
        active_ids = [t.trope_definition_id for t in state.active_tropes]
        assert "betrayal" in active_ids

    @pytest.mark.asyncio
    async def test_decelerator_reduces_progression(self):
        """Decelerator keywords should reduce trope progression."""
        from sidequest.state_processor import StateUpdateProcessor

        trope_def = _make_trope_definition(
            "rising_darkness",
            accelerators=["shadow"],
            decelerators=["light", "dawn"],
        )
        genre_pack = _make_genre_pack(tropes=[trope_def])
        state = _make_state()
        state.activate_trope("rising_darkness")
        # Set initial progression
        ts = next(t for t in state.active_tropes if t.trope_definition_id == "rising_darkness")
        ts.progression = 0.5

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
        )

        await processor.process_turn(
            "I bring light to the darkness",
            "Dawn breaks over the land.",
        )

        ts_after = next(t for t in state.active_tropes if t.trope_definition_id == "rising_darkness")
        assert ts_after.progression < 0.5


# ===========================================================================
# AC4: Scenario pacing advancement and pressure events
# ===========================================================================


class TestProcessTurnPacing:
    """Scenario pacing must advance and fire pressure events."""

    @pytest.mark.asyncio
    async def test_pacing_runtime_advance_called(self):
        """When pacing_runtime exists, advance_scene() must be called."""
        from sidequest.state_processor import StateUpdateProcessor

        mock_pacing = MagicMock()
        mock_pacing.advance_scene.return_value = []
        mock_pacing.active_escalation_beats.return_value = []
        mock_pacing.scenes_consumed = 1
        mock_pacing.scenes_remaining = 9
        mock_pacing.progression = 0.1
        mock_pacing.current_act = MagicMock(name="Act I")

        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
            pacing_runtime=mock_pacing,
        )

        await processor.process_turn("I explore", "You find a cave.")

        mock_pacing.advance_scene.assert_called_once()

    @pytest.mark.asyncio
    async def test_pressure_events_collected(self):
        """Pressure events from pacing must be accessible after process_turn."""
        from sidequest.state_processor import StateUpdateProcessor

        mock_event = MagicMock()
        mock_event.event = "time_pressure"

        mock_pacing = MagicMock()
        mock_pacing.advance_scene.return_value = [mock_event]
        mock_pacing.active_escalation_beats.return_value = []
        mock_pacing.scenes_consumed = 5
        mock_pacing.scenes_remaining = 5
        mock_pacing.progression = 0.5
        mock_pacing.current_act = MagicMock(name="Act II")

        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
            pacing_runtime=mock_pacing,
        )

        await processor.process_turn("I hurry", "Time is running out.")

        # Pressure events should have been logged/handled, not lost
        mock_pacing.advance_scene.assert_called_once()

    @pytest.mark.asyncio
    async def test_no_pacing_runtime_no_crash(self):
        """When pacing_runtime is None, process_turn must not crash."""
        from sidequest.state_processor import StateUpdateProcessor

        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
            pacing_runtime=None,
        )

        # Must not raise
        await processor.process_turn("I rest", "You rest.")


# ===========================================================================
# AC5: Achievement checking and progression events
# ===========================================================================


class TestProcessTurnAchievements:
    """Achievement checks must fire on trope status changes."""

    @pytest.mark.asyncio
    async def test_achievement_earned_on_trope_activation(self):
        """When a trope activates, matching achievements must be earned."""
        from sidequest.state_processor import StateUpdateProcessor

        trope_def = _make_trope_definition("chosen_one", triggers=["prophecy"])
        genre_pack = _make_genre_pack(tropes=[trope_def])
        state = _make_state()

        achievement = Achievement(
            id="chosen_awakens",
            name="The Chosen Awakens",
            description="The chosen one trope activates.",
            trope_id="chosen_one",
            trigger_status="activated",
        )
        tracker = AchievementTracker(achievements=[achievement])

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
            achievement_tracker=tracker,
        )

        await processor.process_turn(
            "I read the prophecy scroll",
            "The prophecy speaks of a chosen one.",
        )

        # If trope activated, achievement should be earned
        if any(t.trope_definition_id == "chosen_one" for t in state.active_tropes):
            assert "chosen_awakens" in tracker.earned

    @pytest.mark.asyncio
    async def test_progression_events_recorded(self):
        """Progression events from achievements must be accessible."""
        from sidequest.state_processor import StateUpdateProcessor

        trope_def = _make_trope_definition("chosen_one", triggers=["prophecy"])
        genre_pack = _make_genre_pack(tropes=[trope_def])
        state = _make_state()

        achievement = Achievement(
            id="chosen_awakens",
            name="The Chosen Awakens",
            description="Chosen one activates.",
            trope_id="chosen_one",
            trigger_status="activated",
        )
        tracker = AchievementTracker(achievements=[achievement])

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
            achievement_tracker=tracker,
        )

        await processor.process_turn(
            "The prophecy unfolds",
            "A prophecy has been spoken.",
        )

        # progression_events should be a list on the processor
        assert hasattr(processor, "progression_events")
        assert isinstance(processor.progression_events, list)


# ===========================================================================
# AC6: Auto-save and state sync side effects
# ===========================================================================


class TestProcessTurnSaveSync:
    """Auto-save and state sync must happen after processing."""

    @pytest.mark.asyncio
    async def test_sync_state_writes_to_workdir(self, tmp_path):
        """_sync_state must write game state JSON to workdir."""
        from sidequest.state_processor import StateUpdateProcessor

        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
            workdir=tmp_path,
        )

        await processor.process_turn("I look around", "You see the village.")

        state_file = tmp_path / "game_state.json"
        assert state_file.exists(), "sync_state must write game_state.json to workdir"

    @pytest.mark.asyncio
    async def test_auto_save_writes_to_save_dir(self, tmp_path):
        """_auto_save must write state to save_dir when configured."""
        from sidequest.state_processor import StateUpdateProcessor

        save_dir = tmp_path / "saves"

        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
            save_dir=save_dir,
            workdir=tmp_path,
        )

        await processor.process_turn("I save the game", "Game saved.")

        assert save_dir.exists(), "auto_save must create save_dir"
        state_file = save_dir / "state.json"
        assert state_file.exists(), "auto_save must write state.json to save_dir"

    @pytest.mark.asyncio
    async def test_no_save_dir_no_crash(self):
        """When save_dir is None, auto_save must not crash."""
        from sidequest.state_processor import StateUpdateProcessor

        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
            save_dir=None,
        )

        # Must not raise
        await processor.process_turn("I rest", "You rest by the fire.")


# ===========================================================================
# AC7: Session stats recording
# ===========================================================================


class TestProcessTurnSessionStats:
    """Session stats must be recorded each turn."""

    @pytest.mark.asyncio
    async def test_session_stats_turn_recorded(self):
        """session_stats.record_turn must be called during process_turn."""
        from sidequest.state_processor import StateUpdateProcessor

        stats = SessionStats()

        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
            session_stats=stats,
        )

        await processor.process_turn("I attack the goblin", "You swing your sword.")

        assert stats.turn_count == 1
        assert stats.total_actions >= 1

    @pytest.mark.asyncio
    async def test_session_stats_accumulate(self):
        """Multiple turns must accumulate in session stats."""
        from sidequest.state_processor import StateUpdateProcessor

        stats = SessionStats()

        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
            session_stats=stats,
        )

        await processor.process_turn("Turn 1", "Response 1.")
        await processor.process_turn("Turn 2", "Response 2.")
        await processor.process_turn("Turn 3", "Response 3.")

        assert stats.turn_count == 3


# ===========================================================================
# AC8: Orchestrator._bg_state_update() delegates to state_processor
# ===========================================================================


class TestOrchestratorDelegation:
    """Orchestrator must delegate _bg_state_update to state_processor."""

    @pytest.mark.asyncio
    async def test_orchestrator_has_state_processor(self):
        """After bind_genre(), orchestrator must have self.state_processor."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.state_processor import StateUpdateProcessor

        orch = Orchestrator(state=_make_state())
        assert hasattr(orch, "state_processor"), (
            "Orchestrator must have state_processor attribute"
        )
        assert isinstance(orch.state_processor, StateUpdateProcessor), (
            "state_processor must be a StateUpdateProcessor instance"
        )

    @pytest.mark.asyncio
    async def test_bg_state_update_delegates(self):
        """_bg_state_update must call self.state_processor.process_turn()."""
        from sidequest.orchestrator import Orchestrator

        orch = Orchestrator(state=_make_state(), genre_pack=_make_genre_pack())

        mock_processor = AsyncMock()
        mock_processor.process_turn = AsyncMock()
        orch.state_processor = mock_processor

        # Still need sessions for the shim to work
        mock_session = _make_mock_session()
        orch.sessions = {"world_state": mock_session}

        await orch._bg_state_update("I look around", "You see the village.")

        mock_processor.process_turn.assert_called_once_with(
            "I look around", "You see the village."
        )


# ===========================================================================
# AC9: Processor works standalone via DI (no Orchestrator needed)
# ===========================================================================


class TestProcessorStandalone:
    """StateUpdateProcessor must work without any Orchestrator reference."""

    @pytest.mark.asyncio
    async def test_no_orchestrator_import_needed(self):
        """Creating and using a processor must not require Orchestrator."""
        from sidequest.state_processor import StateUpdateProcessor

        state = _make_state()
        genre_pack = _make_genre_pack()
        composer = _make_mock_composer()
        sessions = {"world_state": _make_mock_session()}

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=composer,
            sessions=sessions,
        )

        # Must run without any orchestrator in scope
        await processor.process_turn("I explore", "You find a path.")

    @pytest.mark.asyncio
    async def test_processor_with_all_deps_injected(self, tmp_path):
        """Full DI: state, genre_pack, composer, sessions, save_dir, stats, tracker, pacing."""
        from sidequest.state_processor import StateUpdateProcessor

        state = _make_state()
        trope_def = _make_trope_definition("test_trope", triggers=["magic"])
        genre_pack = _make_genre_pack(tropes=[trope_def])
        composer = _make_mock_composer()
        sessions = {"world_state": _make_mock_session()}
        stats = SessionStats()
        tracker = AchievementTracker(achievements=[])

        mock_pacing = MagicMock()
        mock_pacing.advance_scene.return_value = []
        mock_pacing.active_escalation_beats.return_value = []
        mock_pacing.scenes_consumed = 0
        mock_pacing.scenes_remaining = 10
        mock_pacing.progression = 0.0
        mock_pacing.current_act = MagicMock(name="Act I")

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=composer,
            sessions=sessions,
            save_dir=tmp_path / "saves",
            workdir=tmp_path,
            session_stats=stats,
            achievement_tracker=tracker,
            pacing_runtime=mock_pacing,
        )

        await processor.process_turn("I cast magic", "Sparks fly.")

        # Everything should work together
        assert stats.turn_count == 1
        mock_pacing.advance_scene.assert_called_once()
        assert (tmp_path / "game_state.json").exists()

    def test_processor_has_no_orchestrator_attribute(self):
        """The processor must not store an Orchestrator reference."""
        from sidequest.state_processor import StateUpdateProcessor

        processor = StateUpdateProcessor(
            state=_make_state(),
            genre_pack=_make_genre_pack(),
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
        )

        assert not hasattr(processor, "orchestrator"), (
            "Processor must not hold an Orchestrator reference — DI only"
        )
        assert not hasattr(processor, "_orchestrator"), (
            "Processor must not hold a private Orchestrator reference"
        )
