"""ImagePreRenderTask — speculative image pre-render during playback.

Story 30-8: Speculative image pre-render during playback

During voice playback windows, speculatively pre-render the next likely
scene image using current game state (location, NPCs, mood). Submit
the render to CachedRenderQueue so it's cached when actually requested.
"""

from __future__ import annotations

from typing import Any, Callable, Coroutine

from sidequest.game.playback_scheduler import TaskPriority
from sidequest.renderer.models import RenderTier, StageCue


class ImagePreRenderTask:
    """Speculative task to pre-render a scene image during playback windows."""

    def __init__(
        self,
        state: Any,
        render_queue: Any,
        drama_weight: float,
    ) -> None:
        self._state = state
        self._render_queue = render_queue
        self._drama_weight = drama_weight
        location = getattr(state, "location", "unknown")
        self.name = f"image_prerender:{location}"

    @property
    def cache_key(self) -> str:
        """Cache key derived from location + atmosphere."""
        location = getattr(self._state, "location", "")
        atmosphere = getattr(self._state, "atmosphere", "")
        return f"img:{location}:{atmosphere}"

    @property
    def priority(self) -> int:
        return TaskPriority.IMAGE_PRERENDER

    @property
    def estimated_cost_ms(self) -> int:
        """Image gen cost: 3000-7000ms scaled by drama weight."""
        base_cost = 4000
        scale = 0.6 + (self._drama_weight * 0.8)  # Range: 0.6 - 1.4
        return int(base_cost * scale)

    @property
    def coroutine_factory(self) -> Callable[..., Coroutine[Any, Any, None]]:
        return self._execute

    def should_cancel(self, remaining_ms: int) -> bool:
        return self.estimated_cost_ms > remaining_ms

    def build_cue(self) -> StageCue:
        """Build a StageCue from current game state."""
        location = getattr(self._state, "location", "")
        mood = getattr(self._state, "atmosphere", "")

        characters: list[str] = []
        # Add player characters
        for char in getattr(self._state, "characters", []):
            characters.append(str(getattr(char, "name", char)))
        # Add active NPCs
        registry = getattr(self._state, "npc_registry", None)
        if registry is not None:
            for npc_id in registry.active_npcs():
                characters.append(npc_id)

        subject = f"Scene at {location}" if location else "Scene"

        return StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject=subject,
            mood=mood,
            location=location,
            characters=characters,
        )

    async def _execute(self) -> None:
        """Submit the pre-rendered cue to the render queue."""
        cue = self.build_cue()
        await self._render_queue.submit(cue)
