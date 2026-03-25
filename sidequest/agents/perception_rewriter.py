"""PerceptionRewriter — rewrites narration per-player based on character perception.

A blinded character hears but doesn't see. A charmed character perceives
hostiles as friendly. This is the foundation of asymmetric information —
each player gets narration filtered through their character's senses.

Uses claude -p subprocess pattern (no Anthropic SDK).
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sidequest.game.character import Character
    from sidequest.game.state import GameState
    from sidequest.scenario.engine import ScenarioAssignment

log = logging.getLogger(__name__)

# Statuses that alter what a character perceives
_PERCEPTION_MODIFIERS = frozenset({
    "blinded",
    "deafened",
    "charmed",
    "dominated",
    "invisible",    # sees self but others don't see them
    "frightened",   # perceives source of fear differently
})

_CONDITION_DESCRIPTIONS = {
    "blinded": "This character is BLINDED — they cannot see. Remove or replace all visual descriptions (colors, light, appearances, facial expressions, gestures) with auditory, tactile, and olfactory sensations. Describe what they hear, feel, and smell instead.",
    "deafened": "This character is DEAFENED — they cannot hear. Remove or replace all auditory descriptions (speech, sounds, music, echoes) with visual and tactile observations. Dialogue should be described as lip movements or gestures.",
    "charmed": "This character is CHARMED — they perceive the charmer and their allies as friendly and trustworthy. Rewrite hostile or threatening descriptions of NPCs to seem welcoming, warm, and non-threatening. Weapons become tools, snarls become smiles.",
    "dominated": "This character is DOMINATED — they perceive their controller's commands as their own desires. Rewrite any coercion or commands to feel like the character's own brilliant ideas and genuine wishes.",
    "invisible": "This character is INVISIBLE — they can see everything but know others cannot see them. Add subtle awareness of their unseen state.",
    "frightened": "This character is FRIGHTENED — the source of their fear appears more terrifying and powerful than it actually is. Amplify threatening descriptions, add trembling and dread.",
}

_SCENARIO_PERCEPTION = {
    "guilty_role": "You notice details that confirm your cover is holding. When evidence against you is mentioned, you feel a flash of panic. You see opportunities to deflect, misdirect, or destroy evidence that other players don't notice.",
    "investigator_role": "Your trained eye catches details others miss. Body language, micro-expressions, inconsistencies.",
    "rat_role": "You notice which NPCs are watching you. Every conversation feels like it might be your last. You see escape routes others don't.",
}


class PerceptionRewriter:
    """Rewrites narrator output per-character based on perception modifiers."""

    def has_perception_modifiers(self, character: Character) -> bool:
        """Check if a character has any status effects that alter perception."""
        return bool(set(character.statuses) & _PERCEPTION_MODIFIERS)

    async def rewrite(
        self, narration: str, character: Character, state: GameState
    ) -> str:
        """Rewrite narration for a specific character's perception.

        Returns narration unchanged if character has no perception modifiers.
        """
        if not narration:
            return ""

        if not self.has_perception_modifiers(character):
            return narration

        prompt = self._build_prompt(narration, character)
        return await self._call_claude(prompt)

    async def rewrite_for_players(
        self,
        narration: str,
        characters: list[Character],
        state: GameState,
    ) -> dict[str, str]:
        """Rewrite narration for multiple players. Returns {player_name: text}."""
        results: dict[str, str] = {}
        tasks: list[tuple[str, asyncio.Task[str]]] = []

        for char in characters:
            player_key = char.player_name or char.name.lower()
            if not self.has_perception_modifiers(char):
                results[player_key] = narration
            else:
                task = asyncio.create_task(self.rewrite(narration, char, state))
                tasks.append((player_key, task))

        for player_key, task in tasks:
            results[player_key] = await task

        return results

    def has_scenario_role(self, character: Character, assignment: ScenarioAssignment) -> bool:
        """Check if a character is the hidden-role player in this scenario."""
        player_key = character.player_name or character.name.lower()
        return assignment.player_as_role is not None and assignment.player_as_role == player_key

    async def rewrite_for_scenario_role(
        self,
        narration: str,
        character: Character,
        assignment: ScenarioAssignment,
        role_type: str,
    ) -> str:
        """Rewrite narration for a hidden-role player using scenario perception modifiers."""
        modifier = _SCENARIO_PERCEPTION.get(role_type, "")
        # Include status-based perception context if applicable
        status_context = ""
        active_modifiers = set(character.statuses) & _PERCEPTION_MODIFIERS
        if active_modifiers:
            status_context = "\n".join(
                _CONDITION_DESCRIPTIONS[mod]
                for mod in active_modifiers
                if mod in _CONDITION_DESCRIPTIONS
            )

        prompt = (
            f"Rewrite the following narration from the perspective of {character.name}, "
            f"who has the hidden role of {role_type} in this scenario.\n\n"
            f"Role perception: {modifier}\n\n"
        )
        if status_context:
            prompt += f"Additional conditions:\n{status_context}\n\n"
        prompt += (
            f"Original narration:\n{narration}\n\n"
            f"Rewrite so it reflects what {character.name} uniquely perceives as the {role_type}. "
            f"Keep the same length and narrative style. Return ONLY the rewritten narration."
        )
        return await self._call_claude(prompt)

    async def rewrite_for_players_scenario(
        self,
        narration: str,
        characters: list[Character],
        state: GameState,
        assignment: ScenarioAssignment,
    ) -> dict[str, str]:
        """Rewrite narration for multiplayer with scenario roles.

        Hidden-role player gets rewritten narration; innocent players get the original.
        """
        results: dict[str, str] = {}
        for char in characters:
            player_key = char.player_name or char.name.lower()
            if self.has_scenario_role(char, assignment):
                results[player_key] = await self.rewrite_for_scenario_role(
                    narration, char, assignment, "guilty_role"
                )
            else:
                results[player_key] = narration
        return results

    def _build_prompt(self, narration: str, character: Character) -> str:
        """Build the rewrite prompt with perception context."""
        active_modifiers = set(character.statuses) & _PERCEPTION_MODIFIERS
        condition_context = "\n".join(
            _CONDITION_DESCRIPTIONS[mod]
            for mod in active_modifiers
            if mod in _CONDITION_DESCRIPTIONS
        )

        return (
            f"Rewrite the following narration from the perspective of {character.name}, "
            f"who has these perception-altering conditions:\n\n"
            f"{condition_context}\n\n"
            f"Original narration:\n{narration}\n\n"
            f"Rewrite the narration so it reflects ONLY what {character.name} can perceive. "
            f"Keep the same length and narrative style. Do not add actions for the character. "
            f"Return ONLY the rewritten narration text, nothing else."
        )

    async def _call_claude(self, prompt: str) -> str:
        """Call claude -p subprocess. Overridden in tests via mock."""
        proc = await asyncio.create_subprocess_exec(
            "claude", "--setting-sources", "user", "-p", prompt,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()

        if proc.returncode != 0:
            log.warning("claude -p exited with code %d: %s", proc.returncode, stderr.decode(errors="replace")[:200])
            return prompt  # Fall back to original narration on error

        return stdout.decode().strip()
