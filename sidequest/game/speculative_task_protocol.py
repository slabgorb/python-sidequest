"""SpeculativeTaskProtocol — unified interface for speculative tasks.

Story 32-2: Unify SpeculativeTask interface.

Defines the structural Protocol that both NpcSpeculativeTask and
PlayerActionSpeculativeTask satisfy, allowing PlaybackScheduler to
operate on them uniformly without isinstance checks.
"""

from __future__ import annotations

from typing import Any, Callable, Coroutine, Protocol, runtime_checkable


@runtime_checkable
class SpeculativeTaskProtocol(Protocol):
    """Structural protocol for speculative tasks run during playback windows."""

    priority: int
    name: str
    estimated_cost_ms: int
    coroutine_factory: Callable[..., Coroutine[Any, Any, Any]]

    def should_cancel(self, remaining_ms: int) -> bool:
        """Return True if this task cannot fit in the remaining window."""
        ...
