"""SOUL.md parser — extracts guiding principles for agent prompt injection.

Parses bold-header paragraphs (``**Name.** Body text``) from SOUL.md into
:class:`SoulPrinciple` objects. Results are cached per file path.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


@dataclass(frozen=True)
class SoulPrinciple:
    """A named guiding principle from SOUL.md."""

    name: str
    text: str


_PRINCIPLE_RE = re.compile(
    r"\*\*(?P<name>.+?)\.\*\*\s+(?P<text>.+?)(?=\n\n|\Z)",
    re.DOTALL,
)


@lru_cache(maxsize=32)
def parse_soul_md(path: Path) -> list[SoulPrinciple]:
    """Parse SOUL.md and return principles in document order.

    Returns an empty list when *path* does not exist.
    Results are cached by *path* — the file is read at most once.
    """
    if not path.is_file():
        return []

    text = path.read_text()
    return [
        SoulPrinciple(name=m.group("name"), text=m.group("text").strip())
        for m in _PRINCIPLE_RE.finditer(text)
    ]
