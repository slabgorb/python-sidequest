"""Renderer factory — creates SubprocessRenderer with GPU or falls back to NullRenderer."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from sidequest.media.gpu_detect import detect_gpu
from sidequest.media.renderer import SubprocessRenderer
from sidequest.media.sdxl_config import SDXL_SUPPORTED_TIERS
from sidequest.media.worker import MediaWorker
from sidequest.renderer.base import Renderer
from sidequest.renderer.null import NullRenderer

if TYPE_CHECKING:
    from sidequest.genre.models import VisualStyle

logger = logging.getLogger(__name__)


async def create_renderer(
    visual_style: VisualStyle | None = None,
) -> Renderer:
    """Create a renderer: SubprocessRenderer if GPU available, else NullRenderer."""
    import sys

    gpu = detect_gpu()

    if not gpu.available:
        logger.warning(
            "No GPU detected (backend=%s) — falling back to NullRenderer", gpu.backend
        )
        return NullRenderer()

    try:
        worker = MediaWorker(
            name="sdxl",
            command=[sys.executable, "-m", "sidequest.media.workers.sdxl_worker"],
            workdir=Path.cwd(),
            default_timeout=900.0,
        )
        await worker.start()

        return SubprocessRenderer(
            worker=worker,
            renderer_name="sdxl",
            supported_tiers=SDXL_SUPPORTED_TIERS,
            visual_style=visual_style,
        )
    except Exception as exc:
        logger.warning(
            "Failed to create renderer worker: %s — falling back to NullRenderer", exc
        )
        return NullRenderer()
