"""Edge-case tests for renderer pipeline.

Story 3-1: Renderer abstraction and async game loop
VERIFY phase — additional edge-case coverage identified during review.

Covers:
  - RenderQueue callback errors don't crash the worker
  - NullRenderer handles concurrent render calls
  - StageCue with edge-case string values
  - GameLoop._on_render_complete with non-null worker prints to console
  - Package re-exports work correctly
"""

import asyncio
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from sidequest.renderer.models import RenderResult, RenderTier, StageCue
from sidequest.renderer.null import NullRenderer
from sidequest.renderer.queue import RenderQueue
from sidequest.game.loop import GameLoop


# ---------------------------------------------------------------------------
# RenderQueue: callback error resilience
# ---------------------------------------------------------------------------


class TestRenderQueueCallbackError:
    """Queue survives when on_complete callback raises."""

    @pytest.mark.asyncio
    async def test_callback_error_does_not_crash_worker(self):
        """If on_complete raises, queue continues to next cue."""
        call_count = 0
        results: list[RenderResult] = []

        async def flaky_callback(result: RenderResult) -> None:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ValueError("callback exploded")
            results.append(result)

        queue = RenderQueue(NullRenderer(), on_complete=flaky_callback)
        await queue.start()

        await queue.submit(StageCue(tier=RenderTier.PORTRAIT, subject="First"))
        await queue.submit(StageCue(tier=RenderTier.PORTRAIT, subject="Second"))

        await asyncio.sleep(0.2)
        await queue.stop()

        # First callback raised, but second should still have been processed
        assert len(results) == 1
        assert results[0].cue.subject == "Second"


# ---------------------------------------------------------------------------
# NullRenderer: concurrent usage
# ---------------------------------------------------------------------------


class TestNullRendererConcurrent:
    """NullRenderer handles concurrent render calls safely."""

    @pytest.mark.asyncio
    async def test_concurrent_renders(self):
        """Multiple concurrent renders all succeed independently."""
        renderer = NullRenderer()
        cues = [
            StageCue(tier=tier, subject=f"Subject for {tier.value}")
            for tier in RenderTier
        ]

        results = await asyncio.gather(*[renderer.render(cue) for cue in cues])

        assert len(results) == len(RenderTier)
        for result, cue in zip(results, cues):
            assert result.cue == cue
            assert result.tier == cue.tier
            assert result.worker == "null"

    @pytest.mark.asyncio
    async def test_render_after_warm_up_shutdown_cycle(self):
        """Renderer works after a warm_up/shutdown cycle (re-entrant)."""
        renderer = NullRenderer()
        await renderer.warm_up()
        await renderer.shutdown()
        # Should still work after shutdown (null renderer has no state)
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="After shutdown")
        result = await renderer.render(cue)
        assert result.worker == "null"


# ---------------------------------------------------------------------------
# StageCue: edge-case values
# ---------------------------------------------------------------------------


class TestStageCueEdgeCases:
    """StageCue with edge-case inputs."""

    def test_empty_subject_is_allowed(self):
        """Subject can be empty — validation is the caller's job."""
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="")
        assert cue.subject == ""

    def test_very_long_subject(self):
        long_subject = "A " * 5000 + "very long description"
        cue = StageCue(tier=RenderTier.LANDSCAPE, subject=long_subject)
        assert len(cue.subject) > 10000

    def test_unicode_subject(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="ドワーフの鍛冶屋 🔨")
        assert "ドワーフ" in cue.subject

    def test_metadata_nested_dict(self):
        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="A dwarf",
            metadata={"style": {"base": "oil", "modifier": "dark"}, "version": 2},
        )
        assert cue.metadata["style"]["base"] == "oil"

    def test_many_tags(self):
        tags = [f"tag_{i}" for i in range(100)]
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="Tagged", tags=tags)
        assert len(cue.tags) == 100

    def test_seed_zero_is_valid(self):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="Seeded", seed=0)
        assert cue.seed == 0

    def test_seed_negative_is_valid(self):
        """Negative seeds are valid — backend decides how to handle."""
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="Seeded", seed=-1)
        assert cue.seed == -1


# ---------------------------------------------------------------------------
# GameLoop: _on_render_complete with real worker
# ---------------------------------------------------------------------------


class TestGameLoopRenderCallback:
    """GameLoop._on_render_complete prints for non-null workers."""

    @pytest.mark.asyncio
    async def test_non_null_worker_prints_to_console(self):
        """When worker is not 'null', console.print is called."""
        console = MagicMock()
        orchestrator = MagicMock()
        orchestrator.stop = MagicMock()
        renderer = NullRenderer()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)

        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        result = RenderResult(
            image_path=Path("/tmp/dwarf.png"),
            width=512,
            height=512,
            generation_time_ms=8000,
            tier=RenderTier.PORTRAIT,
            cue=cue,
            worker="sdxl",  # Non-null worker
        )
        await loop._on_render_complete(result)

        console.print.assert_called_once()
        printed = console.print.call_args[0][0]
        assert "/tmp/dwarf.png" in printed

    @pytest.mark.asyncio
    async def test_null_worker_does_not_print(self):
        """When worker is 'null', console.print is NOT called."""
        console = MagicMock()
        orchestrator = MagicMock()
        orchestrator.stop = MagicMock()
        renderer = NullRenderer()
        loop = GameLoop(orchestrator=orchestrator, renderer=renderer, console=console)

        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        result = RenderResult(
            image_path=Path("/dev/null"),
            width=0,
            height=0,
            generation_time_ms=0,
            tier=RenderTier.PORTRAIT,
            cue=cue,
            worker="null",
        )
        await loop._on_render_complete(result)

        console.print.assert_not_called()


# ---------------------------------------------------------------------------
# Package re-exports
# ---------------------------------------------------------------------------


class TestPackageExports:
    """sidequest.renderer.__init__ re-exports all public names."""

    def test_import_renderer_from_package(self):
        from sidequest.renderer import Renderer

        assert Renderer is not None

    def test_import_null_renderer_from_package(self):
        from sidequest.renderer import NullRenderer

        assert NullRenderer is not None

    def test_import_render_queue_from_package(self):
        from sidequest.renderer import RenderQueue

        assert RenderQueue is not None

    def test_import_render_tier_from_package(self):
        from sidequest.renderer import RenderTier

        assert RenderTier is not None

    def test_import_stage_cue_from_package(self):
        from sidequest.renderer import StageCue

        assert StageCue is not None

    def test_import_render_result_from_package(self):
        from sidequest.renderer import RenderResult

        assert RenderResult is not None
