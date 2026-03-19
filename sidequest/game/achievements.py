"""Trope-based achievements — unlock on trope stage progression or subversion."""

from __future__ import annotations

from pydantic import BaseModel, Field

from sidequest.game.state import TropeState, TropeStatus


class Achievement(BaseModel):
    """A single achievement definition tied to a trope lifecycle event."""

    id: str
    name: str
    description: str
    trope_id: str
    trigger_status: str  # "activated", "progressing", "resolved", "subverted"
    emoji: str = ""


class AchievementTracker(BaseModel):
    """Watches trope transitions and fires matching achievements."""

    achievements: list[Achievement] = Field(default_factory=list)
    earned: set[str] = Field(default_factory=set)

    def check(self, trope: TropeState, *, old_status: TropeStatus) -> list[Achievement]:
        """Check a trope transition and return newly earned achievements."""
        if trope.status == old_status:
            return []

        # Determine which trigger statuses match this transition
        triggers: set[str] = set()
        if trope.status == TropeStatus.ACTIVE:
            triggers.add("activated")
        elif trope.status == TropeStatus.PROGRESSING:
            triggers.add("progressing")
        elif trope.status == TropeStatus.RESOLVED:
            triggers.add("resolved")
            if any(note.lower().startswith("subverted") for note in trope.notes):
                triggers.add("subverted")

        newly_earned = []
        for achievement in self.achievements:
            if achievement.id in self.earned:
                continue
            if achievement.trope_id != trope.trope_definition_id:
                continue
            if achievement.trigger_status in triggers:
                newly_earned.append(achievement)
                self.earned.add(achievement.id)

        return newly_earned

    def get_all_earned(self) -> list[Achievement]:
        """Return full Achievement objects for all earned IDs."""
        return [a for a in self.achievements if a.id in self.earned]
