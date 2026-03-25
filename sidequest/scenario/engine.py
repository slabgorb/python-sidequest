"""Assignment engine — randomize hidden role, motive, method, and atmosphere."""

from __future__ import annotations

import random
from typing import Optional

from pydantic import BaseModel

from sidequest.genre.models import AssignmentMatrix, AtmosphereMatrix


class ScenarioAssignment(BaseModel):
    """The hidden assignment for a scenario session."""

    suspect_id: str
    motive: str
    method: str
    opportunity: str
    atmosphere_id: str
    weather: str
    mood_baseline: str
    player_as_role: Optional[str] = None
    concurrent_event: Optional[str] = None
    npc_mood_overrides: dict[str, str] = {}


class AssignmentEngine:
    """Reads an AssignmentMatrix + AtmosphereMatrix and produces a random assignment."""

    def __init__(
        self,
        matrix: AssignmentMatrix,
        atmosphere: AtmosphereMatrix,
    ) -> None:
        self._matrix = matrix
        self._atmosphere = atmosphere

    def assign(self, seed: Optional[int] = None, player_as_role: Optional[str] = None) -> ScenarioAssignment:
        """Pick a guilty suspect, motive, method, opportunity, and atmosphere.

        If *seed* is not None the selection is deterministic.
        """
        rng = random.Random(seed)

        # Validate
        guilty = [s for s in self._matrix.suspects if s.can_be_guilty]
        if not guilty:
            raise ValueError("Assignment matrix has no valid guilty-eligible suspects")

        if not self._atmosphere.variants:
            raise ValueError("Atmosphere matrix has no variants")

        # Pick suspect
        suspect = rng.choice(guilty)

        # Pick from suspect's own lists
        motive = rng.choice(suspect.motives)
        method = rng.choice(suspect.methods)
        opportunity = rng.choice(suspect.opportunities)

        # Pick atmosphere
        variant = rng.choice(self._atmosphere.variants)

        return ScenarioAssignment(
            suspect_id=suspect.id,
            motive=motive,
            method=method,
            opportunity=opportunity,
            atmosphere_id=variant.id,
            weather=variant.weather,
            mood_baseline=variant.mood_baseline,
            player_as_role=player_as_role,
            concurrent_event=variant.concurrent_event,
            npc_mood_overrides=variant.npc_mood_overrides,
        )
