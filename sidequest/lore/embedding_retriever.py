"""EmbeddingLoreRetriever — sentence-transformers embedding + SQLite-vec search."""

from __future__ import annotations

import asyncio
from typing import Any

try:
    from sentence_transformers import SentenceTransformer
except ImportError:  # pragma: no cover
    SentenceTransformer = None  # type: ignore[assignment,misc]

from sidequest.lore.models import LoreFragment
from sidequest.lore.retriever import LoreRetriever
from sidequest.lore.store import LoreStore


class EmbeddingLoreRetriever(LoreRetriever):
    """Retrieves lore fragments via sentence-transformer embeddings and SQLite-vec search."""

    def __init__(
        self,
        store: LoreStore,
        model_name: str = "all-MiniLM-L6-v2",
        top_k: int = 5,
        threshold: float = 0.3,
    ) -> None:
        self._store = store
        self._top_k = top_k
        self._threshold = threshold
        self._model = SentenceTransformer(model_name)

    def retrieve(
        self,
        player_input: str,
        game_state: Any,
        agent_name: str,
        budget_tokens: int = 200,
    ) -> list[LoreFragment]:
        """Retrieve lore fragments relevant to the current context."""
        location = getattr(game_state, "location", None)
        if location:
            query = f"{player_input} {location}"
        else:
            query = player_input

        embedding = self._model.encode(query)
        embedding_list = embedding.tolist()

        loop = asyncio.get_event_loop()
        results: list[tuple[LoreFragment, float]] = loop.run_until_complete(
            self._store.search(embedding_list, top_k=self._top_k, threshold=self._threshold)
        )

        if not results:
            return []

        fragments: list[LoreFragment] = []
        token_total = 0
        for fragment, _score in results:
            if fragments and token_total + fragment.token_estimate > budget_tokens:
                break
            token_total += fragment.token_estimate
            fragments.append(fragment)

        return fragments

    async def index(self, fragment: LoreFragment) -> None:
        """Embed fragment content and store it."""
        embedding = self._model.encode(fragment.content)
        await self._store.insert(fragment, embedding.tolist())

    def close(self) -> None:
        """Delegate to store.close()."""
        loop = asyncio.get_event_loop()
        loop.run_until_complete(self._store.close())
