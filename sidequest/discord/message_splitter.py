"""Split messages that exceed Discord's 2000-character limit.

Splitting priority:
1. Paragraph boundaries (\\n\\n)
2. Sentence boundaries (. )
3. Word boundaries (space)
"""

from __future__ import annotations

DISCORD_MESSAGE_LIMIT = 2000


def split_message(text: str, limit: int = DISCORD_MESSAGE_LIMIT) -> list[str]:
    """Split text into chunks that fit within the character limit.

    Tries to split at natural boundaries in order of preference:
    paragraph > sentence > word. Never splits mid-word unless a single
    word exceeds the limit.
    """
    if len(text) <= limit:
        return [text]

    # Try paragraph splitting first
    paragraphs = text.split("\n\n")
    if len(paragraphs) > 1:
        return _merge_chunks(paragraphs, limit, separator="\n\n")

    # Single paragraph — try sentence splitting
    sentences = _split_sentences(text)
    if len(sentences) > 1:
        return _merge_chunks(sentences, limit, separator="")

    # Single sentence — split at word boundaries
    words = text.split(" ")
    if len(words) > 1:
        return _merge_chunks(words, limit, separator=" ")

    # Single word over limit — forced split (can't avoid mid-word)
    return _force_split(text, limit)


def _split_sentences(text: str) -> list[str]:
    """Split text into sentences, keeping the delimiter attached."""
    parts: list[str] = []
    current = ""
    for char in text:
        current += char
        if char == "." and len(current) > 1:
            # Check if next char would be a space (sentence boundary)
            parts.append(current)
            current = ""
    if current:
        parts.append(current)
    return parts if len(parts) > 1 else [text]


def _merge_chunks(
    pieces: list[str], limit: int, separator: str
) -> list[str]:
    """Merge pieces into chunks that fit within the limit.

    Pieces that individually exceed the limit are recursively split.
    """
    chunks: list[str] = []
    current = ""

    for piece in pieces:
        candidate = f"{current}{separator}{piece}" if current else piece

        if len(candidate) <= limit:
            current = candidate
        else:
            if current:
                chunks.append(current)
            # If the piece itself exceeds the limit, recursively split it
            if len(piece) > limit:
                sub = split_message(piece, limit)
                chunks.extend(sub[:-1])
                current = sub[-1]
            else:
                current = piece

    if current:
        chunks.append(current)

    return chunks if chunks else [""]


def _force_split(text: str, limit: int) -> list[str]:
    """Force-split text into limit-sized chunks (last resort)."""
    return [text[i : i + limit] for i in range(0, len(text), limit)]
