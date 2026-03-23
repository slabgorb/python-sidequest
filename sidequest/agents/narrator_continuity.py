"""Narrator continuity drift detection — validates narrator output against game state.

Catches contradictions where the narrator drifts from the canonical GameState:
location mismatches, dead NPCs referenced as alive, inventory errors, wrong time of day.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sidequest.game.state import GameState


@dataclass
class Contradiction:
    """A single narrator–state mismatch."""

    category: str  # location | dead_npc | inventory | time_of_day
    detail: str
    expected: str


@dataclass
class ValidationResult:
    """Outcome of validating narrator text against game state."""

    contradictions: list[Contradiction] = field(default_factory=list)

    @property
    def is_clean(self) -> bool:
        return len(self.contradictions) == 0

    def format_corrections(self) -> str:
        """Produce prompt-injectable correction text, or empty string if clean."""
        if self.is_clean:
            return ""
        lines = ["[STATE CORRECTIONS]"]
        for c in self.contradictions:
            lines.append(f"- {c.category}: {c.detail} (expected: {c.expected})")
        return "\n".join(lines)


# Time-of-day keyword mapping — each canonical period maps to words that indicate it.
_TIME_KEYWORDS: dict[str, list[str]] = {
    "morning": ["morning", "sunrise", "dawn", "morning sun"],
    "afternoon": ["afternoon", "midday", "noon"],
    "evening": ["evening", "dusk", "sunset", "twilight"],
    "night": ["night", "midnight", "moonlight", "starlight"],
}

# Build reverse map: keyword -> set of periods it belongs to
_KEYWORD_TO_PERIODS: dict[str, set[str]] = {}
for _period, _words in _TIME_KEYWORDS.items():
    for _w in _words:
        _KEYWORD_TO_PERIODS.setdefault(_w, set()).add(_period)


class NarratorStateValidator:
    """Compares narrator text against GameState to detect continuity drift."""

    def validate(self, narrator_text: str, game_state: GameState) -> ValidationResult:
        contradictions: list[Contradiction] = []
        text_lower = narrator_text.lower()

        self._check_location(text_lower, game_state, contradictions)
        self._check_dead_npcs(text_lower, game_state, contradictions)
        self._check_inventory(text_lower, game_state, contradictions)
        self._check_time_of_day(text_lower, game_state, contradictions)

        return ValidationResult(contradictions=contradictions)

    # ------------------------------------------------------------------
    # Location
    # ------------------------------------------------------------------

    @staticmethod
    def _check_location(
        text_lower: str, state: GameState, out: list[Contradiction]
    ) -> None:
        if not state.location:
            return
        location_lower = state.location.lower()
        # If the canonical location name appears in the text, no contradiction.
        if location_lower in text_lower:
            return
        # Look for "step into", "enter", "find yourself in", or other scene-setting
        # phrases that imply a *different* location. Simple heuristic: if the text
        # does not mention the real location at all, flag it.
        out.append(
            Contradiction(
                category="location",
                detail=f"Narrator text does not reference current location '{state.location}'",
                expected=state.location,
            )
        )

    # ------------------------------------------------------------------
    # Dead NPCs referenced as alive
    # ------------------------------------------------------------------

    @staticmethod
    def _check_dead_npcs(
        text_lower: str, state: GameState, out: list[Contradiction]
    ) -> None:
        for npc in state.npc_registry.npcs:
            if npc.hp == 0 and npc.name.lower() in text_lower:
                out.append(
                    Contradiction(
                        category="dead_npc",
                        detail=f"{npc.name} is referenced but has 0 HP",
                        expected=f"{npc.name} is dead/incapacitated (0 hp)",
                    )
                )

    # ------------------------------------------------------------------
    # Inventory — narrator mentions items the player doesn't have
    # ------------------------------------------------------------------

    @staticmethod
    def _check_inventory(
        text_lower: str, state: GameState, out: list[Contradiction]
    ) -> None:
        if not state.characters:
            return
        # Collect all known inventory strings
        char = state.characters[0]
        known_items = {item.lower() for item in char.inventory.unstructured}
        # Also include structured item names
        for item in char.inventory.items:
            known_items.add(item.name.lower())

        if not known_items:
            return

        # Heuristic: look for action verbs that imply using/possessing an item.
        # If such a phrase exists but none of the known items are mentioned, flag it.
        action_phrases = [
            "draw your", "draws your", "pull the", "pulls the",
            "swing your", "swings your", "raise your", "raises your",
            "wield", "brandish", "unsheathe", "from your belt",
            "from your pack", "from your bag",
        ]
        has_action = any(phrase in text_lower for phrase in action_phrases)
        if not has_action:
            return

        # Check if any known item is mentioned
        any_known = any(item in text_lower for item in known_items)
        if not any_known:
            out.append(
                Contradiction(
                    category="inventory",
                    detail="Narrator references item action but no known inventory item is mentioned",
                    expected=f"Player inventory: {', '.join(sorted(known_items))}",
                )
            )

    # ------------------------------------------------------------------
    # Time of day
    # ------------------------------------------------------------------

    @staticmethod
    def _check_time_of_day(
        text_lower: str, state: GameState, out: list[Contradiction]
    ) -> None:
        if not state.time_of_day:
            return
        current = state.time_of_day.lower()

        for keyword, periods in _KEYWORD_TO_PERIODS.items():
            if keyword in text_lower and current not in periods:
                out.append(
                    Contradiction(
                        category="time_of_day",
                        detail=f"Narrator mentions '{keyword}' but current time is '{state.time_of_day}'",
                        expected=state.time_of_day,
                    )
                )
                return  # One time contradiction is enough
