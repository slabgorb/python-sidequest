"""Scenario context — returning investigator + hidden-role aside routing."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.scenario.engine import ScenarioAssignment


def build_returning_investigator_context(records: list[dict]) -> str:
    """Build a narrator context block from prior session archive records.

    Returns empty string when there are no prior sessions.
    """
    if not records:
        return ""

    total = len(records)
    solved = sum(1 for r in records if r.get("outcome") == "solved")
    overalls = [r["score"]["overall"] for r in records if "score" in r]
    avg_rating = round(sum(overalls) / len(overalls)) if overalls else 0

    lines = ["[RETURNING DETECTIVE]"]
    lines.append(
        f"This detective has a prior track record of {total} cases "
        f"({solved} solved, {total - solved} unsolved)."
    )
    lines.append(f"Average detective rating: {avg_rating}/10.")

    if total == 1:
        score = records[0].get("score", {})
        lines.append(
            f"Previous case headline: {score.get('headline', 'Unknown')}. "
            f"Rating: {score.get('overall', '?')}/10."
        )
    else:
        lines.append(f"Across {total} sessions, their reputation precedes them.")
        for i, r in enumerate(records, 1):
            s = r.get("score", {})
            outcome = r.get("outcome", "unknown")
            lines.append(f"  Case {i}: {outcome} (rating {s.get('overall', '?')}/10)")

    return "\n".join(lines)


def build_aside_context(aside_text: str, assignment: ScenarioAssignment) -> str:
    """Wrap a player's aside with role context for the narrator.

    Returns empty string for empty aside text.
    """
    if not aside_text:
        return ""

    if assignment.player_as_role:
        return (
            f"[PRIVATE — NARRATOR ONLY]\n"
            f"Hidden role player ({assignment.player_as_role}) — guilty suspect "
            f"({assignment.suspect_id}) aside:\n"
            f"{aside_text}"
        )

    return f"[NARRATOR ONLY]\nPlayer aside:\n{aside_text}"
