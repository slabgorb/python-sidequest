"""Tests for Renderer Pipeline — Orchestrator emits StageCues to RenderQueue to ImagePanel.

Story 7-10: Renderer pipeline hookup (5 pts)
TDD RED — all tests should fail until implementation exists.

The pipeline connects three existing systems:
  Orchestrator → SceneInterpreter → StageCue → RenderQueue → ImagePanel

Acceptance criteria:
  AC1: Orchestrator emits StageCues after narrator responses
  AC2: StageCues flow through RenderQueue
  AC3: ImagePanel displays rendered images from queue
  AC4: Pipeline handles missing/failed renders gracefully
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch


import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.orchestrator import Orchestrator
from sidequest.renderer.models import RenderResult, RenderTier, StageCue
from sidequest.renderer.null import NullRenderer
from sidequest.renderer.queue import CachedRenderQueue, RenderQueue
from sidequest.scene_interpreter import SceneInterpreter
from sidequest.ui.image_panel import ImagePanel


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_game_state() -> GameState:
    """Create a GameState with a test party for pipeline tests."""
    return GameState(
        characters=[
            Character(
                name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12
            ),
        ],
        location="The crossroads outside a small village",
        time_of_day="dusk",
    )


def make_stage_cue(**overrides) -> StageCue:
    """Create a StageCue with sensible defaults."""
    defaults = {
        "tier": RenderTier.SCENE_ILLUSTRATION,
        "subject": "A dark cavern with flickering torchlight",
        "mood": "tense",
        "location": "underground cavern",
    }
    defaults.update(overrides)
    return StageCue(**defaults)


def make_render_result(
    cue: StageCue | None = None, image_path: Path | None = None
) -> RenderResult:
    """Create a RenderResult with sensible defaults."""
    if cue is None:
        cue = make_stage_cue()
    return RenderResult(
        image_path=image_path or Path("/dev/null"),
        width=512,
        height=512,
        generation_time_ms=100,
        tier=cue.tier,
        cue=cue,
        worker="test",
    )


# ---------------------------------------------------------------------------
# AC1: Orchestrator emits StageCues after narrator responses
# ---------------------------------------------------------------------------


class TestOrchestratorEmitsStageCues:
    """Orchestrator must emit StageCues to the RenderQueue after narrator responses."""

    def test_orchestrator_has_scene_interpreter(self):
        """Orchestrator should have a SceneInterpreter for extracting visual cues."""
        state = make_game_state()
        orch = Orchestrator(state)
        assert hasattr(orch, "scene_interpreter")
        assert isinstance(orch.scene_interpreter, SceneInterpreter)

    def test_orchestrator_has_render_queue(self):
        """Orchestrator should have a RenderQueue when a renderer is provided."""
        state = make_game_state()
        renderer = NullRenderer()
        orch = Orchestrator(state, renderer=renderer)
        assert hasattr(orch, "render_queue")
        assert isinstance(orch.render_queue, (RenderQueue, CachedRenderQueue))

    def test_orchestrator_no_render_queue_without_renderer(self):
        """Orchestrator should have no RenderQueue when no renderer is given."""
        state = make_game_state()
        orch = Orchestrator(state)
        assert orch.render_queue is None

    @patch("sidequest.orchestrator.should_generate", return_value=True)
    @patch("sidequest.orchestrator.ClaudeAgent")
    def test_handle_player_input_emits_stage_cues(self, mock_agent_cls, _mock_sg):
        """After a narrator response, orchestrator should emit StageCues to the queue."""
        narrator_response = (
            "You enter the ancient temple. Fog rolls in from the doorway."
        )
        mock_agent = MagicMock()
        mock_agent.send = AsyncMock(return_value=narrator_response)
        mock_agent.session_id = "test-session-id"
        mock_agent_cls.return_value = mock_agent

        state = make_game_state()
        renderer = NullRenderer()
        orch = Orchestrator(state, renderer=renderer)
        # Replace agents with mocks
        for name in orch.sessions:
            orch.sessions[name] = mock_agent

        # Mock the render_queue.submit to track calls
        orch.render_queue = MagicMock()
        orch.render_queue.submit = AsyncMock()
        orch.sync_pipeline = True

        asyncio.run(orch.handle_player_input("I walk into the temple"))

        # Should have called submit at least once with a StageCue
        orch.render_queue.submit.assert_called()
        submitted_cue = orch.render_queue.submit.call_args[0][0]
        assert isinstance(submitted_cue, StageCue)

    @patch("sidequest.orchestrator.ClaudeAgent")
    def test_no_cues_emitted_for_dialogue_only(self, mock_agent_cls):
        """Pure dialogue responses should not emit StageCues."""
        narrator_response = '"Hello there," says the innkeeper.'
        mock_agent = MagicMock()
        mock_agent.send = AsyncMock(return_value=narrator_response)
        mock_agent.session_id = "test-session-id"
        mock_agent_cls.return_value = mock_agent

        state = make_game_state()
        renderer = NullRenderer()
        orch = Orchestrator(state, renderer=renderer)
        for name in orch.sessions:
            orch.sessions[name] = mock_agent

        orch.render_queue = MagicMock()
        orch.render_queue.submit = AsyncMock()
        orch.sync_pipeline = True

        asyncio.run(orch.handle_player_input("I talk to the innkeeper"))

        # SceneInterpreter returns [] for dialogue-only → no submit calls
        orch.render_queue.submit.assert_not_called()

    @patch("sidequest.orchestrator.should_generate", return_value=True)
    @patch("sidequest.orchestrator.ClaudeAgent")
    def test_multiple_cues_emitted_for_complex_scene(self, mock_agent_cls, _mock_sg):
        """A scene with multiple visual elements should emit multiple StageCues."""
        narrator_response = (
            "You enter the grand hall. A tall woman in dark armor draws her sword. "
            "Arcane energy shimmers around the blade."
        )
        mock_agent = MagicMock()
        mock_agent.send = AsyncMock(return_value=narrator_response)
        mock_agent.session_id = "test-session-id"
        mock_agent_cls.return_value = mock_agent

        state = make_game_state()
        renderer = NullRenderer()
        orch = Orchestrator(state, renderer=renderer)
        for name in orch.sessions:
            orch.sessions[name] = mock_agent

        submitted_cues: list[StageCue] = []
        orch.render_queue = MagicMock()

        async def _track_submit(cue):
            submitted_cues.append(cue)

        orch.render_queue.submit = AsyncMock(side_effect=_track_submit)
        orch.sync_pipeline = True

        asyncio.run(orch.handle_player_input("I approach the hall"))

        assert len(submitted_cues) >= 1, (
            "Should emit at least one StageCue for a complex scene"
        )


# ---------------------------------------------------------------------------
# AC2: StageCues flow through RenderQueue
# ---------------------------------------------------------------------------


class TestStageCueFlowThroughQueue:
    """StageCues submitted to RenderQueue must be processed by the renderer."""

    @pytest.mark.asyncio
    async def test_submit_cue_triggers_render(self):
        """A submitted StageCue should eventually be rendered."""
        renderer = NullRenderer()
        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        queue = RenderQueue(renderer, on_complete)
        await queue.start()

        cue = make_stage_cue()
        await queue.submit(cue)

        # Give the worker time to process
        await asyncio.sleep(0.1)
        await queue.stop()

        assert len(results) == 1
        assert results[0].cue == cue

    @pytest.mark.asyncio
    async def test_multiple_cues_processed_in_order(self):
        """Multiple StageCues should be processed in FIFO order."""
        renderer = NullRenderer()
        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        queue = RenderQueue(renderer, on_complete)
        await queue.start()

        cue1 = make_stage_cue(subject="first scene")
        cue2 = make_stage_cue(subject="second scene")
        cue3 = make_stage_cue(subject="third scene")

        await queue.submit(cue1)
        await queue.submit(cue2)
        await queue.submit(cue3)

        await asyncio.sleep(0.2)
        await queue.stop()

        assert len(results) == 3
        assert results[0].cue.subject == "first scene"
        assert results[1].cue.subject == "second scene"
        assert results[2].cue.subject == "third scene"

    @pytest.mark.asyncio
    async def test_on_complete_callback_receives_render_result(self):
        """The on_complete callback must receive a valid RenderResult."""
        renderer = NullRenderer()
        callback_results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            callback_results.append(result)

        queue = RenderQueue(renderer, on_complete)
        await queue.start()

        cue = make_stage_cue(tier=RenderTier.LANDSCAPE, subject="Mountains at dawn")
        await queue.submit(cue)

        await asyncio.sleep(0.1)
        await queue.stop()

        assert len(callback_results) == 1
        result = callback_results[0]
        assert isinstance(result, RenderResult)
        assert result.tier == RenderTier.LANDSCAPE
        assert result.cue.subject == "Mountains at dawn"

    @pytest.mark.asyncio
    async def test_orchestrator_wires_queue_on_complete_to_image_panel(self):
        """The orchestrator's RenderQueue on_complete should feed the ImagePanel."""
        state = make_game_state()
        renderer = NullRenderer()
        orch = Orchestrator(state, renderer=renderer)

        # The orchestrator must wire the queue callback to update the image panel
        assert hasattr(orch, "render_queue")
        assert orch.render_queue is not None

        # The on_complete callback should exist and be callable
        assert orch.render_queue._on_complete is not None


# ---------------------------------------------------------------------------
# AC3: ImagePanel displays rendered images from queue
# ---------------------------------------------------------------------------


class TestImagePanelDisplaysFromQueue:
    """ImagePanel must accept and display RenderResults from the queue pipeline."""

    def test_display_render_result_updates_state(self):
        """ImagePanel.display_render_result should update has_image state."""
        panel = ImagePanel()
        cue = make_stage_cue(subject="A dark forest clearing")

        # Create a result with a real (but tiny) PNG image
        png_header = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(png_header)
            tmp_path = Path(f.name)

        try:
            result = make_render_result(cue=cue, image_path=tmp_path)
            panel.display_render_result(result)
            assert panel.has_image is True
            assert "A dark forest clearing" in panel.current_description
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_display_render_result_uses_cue_subject_as_description(self):
        """The cue subject should become the fallback description."""
        panel = ImagePanel()
        cue = make_stage_cue(subject="Torchlit dungeon corridor")

        png_header = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(png_header)
            tmp_path = Path(f.name)

        try:
            result = make_render_result(cue=cue, image_path=tmp_path)
            panel.display_render_result(result)
            assert "Torchlit dungeon corridor" in panel.current_description
        finally:
            tmp_path.unlink(missing_ok=True)

    @pytest.mark.asyncio
    async def test_end_to_end_queue_to_panel(self):
        """Full pipeline: StageCue → RenderQueue → on_complete → ImagePanel."""
        panel = ImagePanel()
        renderer = NullRenderer()

        async def on_complete(result: RenderResult) -> None:
            panel.display_render_result(result)

        queue = RenderQueue(renderer, on_complete)
        await queue.start()

        cue = make_stage_cue(subject="Ancient ruins")
        await queue.submit(cue)

        await asyncio.sleep(0.1)
        await queue.stop()

        # NullRenderer produces /dev/null path which won't load as image,
        # callback was invoked but description cleared on failed load
        assert panel.current_description == ""
        assert panel.has_image is False


# ---------------------------------------------------------------------------
# AC4: Pipeline handles missing/failed renders gracefully
# ---------------------------------------------------------------------------


class TestPipelineGracefulFailure:
    """The pipeline must handle errors without crashing."""

    @pytest.mark.asyncio
    async def test_render_failure_does_not_crash_queue(self):
        """If a renderer raises, the queue should continue processing."""
        renderer = AsyncMock(spec=NullRenderer)
        call_count = 0

        async def flaky_render(cue: StageCue) -> RenderResult:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise RuntimeError("GPU exploded")
            return RenderResult(
                image_path=Path("/dev/null"),
                width=0,
                height=0,
                generation_time_ms=0,
                tier=cue.tier,
                cue=cue,
                worker="test",
            )

        renderer.render = flaky_render
        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        queue = RenderQueue(renderer, on_complete)
        await queue.start()

        # First cue will fail, second should succeed
        await queue.submit(make_stage_cue(subject="fail"))
        await queue.submit(make_stage_cue(subject="succeed"))

        await asyncio.sleep(0.2)
        await queue.stop()

        assert len(results) == 1
        assert results[0].cue.subject == "succeed"

    @pytest.mark.asyncio
    async def test_on_complete_failure_does_not_crash_queue(self):
        """If on_complete callback raises, the queue should continue."""
        renderer = NullRenderer()
        call_count = 0
        results: list[RenderResult] = []

        async def flaky_callback(result: RenderResult) -> None:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ValueError("Panel update failed")
            results.append(result)

        queue = RenderQueue(renderer, flaky_callback)
        await queue.start()

        await queue.submit(make_stage_cue(subject="first"))
        await queue.submit(make_stage_cue(subject="second"))

        await asyncio.sleep(0.2)
        await queue.stop()

        assert len(results) == 1
        assert results[0].cue.subject == "second"

    def test_image_panel_handles_missing_file(self):
        """ImagePanel should handle a RenderResult pointing to a nonexistent file."""
        panel = ImagePanel()
        cue = make_stage_cue(subject="Missing scene")
        result = make_render_result(cue=cue, image_path=Path("/nonexistent/image.png"))

        # Should not raise
        panel.display_render_result(result)
        # Image should not be displayed, but description should be set
        assert panel.has_image is False

    def test_image_panel_handles_invalid_image_data(self):
        """ImagePanel should reject non-image data gracefully."""
        panel = ImagePanel()
        cue = make_stage_cue(subject="Corrupted image")

        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(b"not a real image file at all")
            tmp_path = Path(f.name)

        try:
            result = make_render_result(cue=cue, image_path=tmp_path)
            panel.display_render_result(result)
            assert panel.has_image is False
        finally:
            tmp_path.unlink(missing_ok=True)

    @patch("sidequest.orchestrator.ClaudeAgent")
    def test_orchestrator_handles_no_renderer_gracefully(self, mock_agent_cls):
        """Orchestrator should work fine when no renderer is configured."""
        mock_agent = MagicMock()
        mock_agent.send = AsyncMock(return_value="You enter the dark cave. Shadows flicker.")
        mock_agent.session_id = "test-session-id"
        mock_agent_cls.return_value = mock_agent

        state = make_game_state()
        orch = Orchestrator(state)  # No renderer
        for name in orch.sessions:
            orch.sessions[name] = mock_agent

        # Should not raise even with no render_queue
        response = asyncio.run(orch.handle_player_input("I enter the cave"))
        assert isinstance(response, str)

    @patch("sidequest.orchestrator.ClaudeAgent")
    def test_orchestrator_survives_scene_interpreter_error(self, mock_agent_cls):
        """If SceneInterpreter throws, the orchestrator should still return a response."""
        mock_agent = MagicMock()
        mock_agent.send = AsyncMock(return_value="The dragon roars.")
        mock_agent.session_id = "test-session-id"
        mock_agent_cls.return_value = mock_agent

        state = make_game_state()
        renderer = NullRenderer()
        orch = Orchestrator(state, renderer=renderer)
        for name in orch.sessions:
            orch.sessions[name] = mock_agent

        # Sabotage the scene interpreter
        orch.scene_interpreter = MagicMock()
        orch.scene_interpreter.interpret = MagicMock(
            side_effect=RuntimeError("Parse error")
        )

        # Should not raise — response still returned
        response = asyncio.run(orch.handle_player_input("Attack!"))
        assert response == "The dragon roars."

    @pytest.mark.asyncio
    async def test_queue_stop_with_pending_cues(self):
        """Stopping the queue with pending cues should not raise."""
        renderer = NullRenderer()
        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        queue = RenderQueue(renderer, on_complete)
        await queue.start()

        # Submit several cues but stop immediately
        for i in range(5):
            await queue.submit(make_stage_cue(subject=f"scene {i}"))

        await queue.stop()  # Should not raise
