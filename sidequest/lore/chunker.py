"""Auto-chunk genre pack lore fields into LoreFragment objects at load time."""

from __future__ import annotations

import re

from sidequest.genre.models import Lore
from sidequest.lore.models import LoreFragment

# Minimum chunk length — shorter chunks merge into the previous one.
_MIN_CHUNK_LEN = 20

# Ordered text fields to process from Lore.
_TEXT_FIELDS = ("history", "cosmology", "geography")


def _estimate_tokens(text: str) -> int:
    """Estimate token count: max(1, word_count * 4 // 3)."""
    return max(1, len(text.split()) * 4 // 3)


def _slugify(name: str) -> str:
    """Convert faction name to a URL-friendly slug."""
    slug = name.lower()
    # Replace spaces with hyphens
    slug = slug.replace(" ", "-")
    # Remove non-alphanumeric characters (keep hyphens)
    slug = re.sub(r"[^a-z0-9\-\u00C0-\u024F]", "", slug)
    # Collapse consecutive hyphens
    slug = re.sub(r"-{2,}", "-", slug)
    # Strip leading/trailing hyphens
    slug = slug.strip("-")
    return slug


def _split_paragraphs(text: str) -> list[str]:
    """Split text on double-newlines, strip each chunk, drop empties, merge short ones."""
    raw = text.split("\n\n")
    stripped = [p.strip() for p in raw]
    stripped = [p for p in stripped if p]
    if not stripped:
        return []

    # Merge short chunks into previous
    merged: list[str] = [stripped[0]]
    for chunk in stripped[1:]:
        if len(chunk) < _MIN_CHUNK_LEN:
            merged[-1] = merged[-1] + "\n\n" + chunk
        else:
            merged.append(chunk)

    return merged


def chunk_lore(lore: Lore) -> list[LoreFragment]:
    """Chunk a Lore object into a list of LoreFragment for RAG indexing."""
    fragments: list[LoreFragment] = []

    # Process text fields in defined order
    for field_name in _TEXT_FIELDS:
        text = getattr(lore, field_name, "")
        paragraphs = _split_paragraphs(text)
        for idx, content in enumerate(paragraphs):
            fragments.append(
                LoreFragment(
                    id=f"genre:{field_name}:{idx}",
                    source="genre_pack",
                    content=content,
                    token_estimate=_estimate_tokens(content),
                    score=0.0,
                    metadata={"field": field_name},
                )
            )

    # Process factions in input order
    for faction in lore.factions:
        slug = _slugify(faction.name)
        disposition = faction.disposition
        content = f"{faction.name}: {faction.description} (disposition: {disposition})"
        fragments.append(
            LoreFragment(
                id=f"genre:faction:{slug}",
                source="genre_pack",
                content=content,
                token_estimate=_estimate_tokens(content),
                score=0.0,
                metadata={"field": "faction", "disposition": disposition},
            )
        )

    return fragments
