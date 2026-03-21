"""Tests for Story 8-28: Replace silent except-pass patterns.

Silent except-pass patterns swallow errors without logging or user feedback.
These tests verify that after the fix, error information is surfaced
via logging, user-visible messages, or both — the parrot is no longer
merely resting, it is PROPERLY REPORTED AS DECEASED.

TDD RED — all tests should fail until implementation replaces the silent patterns.
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.state import GameState
from sidequest.game.character import Character


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_game_state() -> GameState:
    """Create a minimal GameState for testing."""
    return GameState(
        characters=[
            Character(
                name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12
            ),
        ],
        location="Test Tavern",
        time_of_day="noon",
    )



def make_minimal_genre_pack_with_audio():
    """Create a minimal GenrePack with audio configured for testing."""
    from pathlib import Path
    from sidequest.genre.models import (
        GenrePack, PackMeta, Lore, RulesConfig, PromptExtensions, 
        AudioConfig
    )
    
    return GenrePack(
        meta=PackMeta(
            name="Test Genre",
            version="1.0.0",
            description="Test",
        ),
        lore=Lore(world_name="Test World"),
        rules=RulesConfig(),
        prompts=PromptExtensions(
            narrator="",
            combat="",
            npc="",
            world_state="",
        ),
        audio=AudioConfig(
            mood_tracks={"test": []},  # Enable audio configuration
        ),
    )

# ---------------------------------------------------------------------------
# 1. display_scene_cues — main.py:50
#    Silent `except Exception: pass` swallows SceneInterpreter failures
# ---------------------------------------------------------------------------


class TestDisplaySceneCuesErrorHandling:
    """display_scene_cues must log errors, not silently swallow them."""

    def test_interpret_error_is_logged(self, caplog: pytest.LogCaptureFixture) -> None:
        """When SceneInterpreter.interpret raises, it should be logged."""
        from sidequest.main import display_scene_cues

        mock_interpreter = MagicMock()
        mock_interpreter.interpret.side_effect = RuntimeError("interpret failed")
        state = make_game_state()

        with caplog.at_level(logging.WARNING):
            display_scene_cues("some narration", mock_interpreter, state)

        assert any(
            "interpret failed" in record.message or "scene" in record.message.lower()
            for record in caplog.records
        ), (
            "Expected a warning log when SceneInterpreter fails, "
            f"but got: {[r.message for r in caplog.records]}"
        )

    def test_interpret_error_does_not_crash(self) -> None:
        """display_scene_cues should still not crash — but it MUST log."""
        from sidequest.main import display_scene_cues

        mock_interpreter = MagicMock()
        mock_interpreter.interpret.side_effect = ValueError("bad data")
        state = make_game_state()

        # Should not raise
        display_scene_cues("narration", mock_interpreter, state)


# ---------------------------------------------------------------------------
# 2. Orchestrator AudioMixer init — orchestrator.py:377
#    Silent fallback to None without logging
# ---------------------------------------------------------------------------


class TestOrchestratorAudioMixerErrorHandling:
    """AudioMixer init failure must be logged, not silently set to None."""

    def test_audio_mixer_init_failure_is_logged(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """When AudioMixer() raises, orchestrator should log the failure."""
        from sidequest.orchestrator import Orchestrator

        state = make_game_state()

        with (
            patch(
                "sidequest.audio.mixer.AudioMixer.__init__",
                side_effect=RuntimeError("mixer init failed"),
            ),
            caplog.at_level(logging.WARNING),
        ):
            try:
                orch = Orchestrator(
                    state=state,
                    genre_pack=make_minimal_genre_pack_with_audio(),
                    audio_base_path=Path(tempfile.gettempdir()),
                )
            except Exception:
                pass  # Construction may fail for other reasons in test

        assert any(
            "mixer" in record.message.lower() or "audio" in record.message.lower()
            for record in caplog.records
        ), (
            "Expected a warning log when AudioMixer init fails, "
            f"but got: {[r.message for r in caplog.records]}"
        )


# ---------------------------------------------------------------------------
# 3. Orchestrator.stop — orchestrator.py:490
#    Silent `except Exception: pass` during renderer.shutdown()
# ---------------------------------------------------------------------------


class TestOrchestratorStopErrorHandling:
    """Renderer shutdown errors in Orchestrator.stop must be logged."""

    @pytest.mark.asyncio
    async def test_renderer_shutdown_error_is_logged(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """When renderer.shutdown() raises during stop(), it should be logged."""
        from sidequest.orchestrator import Orchestrator

        orch = MagicMock(spec=Orchestrator)
        orch.renderer = MagicMock()
        orch.renderer.shutdown = AsyncMock(
            side_effect=RuntimeError("renderer crash on shutdown")
        )
        orch.audio_queue = None
        orch.audio_mixer = None
        orch._progression_events = []

        with caplog.at_level(logging.WARNING):
            await Orchestrator.stop(orch)

        assert any(
            "renderer" in record.message.lower()
            or "shutdown" in record.message.lower()
            for record in caplog.records
        ), (
            "Expected a warning log when renderer shutdown fails, "
            f"but got: {[r.message for r in caplog.records]}"
        )


# ---------------------------------------------------------------------------
# 4. SidequestApp._render_scene_images — ui/app.py:299
#    Silent `except Exception: return` when scene interpretation fails
# ---------------------------------------------------------------------------


class TestAppSceneInterpretErrorHandling:
    """Scene interpretation failures must be logged, not silently returned."""

    @pytest.mark.asyncio
    async def test_scene_interpret_error_is_logged(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """When scene_interpreter.interpret raises, it should be logged."""
        from sidequest.ui.app import SidequestApp

        app = MagicMock(spec=SidequestApp)
        app.game_state = make_game_state()
        app.orchestrator = MagicMock()
        app.orchestrator.scene_interpreter = MagicMock()
        app.orchestrator.scene_interpreter.interpret.side_effect = RuntimeError(
            "interpretation boom"
        )
        app.orchestrator.renderer = MagicMock()

        with caplog.at_level(logging.WARNING):
            await SidequestApp._render_scene_images(app, "test narration")

        assert any(
            "interpret" in record.message.lower()
            or "scene" in record.message.lower()
            for record in caplog.records
        ), (
            "Expected a warning log when scene interpretation fails, "
            f"but got: {[r.message for r in caplog.records]}"
        )


# ---------------------------------------------------------------------------
# 5. SidequestApp._render_scene_images — ui/app.py:307
#    Silent `except Exception: panel.loading = False` when render fails
# ---------------------------------------------------------------------------


class TestAppRenderErrorHandling:
    """Render failures must be logged, not just silently reset loading state."""

    @pytest.mark.asyncio
    async def test_render_error_is_logged(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """When renderer.render raises, it should be logged."""
        from sidequest.ui.app import SidequestApp

        mock_cue = MagicMock()
        app = MagicMock(spec=SidequestApp)
        app.game_state = make_game_state()
        app.orchestrator = MagicMock()
        app.orchestrator.scene_interpreter = MagicMock()
        app.orchestrator.scene_interpreter.interpret.return_value = [mock_cue]
        app.orchestrator.renderer = MagicMock()
        app.orchestrator.renderer.render = AsyncMock(
            side_effect=RuntimeError("render failed")
        )
        mock_panel = MagicMock()
        app.query_one.return_value = mock_panel

        with caplog.at_level(logging.WARNING):
            await SidequestApp._render_scene_images(app, "test narration")

        assert any(
            "render" in record.message.lower()
            for record in caplog.records
        ), (
            "Expected a warning log when render fails, "
            f"but got: {[r.message for r in caplog.records]}"
        )


# ---------------------------------------------------------------------------
# 6. SidequestApp._hide_thinking — ui/app.py:347
#    Silent `except Exception: pass`
# ---------------------------------------------------------------------------


class TestHideThinkingErrorHandling:
    """_hide_thinking must log when widget query fails unexpectedly."""

    def test_hide_thinking_unexpected_error_is_logged(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """When query_one raises something other than NoMatches, it should log."""
        from sidequest.ui.app import SidequestApp

        app = MagicMock(spec=SidequestApp)
        # Simulate an unexpected error (not a normal "widget not found")
        app.query_one.side_effect = RuntimeError("unexpected DOM error")

        with caplog.at_level(logging.WARNING):
            SidequestApp._hide_thinking(app)

        # For Textual NoMatches, silence is fine.
        # For unexpected errors, we expect logging.
        assert any(
            "thinking" in record.message.lower()
            or "hide" in record.message.lower()
            or "unexpected" in record.message.lower()
            for record in caplog.records
        ), (
            "Expected a warning log for unexpected errors in _hide_thinking, "
            f"but got: {[r.message for r in caplog.records]}"
        )


# ---------------------------------------------------------------------------
# 7. MediaWorker.stop — media/worker.py:140
#    Silent `except (WorkerError, Exception): pass` during graceful shutdown
# ---------------------------------------------------------------------------


class TestMediaWorkerStopErrorHandling:
    """Graceful shutdown errors should be logged at debug level."""

    @pytest.mark.asyncio
    async def test_graceful_shutdown_error_is_logged(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """When graceful shutdown request fails, it should be logged."""
        from sidequest.media.worker import MediaWorker
        from sidequest.media.protocol import WorkerStatus

        worker = MagicMock(spec=MediaWorker)
        worker._status = WorkerStatus.READY
        worker._process = MagicMock()
        worker._process.wait = AsyncMock()
        worker._send_raw = AsyncMock(
            side_effect=RuntimeError("send failed during shutdown")
        )
        worker._kill = AsyncMock()
        worker._name = "test-worker"

        with caplog.at_level(logging.DEBUG):
            await MediaWorker.stop(worker)

        assert any(
            "shutdown" in record.message.lower()
            or "graceful" in record.message.lower()
            or "stop" in record.message.lower()
            for record in caplog.records
        ), (
            "Expected a debug log when graceful shutdown fails, "
            f"but got: {[r.message for r in caplog.records]}"
        )


# ---------------------------------------------------------------------------
# 8. SidequestTestHarness.get_visible_panel_ids — testing/harness.py:162
#    Silent `except Exception: pass` for widget queries
# ---------------------------------------------------------------------------


class TestHarnessVisiblePanelsErrorHandling:
    """get_visible_panel_ids should log unexpected widget query failures."""

    def test_unexpected_query_error_is_logged(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """When a widget query fails unexpectedly, it should be logged."""
        from sidequest.testing.harness import SidequestTestHarness

        harness = MagicMock(spec=SidequestTestHarness)
        harness.app = MagicMock()
        harness.app.query_one.side_effect = RuntimeError("DOM exploded")

        with caplog.at_level(logging.DEBUG):
            result = SidequestTestHarness.get_visible_panel_ids(harness)

        # Should still return a set (possibly empty), not crash
        assert isinstance(result, set)

        assert any(
            "panel" in record.message.lower()
            or "query" in record.message.lower()
            or "widget" in record.message.lower()
            for record in caplog.records
        ), (
            "Expected a debug log when widget query fails, "
            f"but got: {[r.message for r in caplog.records]}"
        )
