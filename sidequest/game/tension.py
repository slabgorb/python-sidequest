"""Dual-track tension model for combat pacing (Epic 29).

Combines a gambler's ramp action track with HP-based stakes to produce
a drama_weight signal (0.0-1.0) that drives narration length, voice
delivery, and rendering decisions.

PRD: docs/prd-combat-pacing.md
"""

from __future__ import annotations

import enum
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.game.character import Character


class CombatEvent(str, enum.Enum):
    """Events that inject temporary tension spikes."""

    CRITICAL_HIT = "critical_hit"
    KILLING_BLOW = "killing_blow"
    DEATH_SAVE_FAIL = "death_save_fail"
    DEATH_SAVE_SUCCESS = "death_save_success"
    FIRST_BLOOD = "first_blood"
    LAST_STANDING = "last_standing"
    NEAR_MISS = "near_miss"


# Spike magnitude and per-turn decay for each event type.
_SPIKE_TABLE: dict[CombatEvent, tuple[float, float]] = {
    CombatEvent.CRITICAL_HIT: (0.30, 0.15),
    CombatEvent.KILLING_BLOW: (0.40, 0.20),
    CombatEvent.DEATH_SAVE_FAIL: (0.35, 0.15),
    CombatEvent.DEATH_SAVE_SUCCESS: (0.25, 0.10),
    CombatEvent.FIRST_BLOOD: (0.20, 0.10),
    CombatEvent.LAST_STANDING: (0.40, 0.15),
    CombatEvent.NEAR_MISS: (0.10, 0.05),
}


@dataclass
class _ActiveSpike:
    remaining: float
    decay: float


_DEFAULT_ENCOUNTER_BASE: float = 0.10


@dataclass
class TensionTracker:
    """Tracks combat tension across turns via dual-track model.

    Args:
        encounter_base: Starting tension floor (0.0-1.0). Defaults to 0.10
            for random encounters; higher for boss fights, ambushes, etc.
        encounter_base_tension: Genre-pack-defined mapping of encounter type
            to base tension value (e.g., {"ambush": 0.7, "social": 0.2}).
            When provided with encounter_type, overrides encounter_base.
        encounter_type: The type of encounter (e.g., "random", "ambush",
            "boss"). Used to look up the base tension from
            encounter_base_tension dict.
    """

    encounter_base: float = _DEFAULT_ENCOUNTER_BASE
    encounter_base_tension: dict[str, float] | None = field(default=None)
    encounter_type: str = "random"
    boring_streak: int = field(default=0, init=False)
    _active_spikes: list[_ActiveSpike] = field(default_factory=list, init=False)
    _cooldown_remaining: int = field(default=0, init=False)

    def __post_init__(self) -> None:
        if self.encounter_base_tension is not None:
            for etype, val in self.encounter_base_tension.items():
                if not 0.0 <= val <= 1.0:
                    raise ValueError(
                        f"encounter_base_tension[{etype!r}] must be between "
                        f"0.0 and 1.0, got {val}"
                    )
            if self.encounter_type in self.encounter_base_tension:
                self.encounter_base = self.encounter_base_tension[self.encounter_type]
            elif "random" in self.encounter_base_tension:
                self.encounter_base = self.encounter_base_tension["random"]
            else:
                self.encounter_base = _DEFAULT_ENCOUNTER_BASE

        if not 0.0 <= self.encounter_base <= 1.0:
            raise ValueError(
                f"encounter_base must be between 0.0 and 1.0, got {self.encounter_base}"
            )

    def update(
        self,
        events: list[CombatEvent],
        combatants: list[Character],
        is_boring: bool,
    ) -> float:
        """Compute drama_weight for this combat turn.

        Args:
            events: Combat events that occurred this turn.
            combatants: All combatants (PCs and enemies) with current HP.
            is_boring: Whether this turn was uneventful (miss, block, etc.).

        Returns:
            drama_weight float in [0.0, 1.0].

        Raises:
            ValueError: If no active combatants remain.
        """
        # Decay existing spikes before this turn's calculation.
        self._decay_spikes()

        # --- Action track (gambler's ramp) ---
        action_tension = min(
            self.encounter_base + 0.15 * self.boring_streak, 0.85
        )

        # --- Stakes track (HP thresholds) ---
        stakes_tension = self._compute_stakes(combatants)

        # --- Event spikes ---
        for event in events:
            magnitude, decay = _SPIKE_TABLE[event]
            self._active_spikes.append(_ActiveSpike(remaining=magnitude, decay=decay))

        total_spike = sum(s.remaining for s in self._active_spikes)

        # --- Compose drama_weight ---
        drama_weight = min(max(action_tension, stakes_tension) + total_spike, 1.0)

        # --- Cooldown after climax ---
        if self._cooldown_remaining > 0:
            # Only reset cooldown if new climactic events occur during cooldown
            if events and drama_weight > 0.80:
                self._cooldown_remaining = 2  # reset counter on new climax
            else:
                self._cooldown_remaining -= 1
            drama_weight = min(drama_weight, 0.35)
        elif drama_weight > 0.80:
            self._cooldown_remaining = 2

        # --- Update boring streak ---
        if events:
            self.boring_streak = 0
        elif is_boring and not self._active_spikes:
            self.boring_streak += 1

        return drama_weight

    def _decay_spikes(self) -> None:
        """Decay all active spikes and remove expired ones."""
        for spike in self._active_spikes:
            spike.remaining -= spike.decay
        self._active_spikes = [s for s in self._active_spikes if s.remaining > 0.001]

    @staticmethod
    def _compute_stakes(combatants: list[Character]) -> float:
        """Compute stakes tension from HP thresholds across all active combatants."""
        active = [c for c in combatants if c.hp > 0]
        if not active:
            if not combatants:
                raise ValueError("No combatants provided")
            raise ValueError("No active combatants remain")

        min_hp_pct = min(c.hp / c.max_hp for c in active)

        if min_hp_pct <= 0.10:
            return 0.90
        if min_hp_pct <= 0.25:
            return 0.70
        if min_hp_pct <= 0.50:
            return 0.50
        if min_hp_pct <= 0.75:
            return 0.30
        return 0.10


@dataclass
class PacingTelemetry:
    """Tracks time_to_next_input — elapsed seconds between narrative response
    completion and the next player input.

    Usage:
        telemetry = PacingTelemetry()
        # After narrator response is delivered:
        telemetry.mark_response_sent()
        # When player sends next input:
        elapsed = telemetry.mark_input_received()
    """

    _response_sent_at: float | None = field(default=None, init=False, repr=False)
    samples: list[float] = field(default_factory=list)

    def mark_response_sent(self) -> None:
        """Record the timestamp when a narrative response is delivered."""
        self._response_sent_at = time.monotonic()

    def mark_input_received(self) -> float | None:
        """Record player input and return elapsed seconds since last response.

        Returns None if no response timestamp was recorded (e.g., first input).
        """
        if self._response_sent_at is None:
            return None
        elapsed = time.monotonic() - self._response_sent_at
        self.samples.append(elapsed)
        self._response_sent_at = None
        return elapsed

    @property
    def last(self) -> float | None:
        """Most recent time_to_next_input sample, or None."""
        return self.samples[-1] if self.samples else None

    @property
    def mean(self) -> float | None:
        """Mean of all samples, or None if empty."""
        if not self.samples:
            return None
        return sum(self.samples) / len(self.samples)

    def summary(self) -> dict:
        """Return a telemetry summary dict for session persistence."""
        return {
            "sample_count": len(self.samples),
            "last": self.last,
            "mean": self.mean,
            "samples": list(self.samples),
        }


def drama_weight_to_pacing_hint(drama_weight: float | None) -> str:
    """Convert drama_weight to a narrator pacing instruction.

    Maps the 0.0-1.0 drama_weight signal to sentence targets and style
    guidance that the narrator uses to calibrate narration length.

    Args:
        drama_weight: Tension signal from TensionTracker, or None for default.

    Returns:
        A pacing instruction string for narrator prompt injection.
    """
    if drama_weight is None:
        return (
            "Pacing: Use 2-3 sentences. Standard combat narration with "
            "grounded detail."
        )

    if drama_weight < 0.30:
        return (
            "Pacing: 1 sentence. Punchy, rapid combat narration. "
            "Keep it short and sharp — the action is routine."
        )

    if drama_weight <= 0.50:
        return (
            "Pacing: 2-3 sentences. Standard combat flow with grounded "
            "detail. Describe the action clearly without lingering."
        )

    if drama_weight <= 0.70:
        return (
            "Pacing: 3-4 sentences. Rising tension — sensory detail "
            "increases. The fight is getting serious; let the reader feel it."
        )

    return (
        "Pacing: 4-6 sentences. Full cinematic treatment. The camera slows "
        "down, stakes are visible, every detail matters. This is the moment "
        "the players will remember."
    )
