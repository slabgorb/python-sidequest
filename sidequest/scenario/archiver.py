"""Session archiver — cumulative memory persistence for scenario packs."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from typing import Optional, Union

from pydantic import BaseModel

from sidequest.game.depth_tracker import DepthTracker
from sidequest.scenario.clue_activation import PlacedEvidence
from sidequest.scenario.engine import ScenarioAssignment


class SessionArchiver:
    """Archives scenario session results to cumulative storage."""

    def __init__(self, cumulative_dir: Path) -> None:
        self._dir = cumulative_dir

    def archive(
        self,
        assignment: ScenarioAssignment,
        outcome: str,
        clues_found: list[PlacedEvidence],
        clues_missed: list[str],
        npc_interrogation_counts: dict[str, int],
        score: Union[int, BaseModel],
        depth_tracker: Optional[DepthTracker],
    ) -> None:
        """Append a session record, save depth, and extract cumulative fragments."""
        self._dir.mkdir(parents=True, exist_ok=True)

        # Serialize score — supports both int (legacy) and Pydantic model
        if isinstance(score, BaseModel):
            score_data = score.model_dump()
        else:
            score_data = score

        # Build session record
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "assignment": assignment.model_dump(),
            "outcome": outcome,
            "clues_found": [c.clue_id for c in clues_found],
            "clues_missed": list(clues_missed),
            "npc_interrogation_counts": dict(npc_interrogation_counts),
            "score": score_data,
        }

        # Append to session_archive.jsonl
        archive_path = self._dir / "session_archive.jsonl"
        with archive_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

        # Save depth state
        if depth_tracker is not None:
            depth_tracker.save(self._dir / "depth_unlocks.yaml")

        # Extract cumulative fragments (non-red-herring clues only, deduplicated)
        self._extract_fragments(clues_found)

    def _extract_fragments(self, clues_found: list[PlacedEvidence]) -> None:
        """Append new cumulative fragments from discovered clues (skip red herrings and dupes)."""
        fragments_path = self._dir / "cumulative_fragments.jsonl"

        # Load existing fragment IDs for deduplication
        existing_ids: set[str] = set()
        if fragments_path.exists():
            for line in fragments_path.read_text(encoding="utf-8").strip().split("\n"):
                if line:
                    existing_ids.add(json.loads(line)["id"])

        new_fragments: list[dict] = []
        for clue in clues_found:
            if clue.is_red_herring:
                continue
            frag_id = f"clue_{clue.clue_id}"
            if frag_id in existing_ids:
                continue
            content = f"Evidence discovered: {clue.description}"
            new_fragments.append({
                "id": frag_id,
                "source": "scenario_cumulative",
                "content": content,
                "token_estimate": max(1, len(content.split())),
            })

        if new_fragments:
            with fragments_path.open("a", encoding="utf-8") as f:
                for frag in new_fragments:
                    f.write(json.dumps(frag) + "\n")

    def load_archive(self) -> list[dict]:
        """Load all session archive records."""
        archive_path = self._dir / "session_archive.jsonl"
        if not archive_path.exists():
            return []
        records = []
        for line in archive_path.read_text(encoding="utf-8").strip().split("\n"):
            if line:
                records.append(json.loads(line))
        return records

    def load_cumulative_fragments(self) -> list[dict]:
        """Load all cumulative fragments."""
        fragments_path = self._dir / "cumulative_fragments.jsonl"
        if not fragments_path.exists():
            return []
        fragments = []
        for line in fragments_path.read_text(encoding="utf-8").strip().split("\n"):
            if line:
                fragments.append(json.loads(line))
        return fragments


def build_world_depth_context(depth_tracker: DepthTracker) -> str:
    """Build a [WORLD DEPTH] narrator context block for enriched NPCs.

    Returns empty string when no NPCs have depth > 0.
    """
    depths = {npc: d for npc, d in depth_tracker.all_depths().items() if d > 0}
    if not depths:
        return ""

    lines = ["[WORLD DEPTH]"]
    lines.append(
        "The following NPCs have been encountered in previous scenarios. "
        "They do not recognize the player — the player character is new to them. "
        "Use their enriched depth tier to inform how much hidden detail they may reveal."
    )
    lines.append("")
    for npc_id, tier in sorted(depths.items()):
        lines.append(f"- {npc_id}: depth tier {tier}")
    return "\n".join(lines)
