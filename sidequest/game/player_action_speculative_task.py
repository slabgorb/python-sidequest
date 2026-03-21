"""PlayerActionSpeculativeTask — speculative pre-generation of player action narration.

Story 30-3: Speculative player action pre-generation

During the playback window, pre-generate narrator responses for the three
standard player actions: attack, defend, flee. When the player acts, check
the cache first — cache hit = instant response. Cache miss = normal
generation (no worse than today).

This module provides PlayerActionSpeculativeTask, which:
1. Composes the full prompt for a player action using GamePromptComposer
2. Calls the composer to generate narration
3. Caches the result with a key: player_action:<action>
4. Enqueues itself in PlaybackScheduler with PLAYER_ACTION_PREGEN priority
"""

from __future__ import annotations

from typing import Any, Callable, Coroutine

from sidequest.game.playback_scheduler import TaskPriority


class PlayerActionSpeculativeTask:
    """A speculative task to pre-generate narrator response for a player action.

    Attributes:
        action: The action type ("attack", "defend", or "flee")
        composer: GamePromptComposer instance for composition
        state: GameState instance
        drama_weight: Current drama_weight (used for cost estimation)

    Properties:
        cache_key: Returns "player_action:<action>" for cache lookups
        priority: Returns TaskPriority.PLAYER_ACTION_PREGEN (priority 2)
        estimated_cost_ms: Estimated LLM compute time (~2-3s at 0.5 drama)
        coroutine_factory: Callable that executes the pre-gen
    """

    def __init__(
        self,
        action: str,
        composer: Any,
        state: Any,
        drama_weight: float,
    ) -> None:
        self.action = action
        self._composer = composer
        self._state = state
        self._drama_weight = drama_weight
        self.name = f"player_action_pregen:{action}"

    # -- Properties ----------------------------------------------------------------

    @property
    def cache_key(self) -> str:
        """Cache key for this player action narration: player_action:<action>."""
        return f"player_action:{self.action}"

    @property
    def priority(self) -> int:
        """Priority level — PLAYER_ACTION_PREGEN (behind NPC at priority 1)."""
        return TaskPriority.PLAYER_ACTION_PREGEN

    @property
    def estimated_cost_ms(self) -> int:
        """Estimated LLM compute time in milliseconds.

        Scales with drama weight:
        - Low drama (0.0-0.3): ~1800ms
        - Medium drama (0.3-0.6): ~2500ms
        - High drama (0.6-1.0): ~3200ms

        Design constraint: ~2-3s per action.
        """
        base_cost = 2500  # Base cost in ms at drama 0.5
        scale = 0.7 + (self._drama_weight * 0.6)  # Range: 0.7 - 1.3
        return int(base_cost * scale)

    @property
    def coroutine_factory(
        self,
    ) -> Callable[..., Coroutine[Any, Any, str]]:
        """Return a coroutine that executes the speculative task."""
        return self._execute

    # -- Self-cancellation ---------------------------------------------------------

    def should_cancel(self, remaining_ms: int) -> bool:
        """Return True if this task cannot fit in the remaining window."""
        return self.estimated_cost_ms > remaining_ms

    # -- Execution -----------------------------------------------------------------

    async def _execute(self) -> str:
        """Execute the speculative player action narration task."""
        narration = await self._composer.compose_player_action(
            action=self.action,
            state=self._state,
            drama_weight=self._drama_weight,
        )
        return narration
