"""NPC depth tracking — persistent cross-session depth unlocks."""

from __future__ import annotations

from pathlib import Path

import yaml


class DepthTracker:
    """Tracks NPC depth tiers across scenario sessions."""

    def __init__(self) -> None:
        self._depths: dict[str, int] = {}

    def get_depth(self, npc_id: str) -> int:
        """Return the depth tier for an NPC (0 if unknown)."""
        return self._depths.get(npc_id, 0)

    def unlock(self, npc_id: str, depth: int) -> None:
        """Set an NPC's depth tier. Never downgrades. Rejects negative."""
        if depth < 0:
            raise ValueError(f"Depth must be non-negative, got {depth}")
        current = self._depths.get(npc_id, 0)
        if depth > current:
            self._depths[npc_id] = depth

    def all_depths(self) -> dict[str, int]:
        """Return a dict of all NPC depth tiers."""
        return dict(self._depths)

    def save(self, path: Path) -> None:
        """Write depth state to a YAML file."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.dump(self._depths, default_flow_style=False), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> DepthTracker:
        """Load depth state from a YAML file. Returns empty tracker if missing."""
        tracker = cls()
        if path.exists():
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                tracker._depths = {str(k): int(v) for k, v in data.items()}
        return tracker
