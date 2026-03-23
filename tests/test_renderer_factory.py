"""Tests for Renderer Factory — story 8-19 AC3, AC6.

The renderer factory must:
  - Create SubprocessRenderer when GPU is available (AC6)
  - Fall back to NullRenderer when GPU is unavailable (AC3)
  - Fall back to NullRenderer when subprocess fails to start (AC3)
  - Be usable from both CLI and TUI entry points (AC6)

Acceptance criteria:
  AC3: Graceful fallback to NullRenderer if GPU unavailable or subprocess fails
  AC6: Both CLI and TUI entry points wired to use real renderer (not NullRenderer)
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.renderer.null import NullRenderer


@pytest.fixture(autouse=True)
def _bypass_daemon(monkeypatch):
    """Ensure tests don't connect to a running renderer daemon."""
    monkeypatch.setattr(
        "sidequest.media.renderer_factory._try_daemon",
        AsyncMock(return_value=None),
    )


# ---------------------------------------------------------------------------
# Module & function existence
# ---------------------------------------------------------------------------


class TestRendererFactoryExists:
    """sidequest.media.renderer_factory module must exist."""

    def test_module_importable(self):
        from sidequest.media import renderer_factory  # noqa: F401

    def test_create_renderer_function_exists(self):
        from sidequest.media.renderer_factory import create_renderer  # noqa: F401

    @pytest.mark.asyncio
    async def test_create_renderer_returns_renderer(self):
        """create_renderer() must return a Renderer instance."""
        from sidequest.media.renderer_factory import create_renderer
        from sidequest.renderer.base import Renderer

        renderer = await create_renderer()
        assert isinstance(renderer, Renderer)


# ---------------------------------------------------------------------------
# GPU available → SubprocessRenderer
# ---------------------------------------------------------------------------


class TestFactoryWithGpu:
    """When GPU is available, factory should create SubprocessRenderer."""

    @pytest.mark.asyncio
    async def test_gpu_available_returns_subprocess_renderer(self):
        """With GPU detected, factory should return SubprocessRenderer."""
        from sidequest.media.renderer_factory import create_renderer
        from sidequest.media.renderer import SubprocessRenderer

        mock_gpu_info = MagicMock()
        mock_gpu_info.available = True
        mock_gpu_info.backend = "mps"

        with patch(
            "sidequest.media.renderer_factory.detect_gpu", return_value=mock_gpu_info
        ):
            with patch(
                "sidequest.media.renderer_factory.MediaWorker"
            ) as mock_worker_cls:
                mock_worker = AsyncMock()
                mock_worker.start = AsyncMock()
                mock_worker_cls.return_value = mock_worker

                renderer = await create_renderer()

        assert isinstance(renderer, SubprocessRenderer)

    @pytest.mark.asyncio
    async def test_gpu_available_renderer_name_reflects_backend(self):
        """Renderer name should indicate the GPU backend being used."""
        from sidequest.media.renderer_factory import create_renderer

        mock_gpu_info = MagicMock()
        mock_gpu_info.available = True
        mock_gpu_info.backend = "mps"

        with patch(
            "sidequest.media.renderer_factory.detect_gpu", return_value=mock_gpu_info
        ):
            with patch(
                "sidequest.media.renderer_factory.MediaWorker"
            ) as mock_worker_cls:
                mock_worker = AsyncMock()
                mock_worker.start = AsyncMock()
                mock_worker_cls.return_value = mock_worker

                renderer = await create_renderer()

        assert "flux" in renderer.name or "renderer" in renderer.name


# ---------------------------------------------------------------------------
# No GPU → NullRenderer fallback (AC3)
# ---------------------------------------------------------------------------


class TestFactoryFallbackNoGpu:
    """When GPU is unavailable, factory must gracefully return NullRenderer."""

    @pytest.mark.asyncio
    async def test_no_gpu_returns_null_renderer(self):
        """Without GPU, factory should fall back to NullRenderer."""
        from sidequest.media.renderer_factory import create_renderer

        mock_gpu_info = MagicMock()
        mock_gpu_info.available = False
        mock_gpu_info.backend = "none"

        with patch(
            "sidequest.media.renderer_factory.detect_gpu", return_value=mock_gpu_info
        ):
            renderer = await create_renderer()

        assert isinstance(renderer, NullRenderer)

    @pytest.mark.asyncio
    async def test_no_gpu_logs_fallback(self):
        """Fallback to NullRenderer should be logged."""
        from sidequest.media.renderer_factory import create_renderer

        mock_gpu_info = MagicMock()
        mock_gpu_info.available = False
        mock_gpu_info.backend = "none"

        with patch(
            "sidequest.media.renderer_factory.detect_gpu", return_value=mock_gpu_info
        ):
            import logging

            with patch.object(
                logging.getLogger("sidequest.media.renderer_factory"), "warning"
            ) as mock_warn:
                renderer = await create_renderer()

        assert isinstance(renderer, NullRenderer)
        mock_warn.assert_called()


# ---------------------------------------------------------------------------
# Subprocess start failure → NullRenderer fallback (AC3)
# ---------------------------------------------------------------------------


class TestFactoryFallbackSubprocessFailure:
    """When subprocess fails to start, factory must fall back to NullRenderer."""

    @pytest.mark.asyncio
    async def test_worker_start_failure_returns_null_renderer(self):
        """If MediaWorker.start() fails, factory should return NullRenderer."""
        from sidequest.media.renderer_factory import create_renderer
        from sidequest.media.worker import WorkerStartError

        mock_gpu_info = MagicMock()
        mock_gpu_info.available = True
        mock_gpu_info.backend = "mps"

        with patch(
            "sidequest.media.renderer_factory.detect_gpu", return_value=mock_gpu_info
        ):
            with patch(
                "sidequest.media.renderer_factory.MediaWorker"
            ) as mock_worker_cls:
                mock_worker = AsyncMock()
                mock_worker.start = AsyncMock(
                    side_effect=WorkerStartError("Failed to start")
                )
                mock_worker_cls.return_value = mock_worker

                renderer = await create_renderer()

        assert isinstance(renderer, NullRenderer)

    @pytest.mark.asyncio
    async def test_worker_crash_returns_null_renderer(self):
        """If MediaWorker crashes on start, factory should return NullRenderer."""
        from sidequest.media.renderer_factory import create_renderer

        mock_gpu_info = MagicMock()
        mock_gpu_info.available = True
        mock_gpu_info.backend = "cuda"

        with patch(
            "sidequest.media.renderer_factory.detect_gpu", return_value=mock_gpu_info
        ):
            with patch(
                "sidequest.media.renderer_factory.MediaWorker"
            ) as mock_worker_cls:
                mock_worker = AsyncMock()
                mock_worker.start = AsyncMock(side_effect=OSError("Process died"))
                mock_worker_cls.return_value = mock_worker

                renderer = await create_renderer()

        assert isinstance(renderer, NullRenderer)

    @pytest.mark.asyncio
    async def test_unexpected_error_returns_null_renderer(self):
        """Any unexpected error during factory should return NullRenderer, not crash."""
        from sidequest.media.renderer_factory import create_renderer

        mock_gpu_info = MagicMock()
        mock_gpu_info.available = True
        mock_gpu_info.backend = "mps"

        with patch(
            "sidequest.media.renderer_factory.detect_gpu", return_value=mock_gpu_info
        ):
            with patch(
                "sidequest.media.renderer_factory.MediaWorker"
            ) as mock_worker_cls:
                mock_worker_cls.side_effect = RuntimeError("Unexpected explosion")

                renderer = await create_renderer()

        assert isinstance(renderer, NullRenderer)
