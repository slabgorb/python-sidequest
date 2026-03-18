"""Tests for SubprocessRenderer — bridges MediaWorker to Renderer ABC.

Story 3-3: Media worker subprocess pattern — JSON stdin/stdout protocol
RED phase — these tests define SubprocessRenderer behavior.

Acceptance criteria covered:
  AC1: MediaWorker base class with JSON stdin/stdout protocol (integration)
  AC7: Comprehensive unit tests for protocol and lifecycle

NOTE: Renderer ABC (3-1) must be merged from main for these imports to resolve.
These tests use mocked MediaWorker to isolate SubprocessRenderer logic.
"""

from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from sidequest.media.protocol import (
    ErrorDetail,
    WorkerRequest,
    WorkerResponse,
)
from sidequest.media.renderer import SubprocessRenderer
from sidequest.media.worker import WorkerError
from sidequest.renderer.base import Renderer
from sidequest.renderer.models import RenderResult, RenderTier, StageCue


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_worker() -> AsyncMock:
    """A mocked MediaWorker for unit-testing SubprocessRenderer."""
    worker = AsyncMock()
    worker.start = AsyncMock()
    worker.stop = AsyncMock()
    worker.send = AsyncMock()
    return worker


@pytest.fixture
def renderer(mock_worker: AsyncMock) -> SubprocessRenderer:
    """SubprocessRenderer configured with a mock worker."""
    return SubprocessRenderer(
        worker=mock_worker,
        renderer_name="test-renderer",
        supported_tiers=frozenset(
            {
                RenderTier.SCENE_ILLUSTRATION,
                RenderTier.PORTRAIT,
            }
        ),
    )


@pytest.fixture
def sample_cue() -> StageCue:
    """A sample StageCue for render tests."""
    return StageCue(
        tier=RenderTier.SCENE_ILLUSTRATION,
        subject="A torchlit corridor",
        mood="tense",
        location="dungeon",
    )


# ---------------------------------------------------------------------------
# ABC compliance
# ---------------------------------------------------------------------------


class TestABCCompliance:
    """SubprocessRenderer must implement the Renderer ABC."""

    def test_is_renderer_instance(self, renderer: SubprocessRenderer):
        assert isinstance(renderer, Renderer)

    def test_name_property(self, renderer: SubprocessRenderer):
        assert renderer.name == "test-renderer"


# ---------------------------------------------------------------------------
# supports_tier
# ---------------------------------------------------------------------------


class TestSupportsTier:
    """supports_tier() respects the configured tier set."""

    def test_supported_tier_returns_true(self, renderer: SubprocessRenderer):
        assert renderer.supports_tier(RenderTier.SCENE_ILLUSTRATION) is True
        assert renderer.supports_tier(RenderTier.PORTRAIT) is True

    def test_unsupported_tier_returns_false(self, renderer: SubprocessRenderer):
        assert renderer.supports_tier(RenderTier.CARTOGRAPHY) is False
        assert renderer.supports_tier(RenderTier.TACTICAL_SKETCH) is False


# ---------------------------------------------------------------------------
# warm_up / shutdown
# ---------------------------------------------------------------------------


class TestLifecycleDelegation:
    """warm_up and shutdown delegate to the underlying MediaWorker."""

    @pytest.mark.asyncio
    async def test_warm_up_calls_worker_start(
        self, renderer: SubprocessRenderer, mock_worker: AsyncMock
    ):
        await renderer.warm_up()
        mock_worker.start.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_shutdown_calls_worker_stop(
        self, renderer: SubprocessRenderer, mock_worker: AsyncMock
    ):
        await renderer.shutdown()
        mock_worker.stop.assert_awaited_once()


# ---------------------------------------------------------------------------
# render — success path
# ---------------------------------------------------------------------------


class TestRenderSuccess:
    """render(cue) translates StageCue → WorkerRequest → RenderResult."""

    @pytest.mark.asyncio
    async def test_render_returns_render_result(
        self,
        renderer: SubprocessRenderer,
        mock_worker: AsyncMock,
        sample_cue: StageCue,
    ):
        mock_worker.send.return_value = WorkerResponse(
            id="test-id",
            result={
                "image_path": "/tmp/scene_001.png",
                "width": 512,
                "height": 512,
            },
            metadata={"elapsed_ms": 3200},
        )
        result = await renderer.render(sample_cue)
        assert isinstance(result, RenderResult)

    @pytest.mark.asyncio
    async def test_render_result_has_image_path(
        self,
        renderer: SubprocessRenderer,
        mock_worker: AsyncMock,
        sample_cue: StageCue,
    ):
        mock_worker.send.return_value = WorkerResponse(
            id="test-id",
            result={
                "image_path": "/tmp/scene_001.png",
                "width": 512,
                "height": 512,
            },
            metadata={"elapsed_ms": 3200},
        )
        result = await renderer.render(sample_cue)
        assert result.image_path == Path("/tmp/scene_001.png")

    @pytest.mark.asyncio
    async def test_render_result_has_dimensions(
        self,
        renderer: SubprocessRenderer,
        mock_worker: AsyncMock,
        sample_cue: StageCue,
    ):
        mock_worker.send.return_value = WorkerResponse(
            id="test-id",
            result={
                "image_path": "/tmp/scene_001.png",
                "width": 768,
                "height": 512,
            },
            metadata={"elapsed_ms": 100},
        )
        result = await renderer.render(sample_cue)
        assert result.width == 768
        assert result.height == 512

    @pytest.mark.asyncio
    async def test_render_result_has_timing(
        self,
        renderer: SubprocessRenderer,
        mock_worker: AsyncMock,
        sample_cue: StageCue,
    ):
        mock_worker.send.return_value = WorkerResponse(
            id="test-id",
            result={
                "image_path": "/tmp/scene_001.png",
                "width": 512,
                "height": 512,
            },
            metadata={"elapsed_ms": 3200},
        )
        result = await renderer.render(sample_cue)
        assert result.generation_time_ms == 3200

    @pytest.mark.asyncio
    async def test_render_result_has_tier(
        self,
        renderer: SubprocessRenderer,
        mock_worker: AsyncMock,
        sample_cue: StageCue,
    ):
        mock_worker.send.return_value = WorkerResponse(
            id="test-id",
            result={
                "image_path": "/tmp/scene_001.png",
                "width": 512,
                "height": 512,
            },
            metadata={"elapsed_ms": 100},
        )
        result = await renderer.render(sample_cue)
        assert result.tier == RenderTier.SCENE_ILLUSTRATION

    @pytest.mark.asyncio
    async def test_render_result_has_worker_name(
        self,
        renderer: SubprocessRenderer,
        mock_worker: AsyncMock,
        sample_cue: StageCue,
    ):
        mock_worker.send.return_value = WorkerResponse(
            id="test-id",
            result={
                "image_path": "/tmp/scene_001.png",
                "width": 512,
                "height": 512,
            },
            metadata={"elapsed_ms": 100},
        )
        result = await renderer.render(sample_cue)
        assert result.worker == "test-renderer"

    @pytest.mark.asyncio
    async def test_render_result_has_cue(
        self,
        renderer: SubprocessRenderer,
        mock_worker: AsyncMock,
        sample_cue: StageCue,
    ):
        mock_worker.send.return_value = WorkerResponse(
            id="test-id",
            result={
                "image_path": "/tmp/scene_001.png",
                "width": 512,
                "height": 512,
            },
            metadata={"elapsed_ms": 100},
        )
        result = await renderer.render(sample_cue)
        assert result.cue == sample_cue

    @pytest.mark.asyncio
    async def test_render_sends_worker_request(
        self,
        renderer: SubprocessRenderer,
        mock_worker: AsyncMock,
        sample_cue: StageCue,
    ):
        mock_worker.send.return_value = WorkerResponse(
            id="test-id",
            result={
                "image_path": "/tmp/test.png",
                "width": 512,
                "height": 512,
            },
            metadata={},
        )
        await renderer.render(sample_cue)
        mock_worker.send.assert_awaited_once()
        sent_req = mock_worker.send.call_args[0][0]
        assert isinstance(sent_req, WorkerRequest)
        assert sent_req.method == "render"

    @pytest.mark.asyncio
    async def test_render_passes_cue_as_params(
        self,
        renderer: SubprocessRenderer,
        mock_worker: AsyncMock,
        sample_cue: StageCue,
    ):
        mock_worker.send.return_value = WorkerResponse(
            id="test-id",
            result={
                "image_path": "/tmp/test.png",
                "width": 512,
                "height": 512,
            },
            metadata={},
        )
        await renderer.render(sample_cue)
        sent_req = mock_worker.send.call_args[0][0]
        assert sent_req.params == sample_cue.model_dump()


# ---------------------------------------------------------------------------
# render — error path
# ---------------------------------------------------------------------------


class TestRenderError:
    """Error response from worker raises WorkerError."""

    @pytest.mark.asyncio
    async def test_error_response_raises(
        self,
        renderer: SubprocessRenderer,
        mock_worker: AsyncMock,
        sample_cue: StageCue,
    ):
        mock_worker.send.return_value = WorkerResponse(
            id="test-id",
            error=ErrorDetail(code="GENERATION_FAILED", message="CUDA out of memory"),
        )
        with pytest.raises(WorkerError, match="GENERATION_FAILED"):
            await renderer.render(sample_cue)

    @pytest.mark.asyncio
    async def test_error_includes_message(
        self,
        renderer: SubprocessRenderer,
        mock_worker: AsyncMock,
        sample_cue: StageCue,
    ):
        mock_worker.send.return_value = WorkerResponse(
            id="test-id",
            error=ErrorDetail(code="TIMEOUT", message="Render timed out"),
        )
        with pytest.raises(WorkerError, match="Render timed out"):
            await renderer.render(sample_cue)

    @pytest.mark.asyncio
    async def test_render_missing_elapsed_ms_defaults(
        self,
        renderer: SubprocessRenderer,
        mock_worker: AsyncMock,
        sample_cue: StageCue,
    ):
        """When metadata doesn't include elapsed_ms, default to 0."""
        mock_worker.send.return_value = WorkerResponse(
            id="test-id",
            result={
                "image_path": "/tmp/test.png",
                "width": 512,
                "height": 512,
            },
            metadata={},
        )
        result = await renderer.render(sample_cue)
        assert result.generation_time_ms == 0
