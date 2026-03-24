"""Pacing clock runtime — scene budget with act structure."""

from __future__ import annotations

from sidequest.genre.models import (
    PacingAct,
    PacingClock,
    PacingEscalationBeat,
    PressureEvent,
)


class PacingClockRuntime:
    """Tracks scene consumption through a pacing clock's act structure."""

    def __init__(
        self,
        config: PacingClock,
        snapshot: dict | None = None,
    ) -> None:
        self._config = config
        if snapshot is not None:
            self._scenes_consumed: int = snapshot["scenes_consumed"]
            self._triggered_events: list[PressureEvent] = [
                PressureEvent(**e) for e in snapshot.get("triggered_events", [])
            ]
        else:
            self._scenes_consumed = 0
            self._triggered_events: list[PressureEvent] = []

    @property
    def scenes_consumed(self) -> int:
        return self._scenes_consumed

    @property
    def scenes_remaining(self) -> int:
        return self._config.scene_budget - self._scenes_consumed

    @property
    def progression(self) -> float:
        if self._config.scene_budget == 0:
            return 0.0
        return self._scenes_consumed / self._config.scene_budget

    @property
    def current_act(self) -> PacingAct:
        cumulative = 0
        for act in self._config.acts:
            cumulative += act.scenes
            if self._scenes_consumed < cumulative:
                return act
        return self._config.acts[-1]

    def advance_scene(self) -> list[PressureEvent]:
        """Advance one scene. Returns newly-triggered pressure events."""
        if self._scenes_consumed >= self._config.scene_budget:
            raise RuntimeError("budget exhausted")
        self._scenes_consumed += 1
        new_events: list[PressureEvent] = []
        for pe in self._config.pressure_events:
            if pe.at_scene == self._scenes_consumed and pe not in self._triggered_events:
                self._triggered_events.append(pe)
                new_events.append(pe)
        return new_events

    def pressure_events(self) -> list[PressureEvent]:
        """All pressure events triggered so far."""
        return list(self._triggered_events)

    def active_escalation_beats(self) -> list[PacingEscalationBeat]:
        """Escalation beats whose threshold <= current progression."""
        return [
            b for b in self._config.escalation_beats
            if b.at <= self.progression
        ]

    def is_finale(self) -> bool:
        """True when in the final act."""
        return self.current_act is self._config.acts[-1]

    def snapshot(self) -> dict:
        """Serializable state snapshot for session persistence."""
        return {
            "scenes_consumed": self._scenes_consumed,
            "scenes_remaining": self.scenes_remaining,
            "current_act": self.current_act.id,
            "is_finale": self.is_finale(),
            "progression": self.progression,
            "triggered_events": [e.model_dump() for e in self._triggered_events],
        }
