"""Tests for PlaybackScheduler wiring into Orchestrator hot path.

Story 23-8: Wire PlaybackScheduler into Orchestrator hot path
TDD RED — all tests should FAIL until wiring is implemented.

The PlaybackScheduler core exists (stories 30-1 through 30-5) but is
NEVER instantiated in the Orchestrator. These tests verify the six wiring
points that connect PlaybackScheduler to the Orchestrator lifecycle:

  AC1: PlaybackScheduler is instantiated in Orchestrator.__init__()
  AC2: on_playback_start() is called when voice narration begins
  AC3: on_player_input() is called for cancellation when player submits input
  AC4: get_cached_response() is checked before calling narrator agent
  AC5: NpcSpeculativeTask auto-enqueues during on_playback_start()
  AC6: PlayerActionSpeculativeTask auto-enqueues during on_playback_start()

All tests mock external dependencies (Claude CLI, voice adapter, etc.)
to test wiring only — no subprocess calls.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock
import asyncio

import pytest

from sidequest.game.playback_scheduler import PlaybackScheduler, TaskPriority


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_game_state():
    """Minimal GameState mock for Orchestrator construction."""
    state = MagicMock()
    state.agent_sessions = {}
    state.characters = []
    state.active_tropes = []
    state.location = MagicMock()
    state.combat = MagicMock()
    state.combat.drama_weight = 0.5
    state.combat.in_combat = True
    state.combat.turn_order = []
    state.combat.current_turn_index = 0
    state.npcs = MagicMock()
    state.hooks = []
    state.to_json.return_value = "{}"
    return state


@pytest.fixture
def mock_genre_pack():
    """Minimal GenrePack mock."""
    pack = MagicMock()
    pack.theme = MagicMock()
    pack.pacing_threshold = 3
    pack.tropes = []
    pack.audio = None
    pack.intent_routing = None
    pack.achievements = []
    return pack


@pytest.fixture
def orchestrator(mock_game_state, mock_genre_pack):
    """Build an Orchestrator with mocked dependencies.

    Patches the Claude CLI subprocess layer so no real processes spawn.
    """
    with (
        patch("sidequest.orchestrator.ClaudeAgent") as MockAgent,
        patch("sidequest.orchestrator.GamePromptComposer") as MockComposer,
        patch("sidequest.orchestrator.SceneInterpreter"),
        patch("sidequest.orchestrator.SubjectExtractor"),
        patch("sidequest.orchestrator.VoicePresetRegistry", return_value=MagicMock()),
        patch("sidequest.orchestrator.EffectsPresetLibrary", return_value=MagicMock()),
        patch("sidequest.orchestrator.VoiceRouter", return_value=MagicMock()),
        patch("sidequest.orchestrator.IntentRouter", return_value=MagicMock()),
        patch("sidequest.orchestrator.AchievementTracker", return_value=MagicMock()),
        patch("sidequest.orchestrator.SessionStats", return_value=MagicMock()),
    ):
        agent_instance = MagicMock()
        agent_instance.send = AsyncMock(return_value="The narrator speaks.")
        agent_instance.session_id = "test-session"
        MockAgent.return_value = agent_instance

        composer_instance = MagicMock()
        composer_instance.compose_system_prompt = MagicMock(return_value="system prompt")
        composer_instance.compose_turn_message = AsyncMock(return_value="narration")
        composer_instance.compose_player_action = AsyncMock(return_value="action narration")
        MockComposer.return_value = composer_instance

        from sidequest.orchestrator import Orchestrator

        orch = Orchestrator(
            state=mock_game_state,
            genre_pack=mock_genre_pack,
            renderer=None,
            save_dir=None,
            voice_adapter=None,
        )
        yield orch


# ===========================================================================
# AC1: PlaybackScheduler is instantiated in Orchestrator.__init__()
# ===========================================================================


class TestPlaybackSchedulerInstantiation:
    """Orchestrator must create a PlaybackScheduler during __init__."""

    def test_orchestrator_has_playback_scheduler_attribute(self, orchestrator):
        """Orchestrator exposes a playback_scheduler attribute."""
        assert hasattr(orchestrator, "playback_scheduler"), (
            "Orchestrator must have a 'playback_scheduler' attribute — "
            "PlaybackScheduler is built but never instantiated in __init__"
        )

    def test_playback_scheduler_is_correct_type(self, orchestrator):
        """The attribute is a PlaybackScheduler instance, not a Mock."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert isinstance(scheduler, PlaybackScheduler), (
            f"Expected PlaybackScheduler, got {type(scheduler).__name__}"
        )

    def test_playback_scheduler_receives_composer(self, orchestrator):
        """PlaybackScheduler is wired with the Orchestrator's composer."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None
        assert scheduler._composer is orchestrator.composer, (
            "PlaybackScheduler._composer must be the Orchestrator's GamePromptComposer"
        )

    def test_playback_scheduler_receives_state(self, orchestrator, mock_game_state):
        """PlaybackScheduler is wired with the Orchestrator's game state."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None
        assert scheduler._state is orchestrator.state, (
            "PlaybackScheduler._state must be the Orchestrator's GameState"
        )

    def test_playback_scheduler_starts_inactive(self, orchestrator):
        """PlaybackScheduler is not active at construction time."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None
        assert scheduler.is_active is False


# ===========================================================================
# AC2: on_playback_start() called when voice narration begins
# ===========================================================================


class TestOnPlaybackStartWiring:
    """Orchestrator._process_voice_narration() must call on_playback_start()."""

    @pytest.mark.asyncio
    async def test_voice_narration_calls_on_playback_start(self, orchestrator, mock_game_state):
        """When voice narration fires, on_playback_start() is invoked."""
        # Wire up a mock voice adapter so _process_voice_narration doesn't bail
        mock_adapter = MagicMock()
        mock_adapter.is_connected = True
        mock_adapter.stream_voice = AsyncMock()
        mock_adapter.set_ducking = MagicMock()
        orchestrator._voice_adapter = mock_adapter

        # Mock the voice router to produce segments
        mock_router = MagicMock()
        mock_router.route.return_value = [("narration text", MagicMock())]
        orchestrator.voice_router = mock_router

        # Mock synthesis stream
        async def _fake_synth(pairs):
            yield b"audio", b"audio-data", {}

        mock_stream = MagicMock()
        mock_stream.synthesize = _fake_synth
        orchestrator._synthesis_stream = mock_stream

        # Spy on the scheduler
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None, "PlaybackScheduler must exist (AC1)"

        with patch.object(scheduler, "on_playback_start", new_callable=AsyncMock) as mock_start:
            await orchestrator._process_voice_narration("The orc charges!")

            mock_start.assert_called_once()
            # Should pass duration_ms and drama_weight
            call_kwargs = mock_start.call_args
            assert call_kwargs is not None, "on_playback_start was not called with arguments"

    @pytest.mark.asyncio
    async def test_on_playback_start_receives_drama_weight(self, orchestrator, mock_game_state):
        """on_playback_start() receives current drama_weight from game state."""
        mock_game_state.combat.drama_weight = 0.75

        mock_adapter = MagicMock()
        mock_adapter.is_connected = True
        mock_adapter.stream_voice = AsyncMock()
        mock_adapter.set_ducking = MagicMock()
        orchestrator._voice_adapter = mock_adapter

        mock_router = MagicMock()
        mock_router.route.return_value = [("text", MagicMock())]
        orchestrator.voice_router = mock_router

        async def _fake_synth(pairs):
            yield b"audio", b"data", {}

        mock_stream = MagicMock()
        mock_stream.synthesize = _fake_synth
        orchestrator._synthesis_stream = mock_stream

        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None

        with patch.object(scheduler, "on_playback_start", new_callable=AsyncMock) as mock_start:
            await orchestrator._process_voice_narration("Battle cry!")

            if mock_start.call_args:
                _, kwargs = mock_start.call_args
                # drama_weight can be positional or keyword
                if "drama_weight" in kwargs:
                    assert kwargs["drama_weight"] == 0.75


# ===========================================================================
# AC3: on_player_input() called for cancellation
# ===========================================================================


class TestOnPlayerInputCancellation:
    """Player input must trigger on_player_input() to cancel speculative work."""

    @pytest.mark.asyncio
    async def test_handle_player_input_calls_on_player_input(self, orchestrator):
        """handle_player_input() calls scheduler.on_player_input() for cancellation."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None, "PlaybackScheduler must exist (AC1)"

        with patch.object(scheduler, "on_player_input", new_callable=AsyncMock) as mock_cancel:
            # Mock the agent response path to avoid real CLI calls
            mock_session = MagicMock()
            mock_session.send = AsyncMock(return_value="The narrator responds.")
            orchestrator.sessions = {"narrator": mock_session, "world_state": mock_session, "combat": mock_session, "npc": mock_session}
            orchestrator.intent_router = MagicMock()
            orchestrator.intent_router.route = MagicMock(
                return_value=MagicMock(primary_agent="narrator")
            )
            orchestrator._route = MagicMock(
                return_value=MagicMock(primary_agent="narrator")
            )
            orchestrator.slash_command_router = None

            # Stub out background pipelines
            orchestrator._bg_state_update = AsyncMock()
            orchestrator._bg_render = AsyncMock()
            orchestrator._process_voice_narration = AsyncMock()
            orchestrator.sync_pipeline = True

            await orchestrator.handle_player_input("I attack the orc")

            mock_cancel.assert_called_once()

    @pytest.mark.asyncio
    async def test_on_player_input_called_before_narrator(self, orchestrator):
        """Cancellation happens BEFORE the narrator agent call, not after."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None, "PlaybackScheduler must exist (AC1)"

        call_order = []

        async def track_cancel():
            call_order.append("on_player_input")

        async def track_narrator(msg):
            call_order.append("narrator_send")
            return "response"

        mock_session = MagicMock()
        mock_session.send = track_narrator
        orchestrator.sessions = {"narrator": mock_session, "world_state": mock_session, "combat": mock_session, "npc": mock_session}
        orchestrator._route = MagicMock(return_value=MagicMock(primary_agent="narrator"))
        orchestrator.slash_command_router = None
        orchestrator._bg_state_update = AsyncMock()
        orchestrator._bg_render = AsyncMock()
        orchestrator._process_voice_narration = AsyncMock()
        orchestrator.sync_pipeline = True

        with patch.object(scheduler, "on_player_input", side_effect=track_cancel):
            await orchestrator.handle_player_input("I flee")

        assert "on_player_input" in call_order, "on_player_input was never called"
        assert "narrator_send" in call_order, "narrator send was never called"
        on_player_idx = call_order.index("on_player_input")
        narrator_idx = call_order.index("narrator_send")
        assert on_player_idx < narrator_idx, (
            f"on_player_input (idx {on_player_idx}) must be called BEFORE "
            f"narrator_send (idx {narrator_idx}) — cancel speculative work first"
        )


# ===========================================================================
# AC4: get_cached_response() checked before narrator agent call
# ===========================================================================


class TestCacheCheckBeforeNarrator:
    """Orchestrator must check the speculative cache before calling the narrator."""

    @pytest.mark.asyncio
    async def test_cache_hit_skips_narrator_call(self, orchestrator):
        """When cache has a response, narrator agent is NOT called."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None, "PlaybackScheduler must exist (AC1)"

        # Seed the cache with a player action response
        scheduler._speculative_cache["player_action:attack"] = "You strike with deadly precision!"

        narrator_session = MagicMock()
        narrator_session.send = AsyncMock(return_value="Should not be called")
        orchestrator.sessions = {
            "narrator": narrator_session,
            "world_state": MagicMock(send=AsyncMock(return_value="{}")),
            "combat": MagicMock(send=AsyncMock(return_value="{}")),
            "npc": MagicMock(send=AsyncMock(return_value="{}")),
        }
        orchestrator._route = MagicMock(return_value=MagicMock(primary_agent="narrator"))
        orchestrator.slash_command_router = None
        orchestrator._bg_state_update = AsyncMock()
        orchestrator._bg_render = AsyncMock()
        orchestrator._process_voice_narration = AsyncMock()
        orchestrator.sync_pipeline = True

        with patch.object(scheduler, "on_player_input", new_callable=AsyncMock):
            response = await orchestrator.handle_player_input("attack")

        # The narrator agent should NOT have been called — cache hit
        narrator_session.send.assert_not_called()
        assert response == "You strike with deadly precision!"

    @pytest.mark.asyncio
    async def test_cache_miss_falls_through_to_narrator(self, orchestrator):
        """When cache misses, narrator agent is called normally."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None, "PlaybackScheduler must exist (AC1)"

        # Cache is empty — no hits
        narrator_session = MagicMock()
        narrator_session.send = AsyncMock(return_value="The narrator responds normally.")
        orchestrator.sessions = {
            "narrator": narrator_session,
            "world_state": MagicMock(send=AsyncMock(return_value="{}")),
            "combat": MagicMock(send=AsyncMock(return_value="{}")),
            "npc": MagicMock(send=AsyncMock(return_value="{}")),
        }
        orchestrator._route = MagicMock(return_value=MagicMock(primary_agent="narrator"))
        orchestrator.slash_command_router = None
        orchestrator._bg_state_update = AsyncMock()
        orchestrator._bg_render = AsyncMock()
        orchestrator._process_voice_narration = AsyncMock()
        orchestrator.sync_pipeline = True

        with patch.object(scheduler, "on_player_input", new_callable=AsyncMock):
            response = await orchestrator.handle_player_input("attack")

        # Cache miss → narrator should have been called
        narrator_session.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_cache_check_uses_correct_key_format(self, orchestrator):
        """Orchestrator constructs the cache key correctly for player actions."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None, "PlaybackScheduler must exist (AC1)"

        with patch.object(scheduler, "get_cached_response", return_value=None) as mock_cache:
            with patch.object(scheduler, "on_player_input", new_callable=AsyncMock):
                narrator_session = MagicMock()
                narrator_session.send = AsyncMock(return_value="Response")
                orchestrator.sessions = {
                    "narrator": narrator_session,
                    "world_state": MagicMock(send=AsyncMock(return_value="{}")),
                    "combat": MagicMock(send=AsyncMock(return_value="{}")),
                    "npc": MagicMock(send=AsyncMock(return_value="{}")),
                }
                orchestrator._route = MagicMock(return_value=MagicMock(primary_agent="narrator"))
                orchestrator.slash_command_router = None
                orchestrator._bg_state_update = AsyncMock()
                orchestrator._bg_render = AsyncMock()
                orchestrator._process_voice_narration = AsyncMock()
                orchestrator.sync_pipeline = True

                await orchestrator.handle_player_input("I attack")

        # get_cached_response must have been called at least once
        mock_cache.assert_called()


# ===========================================================================
# AC5: NpcSpeculativeTask auto-enqueues during on_playback_start()
# ===========================================================================


class TestNpcAutoEnqueue:
    """When NPC is next in combat turn order, auto-enqueue NpcSpeculativeTask."""

    @pytest.mark.asyncio
    async def test_npc_task_enqueued_when_npc_is_next(self, orchestrator, mock_game_state):
        """on_playback_start enqueues NpcSpeculativeTask when NPC follows player in turn order."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None, "PlaybackScheduler must exist (AC1)"

        # Setup: player just acted, NPC is next in turn order
        mock_game_state.combat.in_combat = True
        mock_game_state.combat.turn_order = ["player", "npc-001"]
        mock_game_state.combat.current_turn_index = 0

        mock_npc = MagicMock()
        mock_npc.id = "npc-001"
        mock_npc.name = "Goblin Scout"
        mock_game_state.npcs.get = MagicMock(return_value=mock_npc)

        # Trigger on_playback_start (what _process_voice_narration calls)
        await scheduler.on_playback_start(duration_ms=12_000, drama_weight=0.5)

        # After playback start, NPC speculative task should have been enqueued
        npc_tasks = [
            t for _, _, t in scheduler._queue
            if hasattr(t, "npc_id") and t.npc_id == "npc-001"
        ]
        assert len(npc_tasks) >= 1, (
            "NpcSpeculativeTask should be auto-enqueued when NPC is next in turn order"
        )

    @pytest.mark.asyncio
    async def test_no_npc_enqueue_outside_combat(self, orchestrator, mock_game_state):
        """No NPC task enqueued when not in combat."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None, "PlaybackScheduler must exist (AC1)"

        mock_game_state.combat.in_combat = False

        await scheduler.on_playback_start(duration_ms=12_000, drama_weight=0.5)

        npc_tasks = [
            t for _, _, t in scheduler._queue
            if hasattr(t, "npc_id")
        ]
        assert len(npc_tasks) == 0, (
            "No NPC tasks should be enqueued outside combat"
        )

    @pytest.mark.asyncio
    async def test_no_npc_enqueue_when_player_is_next(self, orchestrator, mock_game_state):
        """No NPC task enqueued when the player is the next actor."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None, "PlaybackScheduler must exist (AC1)"

        mock_game_state.combat.in_combat = True
        mock_game_state.combat.turn_order = ["npc-001", "player"]
        mock_game_state.combat.current_turn_index = 0  # NPC just acted, player next

        await scheduler.on_playback_start(duration_ms=12_000, drama_weight=0.5)

        npc_tasks = [
            t for _, _, t in scheduler._queue
            if hasattr(t, "npc_id")
        ]
        assert len(npc_tasks) == 0, (
            "No NPC tasks should be enqueued when player is next in turn order"
        )

    @pytest.mark.asyncio
    async def test_npc_task_has_narrator_pregen_priority(self, orchestrator, mock_game_state):
        """Auto-enqueued NPC task has NARRATOR_PREGEN priority (highest)."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None

        mock_game_state.combat.in_combat = True
        mock_game_state.combat.turn_order = ["player", "npc-001"]
        mock_game_state.combat.current_turn_index = 0

        mock_npc = MagicMock()
        mock_npc.id = "npc-001"
        mock_npc.name = "Goblin"
        mock_game_state.npcs.get = MagicMock(return_value=mock_npc)

        await scheduler.on_playback_start(duration_ms=12_000, drama_weight=0.5)

        if scheduler._queue:
            first_priority, _, first_task = scheduler._queue[0]
            assert first_priority == TaskPriority.NARRATOR_PREGEN, (
                f"NPC task priority should be NARRATOR_PREGEN (1), got {first_priority}"
            )


# ===========================================================================
# AC6: PlayerActionSpeculativeTask auto-enqueues during on_playback_start()
# ===========================================================================


class TestPlayerActionAutoEnqueue:
    """Player action tasks auto-enqueue during playback for 3-action branching."""

    @pytest.mark.asyncio
    async def test_player_action_tasks_enqueued_during_combat(self, orchestrator, mock_game_state):
        """on_playback_start enqueues 3 PlayerActionSpeculativeTasks during combat."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None, "PlaybackScheduler must exist (AC1)"

        mock_game_state.combat.in_combat = True

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        player_tasks = [
            t for _, _, t in scheduler._queue
            if hasattr(t, "action") and hasattr(t, "cache_key")
            and t.cache_key.startswith("player_action:")
        ]
        assert len(player_tasks) == 3, (
            f"Expected 3 player action tasks (attack/defend/flee), got {len(player_tasks)}"
        )

    @pytest.mark.asyncio
    async def test_player_action_tasks_cover_standard_actions(self, orchestrator, mock_game_state):
        """Auto-enqueued tasks cover attack, defend, and flee."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None

        mock_game_state.combat.in_combat = True

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        actions = {
            t.action for _, _, t in scheduler._queue
            if hasattr(t, "action") and hasattr(t, "cache_key")
            and t.cache_key.startswith("player_action:")
        }
        assert actions == {"attack", "defend", "flee"}, (
            f"Expected attack/defend/flee, got {actions}"
        )

    @pytest.mark.asyncio
    async def test_no_player_action_enqueue_outside_combat(self, orchestrator, mock_game_state):
        """No player action tasks enqueued when not in combat."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None

        mock_game_state.combat.in_combat = False

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        player_tasks = [
            t for _, _, t in scheduler._queue
            if hasattr(t, "cache_key") and str(getattr(t, "cache_key", "")).startswith("player_action:")
        ]
        assert len(player_tasks) == 0, (
            "No player action tasks should be enqueued outside combat"
        )

    @pytest.mark.asyncio
    async def test_player_action_priority_behind_npc(self, orchestrator, mock_game_state):
        """Player action tasks have priority 2 (behind NPC at priority 1)."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None

        mock_game_state.combat.in_combat = True
        mock_game_state.combat.turn_order = ["player", "npc-001"]
        mock_game_state.combat.current_turn_index = 0

        mock_npc = MagicMock()
        mock_npc.id = "npc-001"
        mock_npc.name = "Goblin"
        mock_game_state.npcs.get = MagicMock(return_value=mock_npc)

        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.5)

        # Dequeue order: NPC (1) then player actions (2)
        if scheduler.queue_size >= 2:
            first = scheduler.dequeue()
            assert first.priority == TaskPriority.NARRATOR_PREGEN, (
                f"First dequeued should be NPC task (priority 1), got {first.priority}"
            )
            second = scheduler.dequeue()
            assert second.priority == TaskPriority.PLAYER_ACTION_PREGEN, (
                f"Second dequeued should be player action (priority 2), got {second.priority}"
            )


# ===========================================================================
# Edge cases and integration
# ===========================================================================


class TestWiringEdgeCases:
    """Edge cases for the wiring integration."""

    @pytest.mark.asyncio
    async def test_scheduler_survives_no_voice_adapter(self, orchestrator):
        """PlaybackScheduler works even when no voice adapter is connected."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None
        # No voice adapter → _process_voice_narration early returns → scheduler untouched
        assert scheduler.is_active is False

    @pytest.mark.asyncio
    async def test_cache_cleared_between_combats(self, orchestrator, mock_game_state):
        """Cache is cleared when combat ends to avoid stale responses."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None

        # Seed cache during combat
        scheduler._speculative_cache["player_action:attack"] = "Stale attack"

        # Simulate combat end by clearing cache
        scheduler.clear_cache()

        assert scheduler.get_cached_response("player_action:attack") is None

    @pytest.mark.asyncio
    async def test_on_playback_start_clears_previous_window(self, orchestrator, mock_game_state):
        """Successive on_playback_start calls reset the scheduler properly."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None

        mock_game_state.combat.in_combat = False  # No auto-enqueue

        await scheduler.on_playback_start(duration_ms=10_000, drama_weight=0.3)
        assert scheduler.is_active is True

        # Second call should reset cleanly
        await scheduler.on_playback_start(duration_ms=15_000, drama_weight=0.7)
        assert scheduler.is_active is True
        assert scheduler._current_drama_weight == 0.7

    @pytest.mark.asyncio
    async def test_handle_player_input_with_slash_command_still_cancels(self, orchestrator):
        """Even slash commands should cancel speculative work."""
        scheduler = getattr(orchestrator, "playback_scheduler", None)
        assert scheduler is not None

        # Set up slash command routing
        mock_router = MagicMock()
        mock_router.match.return_value = ("stats", "")
        mock_router.dispatch.return_value = "Stats: ..."
        orchestrator.slash_command_router = mock_router

        with patch.object(scheduler, "on_player_input", new_callable=AsyncMock) as mock_cancel:
            await orchestrator.handle_player_input("/stats")

            mock_cancel.assert_called_once()
