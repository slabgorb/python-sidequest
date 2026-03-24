"""Accusation mechanic — formal accusation, evidence evaluation, and consequences."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, field_validator

from sidequest.genre.models import ScenarioNpc
from sidequest.scenario.clue_activation import PlacedEvidence
from sidequest.scenario.engine import ScenarioAssignment
from sidequest.scenario.pacing import PacingClockRuntime


class Accusation(BaseModel):
    """A player's formal accusation against a suspect."""

    accused_name: str
    reasoning: str
    evidence_cited: list[str]
    confidence_level: float

    @field_validator("confidence_level")
    @classmethod
    def _check_confidence(cls, v: float) -> float:
        if v < 0 or v > 1:
            raise ValueError("confidence_level must be between 0 and 1")
        return v

    @field_validator("evidence_cited")
    @classmethod
    def _check_evidence_not_empty(cls, v: list[str]) -> list[str]:
        if len(v) == 0:
            raise ValueError("evidence_cited must not be empty")
        return v

    @field_validator("reasoning")
    @classmethod
    def _check_reasoning_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("reasoning must not be blank")
        return v

    @field_validator("accused_name")
    @classmethod
    def _check_accused_name_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("accused_name must not be blank")
        return v


class Verdict(Enum):
    """Outcome of an accusation."""

    CORRECT = "correct"
    INCORRECT = "incorrect"
    PARTIAL = "partial"


class AccusationResult(BaseModel):
    """Result of resolving an accusation."""

    verdict: Verdict
    consequence_description: str
    state_updates: dict[str, Any]


class AccusationResolver:
    """Evaluates accusations against the hidden assignment."""

    PROGRESSION_THRESHOLD = 0.6

    def __init__(
        self,
        assignment: ScenarioAssignment,
        discovered_clues: list[PlacedEvidence],
        pacing: PacingClockRuntime,
        npcs: list[ScenarioNpc],
    ) -> None:
        self._assignment = assignment
        self._discovered_clues = {e.clue_id: e for e in discovered_clues}
        self._pacing = pacing
        self._npcs = {npc.id: npc for npc in npcs}
        self._history: list[dict[str, Any]] = []

    def can_accuse(self) -> bool:
        """True when pacing progression >= threshold."""
        return self._pacing.progression >= self.PROGRESSION_THRESHOLD

    def validate_evidence(self, evidence_cited: list[str]) -> list[str]:
        """Validate cited evidence against discovered clues. Returns error strings."""
        if not evidence_cited:
            return ["Must cite at least one piece of evidence"]
        errors: list[str] = []
        for clue_id in evidence_cited:
            if clue_id not in self._discovered_clues:
                errors.append(f"Evidence '{clue_id}' has not been discovered")
        return errors

    def resolve(self, accusation: Accusation) -> AccusationResult:
        """Evaluate an accusation and return the result with consequences."""
        if not self.can_accuse():
            raise RuntimeError(
                f"Cannot accuse: progression {self._pacing.progression:.1%} "
                f"is below {self.PROGRESSION_THRESHOLD:.0%} threshold"
            )

        accused = accusation.accused_name
        if accused not in self._npcs:
            raise ValueError(f"NPC '{accused}' is unknown in this scenario")

        self._history.append({
            "accused": accused,
            "evidence": accusation.evidence_cited,
            "confidence": accusation.confidence_level,
        })

        is_correct_suspect = accused == self._assignment.suspect_id

        if is_correct_suspect:
            has_strong_evidence = self._has_strong_evidence(accusation)
            if has_strong_evidence:
                return self._resolve_correct(accusation)
            else:
                return self._resolve_partial(accusation)
        else:
            return self._resolve_incorrect(accusation)

    def _has_strong_evidence(self, accusation: Accusation) -> bool:
        """Check if cited evidence strongly implicates the guilty suspect."""
        guilty_id = self._assignment.suspect_id
        npc = self._npcs.get(guilty_id)
        breaking = set(npc.when_guilty.breaking_evidence) if npc else set()

        for clue_id in accusation.evidence_cited:
            evidence = self._discovered_clues.get(clue_id)
            if evidence and evidence.is_red_herring:
                continue
            if clue_id in breaking:
                return True
        return False

    def _resolve_correct(self, accusation: Accusation) -> AccusationResult:
        npc = self._npcs[accusation.accused_name]
        return AccusationResult(
            verdict=Verdict.CORRECT,
            consequence_description=(
                f"{npc.name} is confronted with the evidence and the truth is revealed."
            ),
            state_updates={
                "resolved": True,
                "transition": "epilogue",
                "accusation_record": {
                    "accused": accusation.accused_name,
                    "verdict": "correct",
                    "confidence": accusation.confidence_level,
                },
                "accusation_count": len(self._history),
                "confession_seed": npc.when_guilty.truth,
            },
        )

    def _resolve_incorrect(self, accusation: Accusation) -> AccusationResult:
        accused_npc = self._npcs[accusation.accused_name]
        attempt = len(self._history)
        pressure = 0.1 * attempt

        # Real culprit relaxes
        npc_updates: dict[str, Any] = {
            accusation.accused_name: {"cooperation_drop": -0.2},
            self._assignment.suspect_id: {"suspicion_change": -0.1},
        }

        return AccusationResult(
            verdict=Verdict.INCORRECT,
            consequence_description=(
                f"{accused_npc.name} rebuts the accusation, providing an alibi."
            ),
            state_updates={
                "resolved": False,
                "pressure_increase": pressure,
                "npc_updates": npc_updates,
                "accusation_record": {
                    "accused": accusation.accused_name,
                    "verdict": "incorrect",
                    "confidence": accusation.confidence_level,
                },
                "accusation_count": len(self._history),
                "rebuttal_seed": accused_npc.when_innocent.actual_activity,
            },
        )

    def _resolve_partial(self, accusation: Accusation) -> AccusationResult:
        npc = self._npcs[accusation.accused_name]
        # Find evidence the player hasn't cited that would be strong
        breaking = set(npc.when_guilty.breaking_evidence)
        cited = set(accusation.evidence_cited)
        gaps = list(breaking - cited)

        return AccusationResult(
            verdict=Verdict.PARTIAL,
            consequence_description=(
                f"The accusation against {npc.name} has merit, but the evidence is insufficient."
            ),
            state_updates={
                "resolved": False,
                "investigation_reopened": True,
                "evidentiary_gaps": gaps,
                "new_leads": gaps if gaps else ["further_investigation"],
                "accusation_record": {
                    "accused": accusation.accused_name,
                    "verdict": "partial",
                    "confidence": accusation.confidence_level,
                },
                "accusation_count": len(self._history),
            },
        )
