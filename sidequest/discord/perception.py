"""PerceptionRewriter — rewrite narration for players with perception-altering statuses.

Characters with active statuses (blinded, charmed, etc.) receive rewritten
narration reflecting their altered perception. Cost scales with drama:
zero LLM calls when no statuses are active.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sidequest.orchestrator import ClaudeAgent, ExecutionMode

if TYPE_CHECKING:
    from sidequest.game.character import Character

logger = logging.getLogger(__name__)

PERCEPTION_REWRITER_SYSTEM_PROMPT = """\
You are a perception rewriter for a tabletop RPG. You rewrite narration as \
perceived by a character with altered perception.

Rules:
- Keep the same length and style as the original narration.
- Change only what the character's conditions would alter about their perception.
- Do not mention the condition itself — write as if this is simply what the \
character experiences.
- Do not add meta-commentary or out-of-character notes.
- Preserve the narrative voice and tone.\
"""


@dataclass
class PartyResponse:
    """Per-player narration after perception rewrites."""

    narration: dict[str, str]  # player_id -> their version of the narration
    true_narration: str  # canonical "what actually happened"


class PerceptionRewriter:
    """Rewrites narration for players with perception-altering statuses."""

    def __init__(self) -> None:
        self._rewrite_agent = ClaudeAgent(
            name="perception_rewriter",
            system_prompt=PERCEPTION_REWRITER_SYSTEM_PROMPT,
            mode=ExecutionMode.HEADLESS,
            model="sonnet",
        )

    async def rewrite_for_players(
        self,
        true_narration: str,
        players: dict[str, Character],
    ) -> PartyResponse:
        """Rewrite narration for each player based on their statuses.

        Players without statuses receive the true narration verbatim.
        Players with statuses get an LLM-rewritten version.
        Multiple affected players are rewritten in parallel.
        """
        narration: dict[str, str] = {}

        # Separate affected from unaffected
        affected: dict[str, Character] = {}
        for pid, char in players.items():
            if char.statuses:
                affected[pid] = char
            else:
                narration[pid] = true_narration

        if affected:
            # Parallel rewrites for all affected players
            pids = list(affected.keys())
            tasks = [self._rewrite(true_narration, affected[pid]) for pid in pids]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for pid, result in zip(pids, results):
                if isinstance(result, BaseException):
                    logger.warning(
                        "Perception rewrite failed for %s, using true narration: %s",
                        pid,
                        result,
                    )
                    narration[pid] = true_narration
                else:
                    narration[pid] = result

        return PartyResponse(narration=narration, true_narration=true_narration)

    async def _rewrite(self, narration: str, character: Character) -> str:
        """Rewrite narration for a single character based on their statuses."""
        prompt = (
            f"Rewrite this narration as perceived by {character.name}, "
            f"who has the following active conditions: "
            f"{', '.join(character.statuses)}.\n\n"
            f"Keep the same length and style. Change only what their condition "
            f"would alter about their perception. Do not mention the condition "
            f"itself — write as if this is simply what {character.name} "
            f"experiences.\n\n"
            f"Original narration:\n{narration}"
        )
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None, self._rewrite_agent.send, prompt
        )
