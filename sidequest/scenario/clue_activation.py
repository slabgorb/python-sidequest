"""Clue graph activation and evidence placement.

Reads a ClueGraph + ScenarioAssignment and produces placed evidence
in the world, with visibility rules, red herring marking, and
planted_by tagging.
"""

from __future__ import annotations

import random

from pydantic import BaseModel

from sidequest.genre.models import ClueGraph, ClueNode
from sidequest.scenario.engine import ScenarioAssignment


class PlacedEvidence(BaseModel):
    """A clue node that has been placed in the world."""

    clue_id: str
    clue_type: str
    location: str | None
    visibility: str
    is_red_herring: bool
    planted_by: str | None = None
    discovery_method: str
    description: str


class ClueGraphActivator:
    """Activates a ClueGraph against a ScenarioAssignment to produce placed evidence."""

    def __init__(self, clue_graph: ClueGraph, assignment: ScenarioAssignment) -> None:
        self.clue_graph = clue_graph
        self.assignment = assignment

    def activate(self) -> list[PlacedEvidence]:
        """Activate all clue nodes and return placed evidence."""
        result: list[PlacedEvidence] = []
        for node in self.clue_graph.nodes:
            result.append(self._place_node(node, force_red_herring=False))
        for node in self.clue_graph.red_herrings:
            result.append(self._place_node(node, force_red_herring=True))
        return result

    def _place_node(self, node: ClueNode, *, force_red_herring: bool) -> PlacedEvidence:
        """Convert a ClueNode into PlacedEvidence."""
        location = random.choice(node.locations) if node.locations else None
        is_red_herring = node.red_herring or force_red_herring

        planted_by = node.planted_by
        if is_red_herring and planted_by is None:
            planted_by = self.assignment.suspect_id

        return PlacedEvidence(
            clue_id=node.id,
            clue_type=node.type,
            location=location,
            visibility=node.visibility,
            is_red_herring=is_red_herring,
            planted_by=planted_by,
            discovery_method=node.discovery_method,
            description=node.description,
        )
