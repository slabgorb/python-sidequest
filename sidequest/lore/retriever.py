"""LoreRetriever ABC — interface contract for all lore retrieval implementations."""

from abc import ABC, abstractmethod

from sidequest.lore.models import LoreFragment


class LoreRetriever(ABC):
    """Abstract base class for lore retrieval."""

    @abstractmethod
    async def retrieve(
        self,
        player_input: str,
        game_state,  # GameState — unannotated to avoid inspect.get_annotations(eval_str=True) failure with TYPE_CHECKING guard
        agent_name: str,
        budget_tokens: int = 200,
    ) -> list[LoreFragment]:
        """Retrieve lore fragments relevant to the current context."""
        ...

    @abstractmethod
    async def index(self, fragment: LoreFragment) -> type(None):
        """Add or update a fragment in the index."""
        ...

    def close(self) -> None:
        """Clean up resources."""

    def __del__(self) -> None:
        self.close()
