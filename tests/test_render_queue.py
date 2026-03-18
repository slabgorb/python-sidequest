"""Tests for RenderQueue.

Story 3-1: Renderer abstraction and async game loop
RED phase — these tests define the async RenderQueue that processes StageCues
through a Renderer in the background.

The queue:
  - Accepts StageCue submissions
  - Processes them one at a time through the Renderer
  - Calls an on_complete callback with each RenderResult
  - Can be started and stopped cleanly

Acceptance criteria covered:
  AC1: RenderQueue processes submitted cues through a renderer
  AC2: Callback fires with RenderResult for each completed render
  AC3: Queue processes cues in FIFO order
  AC4: Queue can be stopped cleanly (cancel worker)
  AC5: Queue handles renderer errors without crashing
"""

import asyncio

import pytest

from sidequest.renderer.models import RenderResult, RenderTier, StageCue
from sidequest.renderer.null import NullRenderer
from sidequest.renderer.queue import RenderQueue


# ---------------------------------------------------------------------------
# AC1: Queue processes submitted cues through a renderer
# ---------------------------------------------------------------------------


class TestRenderQueueBasic:
    """RenderQueue processes cues through its renderer."""

    @pytest.mark.asyncio
    async def test_queue_can_be_created(self):
        results: list[RenderResult] = []
        queue = RenderQueue(NullRenderer(), on_complete=lambda r: results.append(r))  # type: ignore[arg-type]
        assert queue is not None

    @pytest.mark.asyncio
    async def test_submit_and_process_single_cue(self):
        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        renderer = NullRenderer()
        queue = RenderQueue(renderer, on_complete=on_complete)
        await queue.start()

        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf")
        await queue.submit(cue)

        # Give the worker time to process
        await asyncio.sleep(0.1)
        await queue.stop()

        assert len(results) == 1
        assert results[0].cue == cue
        assert results[0].worker == "null"


# ---------------------------------------------------------------------------
# AC2: Callback fires with RenderResult
# ---------------------------------------------------------------------------


class TestRenderQueueCallback:
    """On-complete callback receives the RenderResult."""

    @pytest.mark.asyncio
    async def test_callback_receives_render_result(self):
        received: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            received.append(result)

        queue = RenderQueue(NullRenderer(), on_complete=on_complete)
        await queue.start()

        cue = StageCue(tier=RenderTier.SCENE_ILLUSTRATION, subject="Tavern brawl")
        await queue.submit(cue)

        await asyncio.sleep(0.1)
        await queue.stop()

        assert len(received) == 1
        assert received[0].tier == RenderTier.SCENE_ILLUSTRATION


# ---------------------------------------------------------------------------
# AC3: FIFO ordering
# ---------------------------------------------------------------------------


class TestRenderQueueOrdering:
    """Queue processes cues in FIFO order."""

    @pytest.mark.asyncio
    async def test_fifo_ordering(self):
        subjects: list[str] = []

        async def on_complete(result: RenderResult) -> None:
            subjects.append(result.cue.subject)

        queue = RenderQueue(NullRenderer(), on_complete=on_complete)
        await queue.start()

        for subject in ["First", "Second", "Third"]:
            await queue.submit(
                StageCue(tier=RenderTier.TACTICAL_SKETCH, subject=subject)
            )

        await asyncio.sleep(0.2)
        await queue.stop()

        assert subjects == ["First", "Second", "Third"]

    @pytest.mark.asyncio
    async def test_processes_multiple_cues(self):
        count = 0

        async def on_complete(result: RenderResult) -> None:
            nonlocal count
            count += 1

        queue = RenderQueue(NullRenderer(), on_complete=on_complete)
        await queue.start()

        for i in range(5):
            await queue.submit(
                StageCue(tier=RenderTier.PORTRAIT, subject=f"Subject {i}")
            )

        await asyncio.sleep(0.2)
        await queue.stop()

        assert count == 5


# ---------------------------------------------------------------------------
# AC4: Clean shutdown
# ---------------------------------------------------------------------------


class TestRenderQueueLifecycle:
    """Queue starts and stops cleanly."""

    @pytest.mark.asyncio
    async def test_start_stop_empty_queue(self):
        """Starting and stopping with no submissions should not error."""

        async def noop(r: RenderResult) -> None:
            pass

        queue = RenderQueue(NullRenderer(), on_complete=noop)
        await queue.start()
        await queue.stop()

    @pytest.mark.asyncio
    async def test_stop_cancels_worker(self):
        """Stop cancels the background worker without raising."""

        async def noop(r: RenderResult) -> None:
            pass

        queue = RenderQueue(NullRenderer(), on_complete=noop)
        await queue.start()
        await queue.stop()
        # Double stop should not raise
        await queue.stop()


# ---------------------------------------------------------------------------
# AC5: Error resilience
# ---------------------------------------------------------------------------


class TestRenderQueueErrorHandling:
    """Queue survives renderer errors and continues processing."""

    @pytest.mark.asyncio
    async def test_renderer_error_does_not_crash_queue(self):
        """If render() raises, the queue continues to process the next cue."""
        from sidequest.renderer.base import Renderer
        from sidequest.renderer.models import RenderResult, StageCue
        from pathlib import Path

        call_count = 0

        class FailOnceRenderer(Renderer):
            """Fails on first render, succeeds on second."""

            async def render(self, cue: StageCue) -> RenderResult:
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

            async def warm_up(self) -> None:
                pass

            async def shutdown(self) -> None:
                pass

            @property
            def name(self) -> str:
                return "fail-once"

            def supports_tier(self, tier: RenderTier) -> bool:
                return True

        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        queue = RenderQueue(FailOnceRenderer(), on_complete=on_complete)
        await queue.start()

        # First cue will fail, second should still be processed
        await queue.submit(StageCue(tier=RenderTier.PORTRAIT, subject="Will fail"))
        await queue.submit(StageCue(tier=RenderTier.PORTRAIT, subject="Will succeed"))

        await asyncio.sleep(0.2)
        await queue.stop()

        assert len(results) == 1
        assert results[0].cue.subject == "Will succeed"
