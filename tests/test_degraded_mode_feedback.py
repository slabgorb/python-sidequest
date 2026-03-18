"""Tests for degraded-mode feedback when media services are unavailable.

Story 8-27: Surface degraded-mode feedback when media deps missing
TDD RED phase — all tests should FAIL until implementation is done.

When media services (image generation, audio synthesis) are unavailable or
disabled, the system should gracefully degrade and provide explicit feedback
to the user about what features are unavailable and why.

Test groups:
  1. Orchestrator exposes a service_status dict tracking media availability
  2. UI surfaces degraded-mode indicators via SystemMessage in the narrative
  3. Game continues working with available features when media is degraded
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.orchestrator import Orchestrator
from sidequest.renderer.null import NullRenderer
from sidequest.ui.app import SidequestApp
from sidequest.ui.narrative import SystemMessage



# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_game_state() -> GameState:
    return GameState(
        characters=[
            Character(name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12),
        ],
        location="The village square",
        time_of_day="morning",
    )


def _make_orchestrator(
    *,
    renderer=None,
    audio_base_path: Path | None = None,
    genre_pack=None,
) -> Orchestrator:
    """Build an Orchestrator with controllable media dependencies."""
    return Orchestrator(
        state=_make_game_state(),
        renderer=renderer,
        genre_pack=genre_pack,
        audio_base_path=audio_base_path,
    )


# ===========================================================================
# Group 1: Orchestrator tracks service availability
# ===========================================================================


class TestOrchestratorServiceStatus:
    """Orchestrator must expose a service_status dict reporting media availability."""

    def test_service_status_exists(self):
        """Orchestrator should have a service_status property."""
        orch = _make_orchestrator()
        assert hasattr(orch, "service_status"), (
            "Orchestrator must expose service_status for UI consumption"
        )

    def test_service_status_reports_image_unavailable_when_null_renderer(self):
        """When using NullRenderer, image service should be marked unavailable."""
        orch = _make_orchestrator(renderer=NullRenderer())
        status = orch.service_status
        assert "image" in status
        assert status["image"]["available"] is False

    def test_service_status_reports_audio_unavailable_when_no_mixer(self):
        """When audio mixer is None, audio service should be marked unavailable."""
        orch = _make_orchestrator()
        assert orch.audio_mixer is None  # precondition
        status = orch.service_status
        assert "audio" in status
        assert status["audio"]["available"] is False

    def test_service_status_includes_reason_for_image(self):
        """Unavailable image service should include a human-readable reason."""
        orch = _make_orchestrator(renderer=NullRenderer())
        status = orch.service_status
        assert "reason" in status["image"]
        assert len(status["image"]["reason"]) > 0

    def test_service_status_includes_reason_for_audio(self):
        """Unavailable audio service should include a human-readable reason."""
        orch = _make_orchestrator()
        status = orch.service_status
        assert "reason" in status["audio"]
        assert len(status["audio"]["reason"]) > 0

    def test_service_status_image_available_with_real_renderer(self):
        """When a real (non-null) renderer is provided, image should be available."""
        mock_renderer = MagicMock()
        mock_renderer.name = "sdxl"
        orch = _make_orchestrator(renderer=mock_renderer)
        status = orch.service_status
        assert status["image"]["available"] is True

    def test_is_degraded_true_when_any_service_unavailable(self):
        """Orchestrator.is_degraded should be True when any service is down."""
        orch = _make_orchestrator(renderer=NullRenderer())
        assert orch.is_degraded is True

    def test_is_degraded_false_when_all_services_available(self):
        """Orchestrator.is_degraded should be False when all services work."""
        mock_renderer = MagicMock()
        mock_renderer.name = "sdxl"
        # Need both renderer and audio to be available for non-degraded
        orch = _make_orchestrator(renderer=mock_renderer)
        # Even without audio, if there's no genre pack audio config, audio
        # is "not configured" rather than "degraded". Only configured-but-failed
        # counts as degraded. So with a real renderer and no audio config,
        # is_degraded should be False.
        # Actually we need to test the specific scenario: renderer available,
        # no audio configured → not degraded.
        assert orch.is_degraded is False


# ===========================================================================
# Group 2: UI surfaces degraded-mode indicators
# ===========================================================================


class TestDegradedModeUIFeedback:
    """UI must show degraded-mode indicators when services are unavailable."""

    pytestmark = pytest.mark.asyncio

    async def test_app_shows_degraded_banner_on_mount(self):
        """When orchestrator is degraded, a system message should appear in narrative."""
        orch = MagicMock()
        orch.service_status = {
            "image": {"available": False, "reason": "No GPU detected"},
            "audio": {"available": False, "reason": "Audio not configured"},
        }
        orch.is_degraded = True
        orch.stop = AsyncMock()

        app = SidequestApp(
            game_state=_make_game_state(),
            orchestrator=orch,
        )
        async with app.run_test() as pilot:
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            # There should be at least one SystemMessage indicating degraded mode
            system_msgs = [
                child for child in narrative.children
                if isinstance(child, SystemMessage)
            ]
            degraded_msgs = [
                msg for msg in system_msgs
                if "degraded" in msg.renderable.lower()
                or "unavailable" in msg.renderable.lower()
                or "limited" in msg.renderable.lower()
            ]
            assert len(degraded_msgs) > 0, (
                "Narrative should contain a degraded-mode indicator message"
            )

    async def test_degraded_banner_mentions_image_when_image_unavailable(self):
        """Degraded-mode message should mention image generation when it's unavailable."""
        orch = MagicMock()
        orch.service_status = {
            "image": {"available": False, "reason": "No GPU detected"},
            "audio": {"available": True, "reason": ""},
        }
        orch.is_degraded = True
        orch.stop = AsyncMock()

        app = SidequestApp(
            game_state=_make_game_state(),
            orchestrator=orch,
        )
        async with app.run_test() as pilot:
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            all_text = " ".join(
                child.renderable if hasattr(child, "renderable") else ""
                for child in narrative.children
            )
            assert "image" in all_text.lower(), (
                "Degraded message should mention that image generation is unavailable"
            )

    async def test_degraded_banner_mentions_audio_when_audio_unavailable(self):
        """Degraded-mode message should mention audio when it's unavailable."""
        orch = MagicMock()
        orch.service_status = {
            "image": {"available": True, "reason": ""},
            "audio": {"available": False, "reason": "Mixer init failed"},
        }
        orch.is_degraded = True
        orch.stop = AsyncMock()

        app = SidequestApp(
            game_state=_make_game_state(),
            orchestrator=orch,
        )
        async with app.run_test() as pilot:
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            all_text = " ".join(
                child.renderable if hasattr(child, "renderable") else ""
                for child in narrative.children
            )
            assert "audio" in all_text.lower(), (
                "Degraded message should mention that audio is unavailable"
            )

    async def test_no_degraded_banner_when_all_services_available(self):
        """No degraded-mode indicator should appear when all services are working."""
        orch = MagicMock()
        orch.service_status = {
            "image": {"available": True, "reason": ""},
            "audio": {"available": True, "reason": ""},
        }
        orch.is_degraded = False
        orch.stop = AsyncMock()

        app = SidequestApp(
            game_state=_make_game_state(),
            orchestrator=orch,
        )
        async with app.run_test() as pilot:
            await pilot.pause()
            narrative = pilot.app.query_one("#narrative")
            system_msgs = [
                child for child in narrative.children
                if isinstance(child, SystemMessage)
            ]
            degraded_msgs = [
                msg for msg in system_msgs
                if "degraded" in msg.renderable.lower()
                or "unavailable" in msg.renderable.lower()
                or "limited" in msg.renderable.lower()
            ]
            assert len(degraded_msgs) == 0, (
                "No degraded-mode message should appear when all services are available"
            )


# ===========================================================================
# Group 3: Graceful continuation with available features
# ===========================================================================


class TestGracefulContinuation:
    """Game must continue working when media services are degraded."""

    @pytest.mark.asyncio
    async def test_image_panel_shows_text_fallback_when_renderer_degraded(self):
        """ImagePanel should show a text notice when image gen is unavailable."""
        from sidequest.ui.image_panel import ImagePanel

        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = pilot.app.query_one("#image-panel", ImagePanel)
            # When renderer is degraded, the panel should indicate it
            # rather than showing a generic "No scene image loaded" placeholder
            # This test checks that a degraded renderer triggers a distinct message
            panel.set_degraded(reason="No GPU detected")
            await pilot.pause()
            rendered = panel.render()
            assert "no gpu" in rendered.lower() or "unavailable" in rendered.lower(), (
                "ImagePanel should show degraded reason, not a generic placeholder"
            )

    @pytest.mark.asyncio
    async def test_image_panel_has_set_degraded_method(self):
        """ImagePanel should expose set_degraded() for orchestrator to call."""
        from sidequest.ui.image_panel import ImagePanel

        panel = ImagePanel()
        assert hasattr(panel, "set_degraded"), (
            "ImagePanel must have set_degraded method for degraded-mode display"
        )

    @pytest.mark.asyncio
    async def test_audio_status_shows_unavailable_when_degraded(self):
        """AudioStatus widget should show unavailable state when audio is degraded."""
        from sidequest.ui.audio_status import AudioStatus

        app = SidequestApp()
        async with app.run_test() as pilot:
            audio_widget = pilot.app.query_one("#audio-status", AudioStatus)
            audio_widget.set_degraded(reason="Audio mixer init failed")
            await pilot.pause()
            rendered = audio_widget.render()
            assert "unavailable" in rendered.lower() or "degraded" in rendered.lower(), (
                "AudioStatus should indicate degraded state"
            )

    @pytest.mark.asyncio
    async def test_audio_status_has_set_degraded_method(self):
        """AudioStatus should expose set_degraded() method."""
        from sidequest.ui.audio_status import AudioStatus

        widget = AudioStatus()
        assert hasattr(widget, "set_degraded"), (
            "AudioStatus must have set_degraded method"
        )

    @pytest.mark.asyncio
    async def test_command_input_still_works_when_degraded(self):
        """Player should still be able to input commands in degraded mode."""
        orch = MagicMock()
        orch.service_status = {
            "image": {"available": False, "reason": "No GPU"},
            "audio": {"available": False, "reason": "No audio"},
        }
        orch.is_degraded = True
        orch.handle_player_input = AsyncMock(return_value="The DM responds.")
        orch.stop = AsyncMock()
        orch.renderer = None
        orch.audio_snapshot.return_value = None

        app = SidequestApp(
            game_state=_make_game_state(),
            orchestrator=orch,
        )
        async with app.run_test() as pilot:
            # The app should still accept commands even when degraded
            from sidequest.ui.command_input import CommandInput

            cmd = pilot.app.query_one("#input-widget", CommandInput)
            assert cmd.display is True, (
                "Command input must remain visible in degraded mode"
            )

    def test_orchestrator_handle_input_works_without_renderer(self):
        """Orchestrator should handle input even with NullRenderer (no crash)."""
        orch = _make_orchestrator(renderer=NullRenderer())
        # service_status should be available without error
        status = orch.service_status
        assert isinstance(status, dict)
        # The game loop should not crash just because media is degraded
        assert orch.is_degraded is True
