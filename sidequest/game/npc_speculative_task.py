"""NpcSpeculativeTask — speculative pre-generation of NPC turn narration.

Story 30-2: Speculative NPC turn pre-generation

When the combat agent knows turn order, we pre-generate NPC narration
before the player acts. When combat returns to the player, the NPC's
turn is already narrated — zero-wait response.

This module provides NpcSpeculativeTask, which:
1. Composes the full prompt for an NPC action using GamePromptComposer
2. Calls the narrator agent to generate narration
3. Caches the result with a key: npc_id:action
4. Enqueues itself in PlaybackScheduler with NARRATOR_PREGEN priority
"""

from __future__ import annotations

from typing import Any, Callable, Coroutine

from sidequest.game.playback_scheduler import TaskPriority


class NpcSpeculativeTask:
    """A speculative task to pre-generate narrator response for an NPC action.

    Attributes:
        npc_id: The unique ID of the NPC
        npc_name: The display name of the NPC
        action: The action the NPC will take (e.g., "attack", "defend", "cast_spell")
        composer: GamePromptComposer instance for composition
        state: GameState instance
        drama_weight: Current drama_weight (used for cost estimation)

    Properties:
        cache_key: Returns "npc_id:action" for cache lookups
        priority: Returns TaskPriority.NARRATOR_PREGEN (highest priority)
        estimated_cost_ms: Estimated LLM compute time (~1500ms at 0.5 drama)
        coroutine_factory: Callable that executes the pre-gen
    """

    def __init__(
        self,
        npc_id: str,
        npc_name: str,
        action: str,
        composer: Any,
        state: Any,
        drama_weight: float,
    ) -> None:
        """Initialize an NPC speculative task.

        Args:
            npc_id: Unique identifier for the NPC
            npc_name: Display name of the NPC
            action: The action being pre-generated (e.g., "attack")
            composer: GamePromptComposer for composing turn prompts
            state: GameState instance
            drama_weight: Current drama_weight (0.0-1.0) for cost scaling
        """
        self.npc_id = npc_id
        self.npc_name = npc_name
        self.action = action
        self._composer = composer
        self._state = state
        self._drama_weight = drama_weight
        self.name = f"npc_pregen:{npc_name}:{action}"

    # -- Properties ----------------------------------------------------------------

    @property
    def cache_key(self) -> str:
        """Cache key for this NPC action narration: npc_id:action."""
        return f"{self.npc_id}:{self.action}"

    @property
    def priority(self) -> int:
        """Priority level — NARRATOR_PREGEN (highest)."""
        return TaskPriority.NARRATOR_PREGEN

    @property
    def estimated_cost_ms(self) -> int:
        """Estimated LLM compute time in milliseconds.

        Scales with drama weight:
        - Low drama (0.0-0.3): ~1000ms (cheaper narrator call)
        - Medium drama (0.3-0.6): ~1500ms
        - High drama (0.6-1.0): ~2000ms (more elaborate narration)

        These are LLM API latency estimates, not system compute time.
        """
        base_cost = 1200  # Base cost in ms at drama 0.5
        # Scale with drama weight: higher drama → more elaborate narration
        scale = 0.8 + (self._drama_weight * 0.4)  # Range: 0.8 - 1.2
        return int(base_cost * scale)

    @property
    def coroutine_factory(
        self,
    ) -> Callable[..., Coroutine[Any, Any, str]]:
        """Return a coroutine that executes the speculative task.

        The coroutine:
        1. Calls composer.compose_turn_message() with NPC context
        2. Calls narrator agent to generate narration
        3. Returns the narration string

        Returns:
            An async callable that returns the narrated response
        """
        return self._execute

    # -- Self-cancellation ---------------------------------------------------------

    def should_cancel(self, remaining_ms: int) -> bool:
        """Return True if this task cannot fit in the remaining window."""
        return self.estimated_cost_ms > remaining_ms

    # -- Execution -----------------------------------------------------------------

    async def _execute(self) -> str:
        """Execute the speculative NPC narration task.

        Calls the composer to build the turn prompt with NPC context,
        then calls the narrator agent to generate the response.

        Returns:
            The generated narration for the NPC action
        """
        # Compose the prompt with NPC context
        # The composer needs to know:
        # - This is NPC narration (not player action)
        # - The specific NPC ID and action
        # - Current game state
        # TODO(27-6): compose_turn_message is currently a placeholder that takes
        # zero args. Once story 27-6 lands the real implementation, update this
        # call to pass npc_id, action, state, and drama_weight.
        narration = await self._composer.compose_turn_message(
            npc_id=self.npc_id,
            action=self.action,
            state=self._state,
            drama_weight=self._drama_weight,
        )
        return narration
