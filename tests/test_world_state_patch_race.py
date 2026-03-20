"""Tests for 23-2: Fix world state patch race — render fires before state update.

TDD RED — these tests define the fix for the race condition where _bg_render
reads stale GameState because _bg_state_update hasn't completed yet.

Root causes (from playtest 2026-03-17):
  1. Race: _bg_render and _bg_state_update fire concurrently; render reads stale state
  2. Silent drop: malformed JSON from world_state agent fails silently with no context
  3. No fallback: failed state update leaves location permanently stale

Acceptance criteria:
  AC1: Render blocked until _bg_state_update completes with valid patch
  AC2: Malformed JSON logged with context (raw output, agent input)
  AC3: State patch failures trigger fallback (extract location from narrator)
  AC4: Playtest confirms sync: no lag, no stuck states
"""

from __future__ import annotations

import asyncio
import json
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_character() -> Character:
    return Character(
        name="Kael",
        race="Human",
        char_class="Fighter",
        hp=20,
        max_hp=20,
    )


def _make_state(location: str = "The inn, common room") -> GameState:
    return GameState(
        characters=[_make_character()],
        location=location,
        time_of_day="morning",
    )


def _make_pack() -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test_pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
    )


def _make_orchestrator(state=None, pack=None, sync_pipeline=False):
    from sidequest.orchestrator import Orchestrator

    orch = Orchestrator(
        state=state or _make_state(),
        genre_pack=pack,
    )
    orch.sync_pipeline = sync_pipeline
    return orch


# ===========================================================================
# AC1: Render blocked until state update completes
# ===========================================================================


class TestRenderWaitsForStateUpdate:
    """Render must not fire until _bg_state_update has completed."""

    @pytest.mark.asyncio
    async def test_render_sees_updated_location_not_stale(self):
        """After handle_player_input, the render cue should reflect the
        UPDATED location, not the stale one from before the state patch."""
        state = _make_state(location="The inn, common room")
        orch = _make_orchestrator(state=state, pack=_make_pack())

        # The state update should change location to "The barn"
        # The render should see "The barn", NOT "The inn, common room"
        # This test will fail until the race condition is fixed
        render_saw_location = None

        original_bg_render = orch._bg_render

        async def _capturing_render(response: str) -> None:
            nonlocal render_saw_location
            render_saw_location = orch.state.location
            await original_bg_render(response)

        orch._bg_render = _capturing_render

        # Mock the world_state session to return a patch that updates location
        mock_session = AsyncMock()
        mock_session.send = AsyncMock(
            return_value='{"location": "The barn"}'
        )
        orch.sessions["world_state"] = mock_session

        # Mock narrator session to return a response
        mock_narrator = AsyncMock()
        mock_narrator.send = AsyncMock(return_value="You enter the old barn.")
        mock_narrator.session_id = "test-narrator"
        orch.sessions["narrator"] = mock_narrator

        # Enable sync_pipeline to test ordering
        orch.sync_pipeline = True
        await orch.handle_player_input("I go to the barn")
        # Let background tasks run
        await asyncio.sleep(0)

        # The render should have seen the UPDATED location
        assert render_saw_location == "The barn", (
            f"Render saw stale location '{render_saw_location}', "
            "expected 'The barn' after state update"
        )

    @pytest.mark.asyncio
    async def test_state_update_completes_before_render_in_async_mode(self):
        """In the default async (non-sync) pipeline mode, state update
        must complete before render fires. This is the core race fix."""
        state = _make_state(location="The inn")
        orch = _make_orchestrator(state=state, pack=_make_pack())

        execution_order = []

        async def _tracking_state_update(player_input: str, response: str) -> None:
            execution_order.append("state_update_start")
            # Simulate the world_state agent call
            orch.state.location = "The barn"
            execution_order.append("state_update_end")

        async def _tracking_render(response: str) -> None:
            execution_order.append("render_start")
            # By the time render runs, state should be updated
            assert orch.state.location == "The barn", (
                f"Render fired before state update: location is '{orch.state.location}'"
            )
            execution_order.append("render_end")

        orch._bg_state_update = _tracking_state_update
        orch._bg_render = _tracking_render
        orch._bg_audio = AsyncMock()
        orch._bg_voice = AsyncMock()

        mock_narrator = AsyncMock()
        mock_narrator.send = AsyncMock(return_value="You enter the barn.")
        mock_narrator.session_id = "test-narrator"
        orch.sessions["narrator"] = mock_narrator

        await orch.handle_player_input("I go to the barn")
        # Let background tasks run
        await asyncio.sleep(0)

        # State update must complete before render starts
        assert "state_update_end" in execution_order, "State update never completed"
        assert "render_start" in execution_order, "Render never started"
        state_end_idx = execution_order.index("state_update_end")
        render_start_idx = execution_order.index("render_start")
        assert state_end_idx < render_start_idx, (
            f"Render started at index {render_start_idx} before state_update "
            f"ended at index {state_end_idx}. Order: {execution_order}"
        )


# ===========================================================================
# AC2: Malformed JSON logged with context
# ===========================================================================


class TestMalformedJsonLogging:
    """When world_state agent returns invalid JSON, log context."""

    def test_apply_state_update_logs_raw_output_on_failure(self, caplog):
        """_apply_state_update must log the raw agent output when JSON is malformed."""
        orch = _make_orchestrator()
        malformed = "This is not valid JSON {broken"

        with caplog.at_level(logging.WARNING):
            orch._apply_state_update(malformed)

        # The log should contain the raw malformed output for debugging
        log_text = caplog.text
        assert "This is not valid JSON" in log_text or "broken" in log_text, (
            f"Raw agent output not found in log. Log was: {log_text}"
        )

    def test_apply_state_update_logs_at_warning_or_error(self, caplog):
        """Failed state updates must be logged at WARNING or ERROR level."""
        orch = _make_orchestrator()

        with caplog.at_level(logging.WARNING):
            orch._apply_state_update("not json")

        warning_or_error = [
            r for r in caplog.records
            if r.levelno >= logging.WARNING
        ]
        assert len(warning_or_error) > 0, (
            "No WARNING or ERROR log entry for malformed state update"
        )

    def test_apply_state_update_does_not_crash_on_empty_string(self):
        """Empty string from agent should be handled gracefully."""
        orch = _make_orchestrator()
        # Should not raise — just log and continue
        orch._apply_state_update("")

    def test_apply_state_update_does_not_crash_on_none_like(self):
        """Various malformed inputs should not crash the orchestrator."""
        orch = _make_orchestrator()
        for bad_input in ["null", "{}", "[]", "true", "42"]:
            # None of these should crash — they may or may not apply a patch
            orch._apply_state_update(bad_input)


# ===========================================================================
# AC3: Fallback on state patch failure
# ===========================================================================


class TestStatePatchFallback:
    """When state patch fails, extract location from narrative as fallback."""

    @pytest.mark.asyncio
    async def test_fallback_extracts_location_from_narrative(self):
        """When _apply_state_update fails, the orchestrator should
        attempt to extract location from the narrator response."""
        state = _make_state(location="The inn")
        orch = _make_orchestrator(state=state, pack=_make_pack())

        # Mock world_state to return malformed JSON
        mock_ws = AsyncMock()
        mock_ws.send = AsyncMock(return_value="MALFORMED NOT JSON")
        mock_ws.session_id = "test-ws"
        orch.sessions["world_state"] = mock_ws

        # The narrator response mentions "the barn" — fallback should pick it up
        narrator_response = "You push open the barn door and step inside the dusty barn."

        # Run bg_state_update directly with the malformed response
        orch.sync_pipeline = True
        await orch._bg_state_update("I go to the barn", narrator_response)

        # After fallback, location should have been updated from narrative
        # This test will fail until fallback extraction is implemented
        assert orch.state.location != "The inn", (
            "Location stuck at stale value after failed state update — "
            "fallback extraction not implemented"
        )

    @pytest.mark.asyncio
    async def test_fallback_does_not_overwrite_successful_patch(self):
        """When state patch succeeds, fallback should NOT run."""
        state = _make_state(location="The inn")
        orch = _make_orchestrator(state=state, pack=_make_pack())

        # Mock world_state to return valid JSON
        mock_ws = AsyncMock()
        mock_ws.send = AsyncMock(return_value='{"location": "The barn"}')
        mock_ws.session_id = "test-ws"
        orch.sessions["world_state"] = mock_ws

        orch.sync_pipeline = True
        await orch._bg_state_update("I go to the barn", "You enter the barn.")

        # Location should be from the patch, not from narrative extraction
        assert orch.state.location == "The barn"

    @pytest.mark.asyncio
    async def test_bg_state_update_does_not_crash_when_agent_returns_garbage(self):
        """The entire _bg_state_update must not propagate exceptions."""
        state = _make_state()
        orch = _make_orchestrator(state=state, pack=_make_pack())

        mock_ws = AsyncMock()
        mock_ws.send = AsyncMock(return_value="<html>500 error</html>")
        mock_ws.session_id = "test-ws"
        orch.sessions["world_state"] = mock_ws

        orch.sync_pipeline = True
        # Must not raise
        await orch._bg_state_update("I look around", "You see a field.")


# ===========================================================================
# AC4: Pipeline ordering verification
# ===========================================================================


class TestPipelineOrdering:
    """Verify the pipeline fires in the correct order."""

    def test_sync_pipeline_flag_exists(self):
        """Orchestrator must have sync_pipeline attribute."""
        orch = _make_orchestrator()
        assert hasattr(orch, "sync_pipeline")

    @pytest.mark.asyncio
    async def test_sync_pipeline_runs_state_before_render(self):
        """In sync_pipeline mode, state update runs before render."""
        state = _make_state(location="Start")
        orch = _make_orchestrator(state=state, pack=_make_pack())
        orch.sync_pipeline = True

        order = []

        async def mock_render(response):
            order.append(("render", orch.state.location))

        async def mock_state(player_input, response):
            orch.state.location = "Updated"
            order.append(("state", orch.state.location))

        async def mock_audio(response):
            order.append(("audio", None))

        async def mock_voice(response):
            order.append(("voice", None))

        orch._bg_render = mock_render
        orch._bg_state_update = mock_state
        orch._bg_audio = mock_audio
        orch._bg_voice = mock_voice

        mock_narrator = AsyncMock()
        mock_narrator.send = AsyncMock(return_value="Test response")
        mock_narrator.session_id = "test"
        orch.sessions["narrator"] = mock_narrator

        await orch.handle_player_input("test")

        # Find when state and render ran
        state_idx = next(i for i, (name, _) in enumerate(order) if name == "state")
        render_idx = next(i for i, (name, _) in enumerate(order) if name == "render")

        # State must complete before render starts
        assert state_idx < render_idx, (
            f"State ran at {state_idx}, render at {render_idx}. "
            f"Order: {order}"
        )

    @pytest.mark.asyncio
    async def test_render_sees_location_after_state_update_in_sync(self):
        """In sync mode, verify render captures the updated location."""
        state = _make_state(location="Old Location")
        orch = _make_orchestrator(state=state, pack=_make_pack())
        orch.sync_pipeline = True

        render_locations = []

        async def mock_render(response):
            render_locations.append(orch.state.location)

        async def mock_state(player_input, response):
            orch.state.location = "New Location"

        orch._bg_render = mock_render
        orch._bg_state_update = mock_state
        orch._bg_audio = AsyncMock()
        orch._bg_voice = AsyncMock()

        mock_narrator = AsyncMock()
        mock_narrator.send = AsyncMock(return_value="You arrive.")
        mock_narrator.session_id = "test"
        orch.sessions["narrator"] = mock_narrator

        await orch.handle_player_input("go")

        assert render_locations == ["New Location"], (
            f"Render saw {render_locations}, expected ['New Location']"
        )


# ===========================================================================
# Rule enforcement tests
# ===========================================================================


class TestRuleEnforcement:
    """Tests derived from Python review checklist for this bug fix."""

    def test_apply_state_update_does_not_silently_swallow(self, caplog):
        """Rule #1: No silent exception swallowing. Failures must be logged."""
        orch = _make_orchestrator()
        with caplog.at_level(logging.WARNING):
            orch._apply_state_update("invalid json")
        assert len(caplog.records) > 0, (
            "_apply_state_update swallowed exception with no log output"
        )

    def test_bg_state_update_exception_logged_not_swallowed(self, caplog):
        """Rule #1: _bg_state_update outer try/except must log failures."""
        import asyncio

        async def _run():
            orch = _make_orchestrator()
            # Force world_state session to raise
            mock_ws = AsyncMock()
            mock_ws.send = AsyncMock(side_effect=RuntimeError("agent crashed"))
            mock_ws.session_id = "test"
            orch.sessions["world_state"] = mock_ws

            with caplog.at_level(logging.WARNING):
                await orch._bg_state_update("test", "response")

            assert len(caplog.records) > 0, (
                "_bg_state_update swallowed RuntimeError with no log"
            )

        asyncio.get_event_loop().run_until_complete(_run())
