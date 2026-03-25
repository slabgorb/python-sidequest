"""Session scoring — detective rating algorithm and newspaper article generation."""

from __future__ import annotations

from pydantic import BaseModel, field_validator

from sidequest.scenario.engine import ScenarioAssignment


class SessionScore(BaseModel):
    """Post-session detective rating with newspaper writeup."""

    speed: int
    accuracy: int
    thoroughness: int
    overall: int
    headline: str
    article_text: str

    @field_validator("speed", "accuracy", "thoroughness", "overall")
    @classmethod
    def _must_be_1_to_10(cls, v: int) -> int:
        if not (1 <= v <= 10):
            raise ValueError(f"Score must be between 1 and 10, got {v}")
        return v


class ScenarioScorer:
    """Computes detective ratings from session data."""

    def __init__(self, scene_budget: int) -> None:
        self._budget = scene_budget

    def compute_speed(self, scenes_used: int) -> int:
        """1-10, inverse of scenes_used / budget."""
        if self._budget <= 1:
            return 1
        ratio = (scenes_used - 1) / (self._budget - 1)
        raw = 10 - ratio * 9
        return max(1, min(10, round(raw)))

    def compute_accuracy(self, false_accusations: int) -> int:
        """1-10, penalized by false accusations."""
        raw = 10 - false_accusations * 2
        return max(1, min(10, round(raw)))

    def compute_thoroughness(self, clues_found: int, total_clues: int) -> int:
        """1-10, based on evidence completeness percentage."""
        if total_clues == 0:
            return 10
        ratio = clues_found / total_clues
        raw = 1 + ratio * 9
        return max(1, min(10, round(raw)))

    def compute_overall(self, speed: int, accuracy: int, thoroughness: int) -> int:
        """Weighted average of the three component scores."""
        weighted = speed * 0.25 + accuracy * 0.45 + thoroughness * 0.30
        return max(1, min(10, round(weighted)))

    def score(
        self,
        scenes_used: int,
        false_accusations: int,
        clues_found: int,
        total_clues: int,
        outcome: str,
        assignment: ScenarioAssignment,
    ) -> SessionScore:
        """Full scoring pipeline — compute scores and generate newspaper article."""
        speed = self.compute_speed(scenes_used)
        accuracy = self.compute_accuracy(false_accusations)
        thoroughness = self.compute_thoroughness(clues_found, total_clues)
        overall = self.compute_overall(speed, accuracy, thoroughness)

        headline = self._generate_headline(outcome, overall, assignment)
        article_text = self._generate_article(
            outcome, speed, accuracy, thoroughness, overall, assignment,
        )

        return SessionScore(
            speed=speed,
            accuracy=accuracy,
            thoroughness=thoroughness,
            overall=overall,
            headline=headline,
            article_text=article_text,
        )

    def _generate_headline(
        self, outcome: str, overall: int, assignment: ScenarioAssignment,
    ) -> str:
        if outcome == "solved":
            if overall >= 8:
                return "BRILLIANT DETECTIVE CRACKS THE CASE"
            elif overall >= 5:
                return "SUSPECT APPREHENDED IN LOCAL INVESTIGATION"
            else:
                return "CASE CLOSED AFTER LENGTHY INVESTIGATION"
        else:
            if overall >= 5:
                return "MYSTERY REMAINS UNSOLVED DESPITE EFFORTS"
            else:
                return "BUNGLING INVESTIGATION LEAVES CASE COLD"

    def _generate_article(
        self,
        outcome: str,
        speed: int,
        accuracy: int,
        thoroughness: int,
        overall: int,
        assignment: ScenarioAssignment,
    ) -> str:
        if outcome == "solved":
            p1 = (
                f"A determined investigator has brought the case to a close, "
                f"identifying the suspect responsible for the crime. "
                f"The motive was traced back to {assignment.motive}, "
                f"with the method of {assignment.method} confirmed by evidence."
            )
            p2 = (
                f"The detective earned an overall rating of {overall} out of 10. "
                f"Speed was rated {speed}, accuracy {accuracy}, "
                f"and thoroughness {thoroughness}. "
                f"The citizens can rest easier tonight."
            )
        else:
            p1 = (
                f"Despite an extensive investigation, the case remains unsolved. "
                f"The perpetrator continues to elude authorities, "
                f"leaving the community on edge."
            )
            p2 = (
                f"The detective's performance was rated {overall} out of 10 overall. "
                f"Speed: {speed}, accuracy: {accuracy}, thoroughness: {thoroughness}. "
                f"Authorities urge anyone with information to come forward."
            )
        return f"{p1}\n\n{p2}"
