"""Tests for Renderer ABC and NullRenderer.

Story 3-1: Renderer abstraction and async game loop
RED phase — these tests define the Renderer abstract base class and NullRenderer.

The Renderer ABC enforces:
  - async render(cue) -> RenderResult
  - async warm_up() / shutdown() lifecycle
  - name property (backend identifier)
  - supports_tier(tier) -> bool

NullRenderer is the no-op implementation for text-only mode.

Acceptance criteria covered:
  AC1: Renderer ABC defines the abstract interface
  AC2: NullRenderer implements the full interface
  AC3: NullRenderer always succeeds instantly with zero-dimension results
  AC4: NullRenderer supports all tiers
  AC5: Renderer ABC cannot be instantiated directly
"""

from pathlib import Path

import pytest

from sidequest.renderer.base import Renderer
from sidequest.renderer.models import RenderTier, StageCue
from sidequest.renderer.null import NullRenderer


# ---------------------------------------------------------------------------
# AC1/AC5: Renderer ABC cannot be instantiated
# ---------------------------------------------------------------------------


class TestRendererABC:
    """Renderer is an abstract base class that cannot be instantiated."""

    def test_cannot_instantiate_renderer(self):
        """Renderer raises TypeError when instantiated directly."""
        with pytest.raises(TypeError):
            Renderer()  # type: ignore[abstract]

    def test_renderer_has_render_method(self):
        assert hasattr(Renderer, "render")

    def test_renderer_has_warm_up_method(self):
        assert hasattr(Renderer, "warm_up")

    def test_renderer_has_shutdown_method(self):
        assert hasattr(Renderer, "shutdown")

    def test_renderer_has_name_property(self):
        assert hasattr(Renderer, "name")

    def test_renderer_has_supports_tier_method(self):
        assert hasattr(Renderer, "supports_tier")


# ---------------------------------------------------------------------------
# AC2: NullRenderer implements the full interface
# ---------------------------------------------------------------------------


class TestNullRendererInterface:
    """NullRenderer is a concrete implementation of Renderer."""

    def test_is_renderer_subclass(self):
        assert issubclass(NullRenderer, Renderer)

    def test_can_instantiate(self):
        renderer = NullRenderer()
        assert renderer is not None

    def test_name_is_null(self):
        renderer = NullRenderer()
        assert renderer.name == "null"


# ---------------------------------------------------------------------------
# AC3: NullRenderer render produces zero-dimension results
# ---------------------------------------------------------------------------


class TestNullRendererRender:
    """NullRenderer.render() returns instantly with no-op results."""

    @pytest.mark.asyncio
    async def test_render_returns_result(self):
        renderer = NullRenderer()
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        result = await renderer.render(cue)
        assert result is not None

    @pytest.mark.asyncio
    async def test_render_result_has_zero_dimensions(self):
        renderer = NullRenderer()
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        result = await renderer.render(cue)
        assert result.width == 0
        assert result.height == 0

    @pytest.mark.asyncio
    async def test_render_result_has_zero_generation_time(self):
        renderer = NullRenderer()
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        result = await renderer.render(cue)
        assert result.generation_time_ms == 0

    @pytest.mark.asyncio
    async def test_render_result_has_dev_null_path(self):
        renderer = NullRenderer()
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        result = await renderer.render(cue)
        assert result.image_path == Path("/dev/null")

    @pytest.mark.asyncio
    async def test_render_result_worker_is_null(self):
        renderer = NullRenderer()
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        result = await renderer.render(cue)
        assert result.worker == "null"

    @pytest.mark.asyncio
    async def test_render_result_preserves_cue(self):
        renderer = NullRenderer()
        cue = StageCue(tier=RenderTier.LANDSCAPE, subject="Mountains")
        result = await renderer.render(cue)
        assert result.cue == cue

    @pytest.mark.asyncio
    async def test_render_result_tier_matches_cue(self):
        renderer = NullRenderer()
        cue = StageCue(tier=RenderTier.CARTOGRAPHY, subject="World map")
        result = await renderer.render(cue)
        assert result.tier == RenderTier.CARTOGRAPHY


# ---------------------------------------------------------------------------
# AC4: NullRenderer supports all tiers
# ---------------------------------------------------------------------------


class TestNullRendererSupportsTier:
    """NullRenderer supports every RenderTier."""

    def test_supports_tactical_sketch(self):
        renderer = NullRenderer()
        assert renderer.supports_tier(RenderTier.TACTICAL_SKETCH) is True

    def test_supports_scene_illustration(self):
        renderer = NullRenderer()
        assert renderer.supports_tier(RenderTier.SCENE_ILLUSTRATION) is True

    def test_supports_portrait(self):
        renderer = NullRenderer()
        assert renderer.supports_tier(RenderTier.PORTRAIT) is True

    def test_supports_landscape(self):
        renderer = NullRenderer()
        assert renderer.supports_tier(RenderTier.LANDSCAPE) is True

    def test_supports_cartography(self):
        renderer = NullRenderer()
        assert renderer.supports_tier(RenderTier.CARTOGRAPHY) is True


# ---------------------------------------------------------------------------
# Lifecycle: warm_up / shutdown are no-ops
# ---------------------------------------------------------------------------


class TestNullRendererLifecycle:
    """NullRenderer lifecycle methods complete without error."""

    @pytest.mark.asyncio
    async def test_warm_up_succeeds(self):
        renderer = NullRenderer()
        await renderer.warm_up()  # Should not raise

    @pytest.mark.asyncio
    async def test_shutdown_succeeds(self):
        renderer = NullRenderer()
        await renderer.shutdown()  # Should not raise

    @pytest.mark.asyncio
    async def test_full_lifecycle(self):
        """warm_up -> render -> shutdown works end-to-end."""
        renderer = NullRenderer()
        await renderer.warm_up()
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        result = await renderer.render(cue)
        assert result.worker == "null"
        await renderer.shutdown()
