"""LoreRetriever ABC — interface contract for all lore retrieval implementations."""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from sidequest.lore.models import LoreFragment

if TYPE_CHECKING:
    from sidequest.game.state import GameState


class LoreRetriever(ABC):
    """Abstract base class for lore retrieval."""

    @abstractmethod
    def retrieve(
        self,
        player_input: str,
        game_state,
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
