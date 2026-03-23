"""Session persistence — JSONL narrative log."""

from __future__ import annotations

import json
from pathlib import Path


class NarrativeLog:
    """Append-only JSONL log of narrative events."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def append(self, entry: dict) -> None:
        """Append a single entry as a JSON line."""
        with self.path.open("a") as f:
            f.write(json.dumps(entry) + "\n")

    def load(self) -> list[dict]:
        """Load all entries from the JSONL file."""
        if not self.path.exists():
            return []
        text = self.path.read_text().strip()
        if not text:
            return []
        return [json.loads(line) for line in text.split("\n")]


class TypedNarrativeLog(NarrativeLog):
    """NarrativeLog that returns typed NarrativeEntry objects on load."""

    def load(self) -> list:
        """Load all entries as NarrativeEntry objects."""
        from sidequest.game.narrative_models import NarrativeEntry

        raw_entries = super().load()
        return [NarrativeEntry.model_validate(e) for e in raw_entries]
