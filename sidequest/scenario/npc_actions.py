"""Autonomous NPC actions — beliefs trigger narrator-described NPC initiative."""

from __future__ import annotations

from pydantic import BaseModel, Field

from sidequest.genre.models import PacingAct
from sidequest.scenario.belief import BeliefState


# ---------------------------------------------------------------------------
# Act-scaled thresholds
# ---------------------------------------------------------------------------

_ACT_THRESHOLDS: dict[str, tuple[float, float]] = {
    "act_1": (0.9, 0.7),   # (confront, warn)
    "act_2": (0.8, 0.6),
    "act_3": (0.6, 0.4),
}

_SECURE_CONTRADICTION_THRESHOLD = 2  # > 2 contradictions triggers secure


def _thresholds_for_act(act: PacingAct) -> tuple[float, float]:
    """Return (confront_threshold, warn_threshold) for a pacing act."""
    return _ACT_THRESHOLDS.get(act.id, (0.8, 0.6))


# ---------------------------------------------------------------------------
# NpcAction model
# ---------------------------------------------------------------------------


class NpcAction(BaseModel):
    """An autonomous action an NPC takes based on their beliefs."""

    npc_id: str
    action_type: str  # confront, secure, warn, flee, cooperate
    description: str
    targets: list[str] = Field(default_factory=list)
    belief_basis: str = ""


# ---------------------------------------------------------------------------
# Evaluator
# ---------------------------------------------------------------------------


class NpcActionEvaluator:
    """Rule-based evaluator: determines what an NPC would do given beliefs."""

    def evaluate(
        self,
        npc_id: str,
        belief_state: BeliefState,
        current_act: PacingAct,
    ) -> NpcAction | None:
        """Evaluate whether this NPC would take autonomous action.

        Returns an NpcAction if thresholds are met, None otherwise.
        """
        confront_thresh, warn_thresh = _thresholds_for_act(current_act)

        # Find max suspicion
        max_suspicion = 0.0
        top_suspect: str | None = None
        top_basis: str = ""
        for s in belief_state.suspicions:
            if s.confidence > max_suspicion:
                max_suspicion = s.confidence
                top_suspect = s.target_npc_id
                top_basis = s.basis

        # 1. Strong suspicion → confront
        if max_suspicion > confront_thresh and top_suspect:
            return NpcAction(
                npc_id=npc_id,
                action_type="confront",
                description=(
                    f"{npc_id} confronts {top_suspect} about their suspicions"
                ),
                targets=[top_suspect],
                belief_basis=top_basis,
            )

        # 2. Multiple contradictions → secure
        if len(belief_state.contradictions) > _SECURE_CONTRADICTION_THRESHOLD:
            return NpcAction(
                npc_id=npc_id,
                action_type="secure",
                description=(
                    f"{npc_id} secures the area after detecting "
                    f"{len(belief_state.contradictions)} contradictions"
                ),
                belief_basis="contradictions detected",
            )

        # 3. Moderate suspicion → warn
        if max_suspicion > warn_thresh and top_suspect:
            return NpcAction(
                npc_id=npc_id,
                action_type="warn",
                description=(
                    f"{npc_id} warns others about {top_suspect}"
                ),
                targets=[top_suspect],
                belief_basis=top_basis,
            )

        return None

    def evaluate_all(
        self,
        beliefs: dict[str, BeliefState],
        current_act: PacingAct,
    ) -> list[NpcAction]:
        """Evaluate all dirty NPCs and return their actions."""
        actions: list[NpcAction] = []
        for npc_id, bs in beliefs.items():
            if not bs.has_actionable_change():
                continue
            action = self.evaluate(npc_id, bs, current_act)
            if action is not None:
                actions.append(action)
        return actions


# ---------------------------------------------------------------------------
# Narrator formatting
# ---------------------------------------------------------------------------


def format_npc_actions_for_narrator(actions: list[NpcAction]) -> str:
    """Format NPC actions as a narrator-ready text block."""
    if not actions:
        return ""

    lines = [
        "[NPC INITIATIVE — SCENE TRANSITION]",
        "The following NPC actions occur between scenes. Weave them into "
        "the narrative naturally — do not announce them as game mechanics.",
        "",
    ]
    for action in actions:
        targets_str = f" (targets: {', '.join(action.targets)})" if action.targets else ""
        lines.append(f"- {action.npc_id} [{action.action_type}]: {action.description}{targets_str}")

    return "\n".join(lines)
