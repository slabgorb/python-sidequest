"""ImagePrerenderSpeculativeTask — speculative scene/portrait rendering during playback.

Story 30-8: Speculative image pre-render during playback

During the voice playback window (8-35s from 30-1), speculatively render
a scene illustration or character portrait using the narrator's speech text
as prompt context. By the time narration ends, the image is ready to display.

This module provides ImagePrerenderSpeculativeTask, which:
1. Takes narrator speech text as image prompt context
2. Runs at IMAGE_PRERENDER priority (5) — lower than NPC/player pre-gens
3. Supports cancellation via should_cancel()
4. Tracks telemetry (was_used, was_cancelled) for hit-rate analysis
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Callable, Coroutine

from sidequest.game.playback_scheduler import TaskPriority


class ImagePrerenderSpeculativeTask:
    """A speculative task to pre-render a scene image during voice playback.

    Attributes:
        narration_text: The narrator's speech text used as image prompt context
        was_used: Whether the generated image was actually displayed
        was_cancelled: Whether generation was cancelled before completion
        output_path: Where the rendered image will be written (None until complete)
    """

    def __init__(
        self,
        narration_text: str,
        composer: Any,
        state: Any,
        drama_weight: float,
        render_fn: Callable[..., Coroutine[Any, Any, Path]] | None = None,
    ) -> None:
        self.narration_text = narration_text
        self._composer = composer
        self._state = state
        self._drama_weight = max(0.0, min(1.0, drama_weight))
        self._render_fn = render_fn
        self.was_used: bool = False
        self.was_cancelled: bool = False
        self.output_path: Path | None = None
        text_hash = hashlib.md5(narration_text.encode()).hexdigest()[:8]
        self.name = f"image_prerender:{text_hash}"

    @property
    def cache_key(self) -> str:
        """Cache key for deduplication."""
        text_hash = hashlib.md5(self.narration_text.encode()).hexdigest()[:8]
        return f"image_prerender:{text_hash}"

    @property
    def priority(self) -> int:
        """Priority level — IMAGE_PRERENDER (5)."""
        return TaskPriority.IMAGE_PRERENDER

    @property
    def estimated_cost_ms(self) -> int:
        """Estimated image generation time in milliseconds.

        Scales with drama weight:
        - Low drama (0.0-0.3): ~3000ms (simpler scene)
        - Medium drama (0.3-0.6): ~4500ms
        - High drama (0.6-1.0): ~6000ms (more detailed illustration)
        """
        base_cost = 4000
        scale = 0.75 + (self._drama_weight * 0.5)  # Range: 0.75 - 1.25
        return int(base_cost * scale)

    @property
    def coroutine_factory(
        self,
    ) -> Callable[..., Coroutine[Any, Any, Path | None]]:
        """Return a coroutine that executes the speculative image render."""
        return self._execute

    def should_cancel(self, remaining_ms: int) -> bool:
        """Return True if this task cannot fit in the remaining window."""
        return self.estimated_cost_ms > remaining_ms

    async def _execute(self) -> Path | None:
        """Execute the speculative image rendering task."""
        if self._render_fn is not None:
            result = await self._render_fn()
            self.output_path = result
            return result
        return None
