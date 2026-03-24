"""LoreFragment model — the atomic unit of RAG lore retrieval."""

from __future__ import annotations

from dataclasses import dataclass, field

VALID_SOURCES = frozenset({"genre_pack", "lore_established", "npc", "quest", "character_anchor"})


@dataclass
class LoreFragment:
    """A single fragment of lore retrievable by the RAG system."""

    id: str
    source: str
    content: str
    token_estimate: int
    score: float = 0.0
    metadata: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.source not in VALID_SOURCES:
            raise ValueError(
                f"Invalid source {self.source!r}. Must be one of {sorted(VALID_SOURCES)}"
            )
