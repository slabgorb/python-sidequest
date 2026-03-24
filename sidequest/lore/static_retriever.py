"""StaticLoreRetriever — returns all lore fragments always, no filtering."""

from sidequest.genre.models import Lore
from sidequest.lore.models import LoreFragment
from sidequest.lore.retriever import LoreRetriever


class StaticLoreRetriever(LoreRetriever):
    """Drop-in default retriever that returns every fragment regardless of query."""

    def __init__(self, lore: Lore) -> None:
        self._fragments: list[LoreFragment] = []
        for field_name in ("history", "cosmology", "geography"):
            content = getattr(lore, field_name, "")
            if content:
                self._fragments.append(
                    LoreFragment(
                        id=f"static:{field_name}",
                        source="genre_pack",
                        content=content,
                        token_estimate=len(content.split()) * 4 // 3,
                        score=1.0,
                    )
                )
        for faction in lore.factions:
            slug = faction.name.lower().replace(" ", "-")
            self._fragments.append(
                LoreFragment(
                    id=f"static:faction:{slug}",
                    source="genre_pack",
                    content=faction.description,
                    token_estimate=len(faction.description.split()) * 4 // 3,
                    score=1.0,
                )
            )

    async def retrieve(
        self,
        player_input: str,
        game_state,
        agent_name: str,
        budget_tokens: int = 200,
    ) -> list[LoreFragment]:
        return list(self._fragments)

    async def index(self, fragment: LoreFragment) -> type(None):
        self._fragments.append(fragment)
