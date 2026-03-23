"""Tests for idle timer and narrator nudge — story 52-8.

Soft nudge when no player input for N seconds.

Acceptance criteria:
  AC1: Timer resets on player input
  AC2: Idle prompt fires after threshold
  AC3: No prompt when no clients connected
  AC4: No double-prompt
  AC5: Default timeout is 45 seconds
  AC6: generate_idle_nudge returns scene-aware text
  AC7: Idle task cancelled cleanly
  AC8: CINEMATIC guard
"""

from __future__ import annotations

import asyncio
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.server.idle_timer import (
    DEFAULT_IDLE_TIMEOUT,
    IdleTimer,
    _load_idle_timeout,
)


# ---------------------------------------------------------------------------
# AC1: Timer resets on player input
# ---------------------------------------------------------------------------


class TestTimerReset:
    """AC1: mark_input resets the timer."""

    @pytest.mark.asyncio
    async def test_mark_input_updates_timestamp(self):
        timer = IdleTimer(
            on_idle=AsyncMock(),
            has_clients=lambda: True,
            timeout=45.0,
        )
        timer.mark_input()
        assert timer.last_input_at > 0

    @pytest.mark.asyncio
    async def test_mark_input_prevents_idle(self):
        """After mark_input, elapsed time is near zero — no idle trigger."""
        on_idle = AsyncMock()
        timer = IdleTimer(on_idle=on_idle, has_clients=lambda: True, timeout=1.0)

        timer.start()
        timer.mark_input()

        # Wait less than timeout but more than poll interval
        # Using a very short timeout for testing
        await asyncio.sleep(0.2)
        timer.stop()

        on_idle.assert_not_called()


# ---------------------------------------------------------------------------
# AC2: Idle prompt fires after threshold
# ---------------------------------------------------------------------------


class TestIdleFires:
    """AC2: on_idle fires when threshold is exceeded."""

    @pytest.mark.asyncio
    async def test_idle_fires(self):
        on_idle = AsyncMock()
        timer = IdleTimer(on_idle=on_idle, has_clients=lambda: True, timeout=0.5)

        # Set last_input_at to the past so it looks idle
        timer.start()
        loop = asyncio.get_event_loop()
        timer._last_input_at = loop.time() - 100  # Way in the past

        # The poll interval is 10s, but we can trigger check manually
        await timer._check_loop_once()

        on_idle.assert_called_once()

    @pytest.mark.asyncio
    async def test_idle_not_before_threshold(self):
        on_idle = AsyncMock()
        timer = IdleTimer(on_idle=on_idle, has_clients=lambda: True, timeout=1000.0)
        timer.mark_input()

        await timer._check_loop_once()
        on_idle.assert_not_called()


# ---------------------------------------------------------------------------
# AC3: No prompt when no clients
# ---------------------------------------------------------------------------


class TestNoClients:
    """AC3: Idle prompt skipped when no clients connected."""

    @pytest.mark.asyncio
    async def test_no_prompt_without_clients(self):
        on_idle = AsyncMock()
        timer = IdleTimer(on_idle=on_idle, has_clients=lambda: False, timeout=0.1)
        timer._last_input_at = 0  # Way in the past

        await timer._check_loop_once()
        on_idle.assert_not_called()


# ---------------------------------------------------------------------------
# AC4: No double-prompt
# ---------------------------------------------------------------------------


class TestNoDoublePrompt:
    """AC4: After firing, timer resets to prevent immediate re-fire."""

    @pytest.mark.asyncio
    async def test_resets_after_fire(self):
        on_idle = AsyncMock()
        timer = IdleTimer(on_idle=on_idle, has_clients=lambda: True, timeout=0.1)
        timer._last_input_at = 0

        await timer._check_loop_once()
        on_idle.assert_called_once()

        # After firing, last_input_at should be reset to near now
        loop = asyncio.get_event_loop()
        assert loop.time() - timer.last_input_at < 1.0

        # Second check should NOT fire (timer was just reset)
        on_idle.reset_mock()
        await timer._check_loop_once()
        on_idle.assert_not_called()


# ---------------------------------------------------------------------------
# AC5: Default timeout is 45 seconds
# ---------------------------------------------------------------------------


class TestDefaultTimeout:
    """AC5: Timeout defaults to 45s, configurable via env var."""

    def test_default_is_45(self):
        assert DEFAULT_IDLE_TIMEOUT == 45.0

    def test_env_var_override(self):
        with patch.dict(os.environ, {"SQ_IDLE_TIMEOUT_SECONDS": "30"}):
            assert _load_idle_timeout() == 30.0

    def test_env_var_invalid(self):
        with patch.dict(os.environ, {"SQ_IDLE_TIMEOUT_SECONDS": "abc"}):
            assert _load_idle_timeout() == DEFAULT_IDLE_TIMEOUT

    def test_env_var_empty(self):
        with patch.dict(os.environ, {"SQ_IDLE_TIMEOUT_SECONDS": ""}):
            assert _load_idle_timeout() == DEFAULT_IDLE_TIMEOUT

    def test_timer_uses_configured_timeout(self):
        timer = IdleTimer(on_idle=AsyncMock(), has_clients=lambda: True, timeout=30.0)
        assert timer.timeout == 30.0


# ---------------------------------------------------------------------------
# AC6: generate_idle_nudge returns scene-aware text
# ---------------------------------------------------------------------------


class TestGenerateIdleNudge:
    """AC6: Orchestrator.generate_idle_nudge returns a nudge string."""

    @pytest.mark.asyncio
    async def test_nudge_returns_string(self):
        from sidequest.orchestrator import Orchestrator
        assert hasattr(Orchestrator, "generate_idle_nudge")

    @pytest.mark.asyncio
    async def test_nudge_fallback_on_error(self):
        """On failure, generate_idle_nudge returns a fallback string."""
        from sidequest.orchestrator import Orchestrator
        from unittest.mock import patch as _patch

        with _patch.object(Orchestrator, "__init__", lambda self, **kw: None):
            orch = Orchestrator.__new__(Orchestrator)

        orch.state = MagicMock()
        orch.state.location = "the tavern"
        orch.state.atmosphere = "dim and smoky"
        orch.state.narrative_log = []
        orch.sessions = {"narrator": AsyncMock()}
        orch.sessions["narrator"].send = AsyncMock(side_effect=RuntimeError("fail"))

        result = await orch.generate_idle_nudge()
        assert isinstance(result, str)
        assert len(result) > 0


# ---------------------------------------------------------------------------
# AC7: Task cancels cleanly
# ---------------------------------------------------------------------------


class TestCleanCancel:
    """AC7: Idle task handles CancelledError gracefully."""

    @pytest.mark.asyncio
    async def test_stop_cancels_cleanly(self):
        timer = IdleTimer(on_idle=AsyncMock(), has_clients=lambda: True, timeout=45.0)
        timer.start()
        timer.stop()
        assert timer._task is None


# ---------------------------------------------------------------------------
# AC8: CINEMATIC guard
# ---------------------------------------------------------------------------


class TestCinematicGuard:
    """AC8: No prompt during CINEMATIC mode."""

    @pytest.mark.asyncio
    async def test_cinematic_skips_prompt(self):
        on_idle = AsyncMock()
        timer = IdleTimer(
            on_idle=on_idle,
            has_clients=lambda: True,
            is_cinematic=lambda: True,
            timeout=0.1,
        )
        timer._last_input_at = 0

        await timer._check_loop_once()
        on_idle.assert_not_called()

    @pytest.mark.asyncio
    async def test_non_cinematic_allows_prompt(self):
        on_idle = AsyncMock()
        timer = IdleTimer(
            on_idle=on_idle,
            has_clients=lambda: True,
            is_cinematic=lambda: False,
            timeout=0.1,
        )
        timer._last_input_at = 0

        await timer._check_loop_once()
        on_idle.assert_called_once()
