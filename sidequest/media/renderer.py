"""SubprocessRenderer — bridges MediaWorker to the Renderer ABC."""

from __future__ import annotations

from pathlib import Path

from sidequest.media.protocol import WorkerRequest, WorkerResponse
from sidequest.media.worker import MediaWorker, WorkerError
from sidequest.renderer.base import Renderer
from sidequest.renderer.models import RenderResult, RenderTier, StageCue


class SubprocessRenderer(Renderer):
    """Renderer implementation backed by a MediaWorker subprocess."""

    def __init__(
        self,
        *,
        worker: MediaWorker,
        renderer_name: str,
        supported_tiers: frozenset[RenderTier],
    ) -> None:
        self._worker = worker
        self._renderer_name = renderer_name
        self._supported_tiers = supported_tiers

    @property
    def name(self) -> str:
        return self._renderer_name

    def supports_tier(self, tier: RenderTier) -> bool:
        return tier in self._supported_tiers

    async def warm_up(self) -> None:
        from sidequest.media.protocol import WorkerStatus

        if self._worker.status == WorkerStatus.READY:
            return
        await self._worker.start()

    async def shutdown(self) -> None:
        await self._worker.stop()

    async def render(self, cue: StageCue) -> RenderResult:
        from sidequest.media.protocol import WorkerStatus

        if self._worker.status == WorkerStatus.ERROR:
            await self._worker.start()

        request = WorkerRequest(
            method="render",
            params=cue.model_dump(),
        )
        response: WorkerResponse = await self._worker.send(request)

        if response.error is not None:
            raise WorkerError(f"{response.error.code}: {response.error.message}")

        result = response.result
        assert result is not None  # guaranteed by protocol validation

        return RenderResult(
            image_path=Path(result["image_path"]),
            width=result["width"],
            height=result["height"],
            generation_time_ms=response.metadata.get("elapsed_ms", 0),
            tier=cue.tier,
            cue=cue,
            worker=self._renderer_name,
        )
