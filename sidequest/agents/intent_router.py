"""LLM-based intent router for classifying player input into game actions.

Story E1-6: Replaces keyword-based routing with LLM classification.
"""

from __future__ import annotations

import json
import re
from enum import Enum

from pydantic import BaseModel, field_validator

from sidequest.game.state import GameState


class Intent(str, Enum):
    """Game action categories."""

    COMBAT = "combat"
    DIALOGUE = "dialogue"
    EXPLORATION = "exploration"
    EXAMINE = "examine"
    INVENTORY = "inventory"
    WORLD_QUERY = "world_query"
    META = "meta"
    TELL_NPC = "tell_npc"
    ACCUSE = "accuse"
    CHASE = "chase"


VALID_AGENTS: set[str] = {"narrator", "combat", "npc", "world_state", "chase"}

DEFAULT_AGENT_FOR_INTENT: dict[Intent, str] = {
    Intent.COMBAT: "combat",
    Intent.DIALOGUE: "npc",
    Intent.EXPLORATION: "narrator",
    Intent.EXAMINE: "narrator",
    Intent.INVENTORY: "world_state",
    Intent.WORLD_QUERY: "world_state",
    Intent.META: "narrator",
    Intent.TELL_NPC: "npc",
    Intent.ACCUSE: "narrator",
    Intent.CHASE: "chase",
}


class IntentRoute(BaseModel):
    """A routing decision: which intent was detected and which agents handle it."""

    intent: Intent
    agents: list[str]
    confidence: float
    reasoning: str
    trigger_art: bool = False
    target_npc: str | None = None

    @property
    def primary_agent(self) -> str:
        return self.agents[0]

    @field_validator("confidence")
    @classmethod
    def confidence_in_range(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("confidence must be between 0 and 1")
        return v

    @field_validator("agents")
    @classmethod
    def agents_valid(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("agents must not be empty")
        for agent in v:
            if agent not in VALID_AGENTS:
                raise ValueError(f"unknown agent: {agent}")
        return v


def _fallback_route() -> IntentRoute:
    """Default route when LLM output cannot be parsed."""
    return IntentRoute(
        intent=Intent.EXPLORATION,
        agents=["narrator"],
        confidence=0.3,
        reasoning="Fallback — could not parse LLM response",
    )


class IntentRouter:
    """Classifies player natural language input into game actions using an LLM."""

    def __init__(self, *, llm_enabled: bool = False) -> None:
        self.llm_enabled = llm_enabled

    def classify(self, player_input: str, game_state: GameState | None = None) -> IntentRoute:
        # Check tell/say patterns first
        tell_match = re.match(
            r"^tell\s+(\w+)\s+that\s+(.+)$", player_input, re.IGNORECASE
        )
        say_match = re.match(
            r"^say\s+to\s+(\w+)\s+(.+)$", player_input, re.IGNORECASE
        )
        match = tell_match or say_match
        if match:
            target_npc = match.group(1)
            return IntentRoute(
                intent=Intent.TELL_NPC,
                agents=["npc"],
                confidence=0.9,
                reasoning=f"Tell NPC pattern: telling {target_npc}",
                target_npc=target_npc,
            )

        # If already in chase, route to chase agent
        if game_state is not None and game_state.chase and game_state.chase.in_chase:
            return IntentRoute(
                intent=Intent.CHASE,
                agents=["chase"],
                confidence=0.9,
                reasoning="Player is in active chase",
            )

        # If already in combat, route to combat agent
        if game_state is not None and game_state.combat and game_state.combat.in_combat:
            return IntentRoute(
                intent=Intent.COMBAT,
                agents=["combat"],
                confidence=0.9,
                reasoning="Player is in active combat",
            )

        # Keyword detection for combat triggers
        import re as _re
        combat_keywords = {
            "attack",
            "fight",
            "cast",
            "strike",
            "draw weapon",
            "draw sword",
            "charge",
            "shoot",
            "defend",
            "block",
            "parry",
        }
        lower_input = player_input.lower()
        # Multi-word keywords use substring match; single words use word boundary
        def _combat_match(kw: str) -> bool:
            if " " in kw:
                return kw in lower_input
            return bool(_re.search(r"\b" + _re.escape(kw) + r"\b", lower_input))

        if any(_combat_match(kw) for kw in combat_keywords):
            # Set in_combat flag so subsequent turns stay routed to combat
            if game_state is not None and not game_state.combat.in_combat:
                game_state.combat.in_combat = True
                import logging
                logging.getLogger(__name__).info(
                    "COMBAT: entering combat — keyword triggered in_combat=True",
                )
            return IntentRoute(
                intent=Intent.COMBAT,
                agents=["combat"],
                confidence=0.7,
                reasoning=f"Combat keyword detected in: {player_input}",
            )

        # Keyword detection for chase triggers
        chase_keywords = {
            "flee",
            "pursue",
            "run",
            "escape",
            "chase",
            "outrun",
            "drive",
        }

        def _chase_match(kw: str) -> bool:
            if " " in kw:
                return kw in lower_input
            return bool(_re.search(r"\b" + _re.escape(kw) + r"\b", lower_input))

        if any(_chase_match(kw) for kw in chase_keywords):
            if game_state is not None and not game_state.chase.in_chase:
                game_state.chase.in_chase = True
                # Set required fields for valid chase state
                game_state.chase.pursuer = game_state.chase.pursuer or "unknown"
                game_state.chase.quarry = game_state.chase.quarry or "player"
                import logging
                logging.getLogger(__name__).info(
                    "CHASE: entering chase — keyword triggered in_chase=True",
                )
            return IntentRoute(
                intent=Intent.CHASE,
                agents=["chase"],
                confidence=0.7,
                reasoning=f"Chase keyword detected in: {player_input}",
            )

        # Accusation keywords — scenario pack whodunit/rat-hunt mechanic
        accuse_keywords = {"accuse", "i accuse", "it was", "the killer is", "the murderer is", "the rat is"}
        if any(kw in lower_input for kw in accuse_keywords):
            return IntentRoute(
                intent=Intent.ACCUSE,
                agents=["narrator"],
                confidence=0.8,
                reasoning=f"Accusation keyword detected in: {player_input}",
            )

        # Identify target NPC from player input
        target_npc = (
            self._extract_target_npc(player_input, game_state)
            if game_state is not None
            else None
        )

        # Fall through to LLM classification (or fallback)
        try:
            prompt = self.build_classification_prompt(player_input, game_state)  # type: ignore[arg-type]
            raw = self._call_llm(prompt)
            route = self._parse_response(raw)
        except Exception:
            route = _fallback_route()

        # Attach target NPC if identified
        if target_npc is not None:
            route = route.model_copy(update={"target_npc": target_npc})

        return route

    def _extract_target_npc(
        self, player_input: str, game_state: GameState
    ) -> str | None:
        """Match NPC names or roles from player input against the NPC registry."""
        if not hasattr(game_state, "npc_registry"):
            return None

        lower_input = player_input.lower()
        npcs = game_state.npc_registry.npcs

        # Try exact name match (case-insensitive)
        for npc in npcs:
            if npc.name.lower() in lower_input:
                return npc.name

        # Try role match (e.g. "the merchant")
        for npc in npcs:
            if npc.role and npc.role.lower() in lower_input:
                return npc.name

        return None

    def build_classification_prompt(
        self, player_input: str, game_state: GameState
    ) -> str:
        intent_list = ", ".join(i.value for i in Intent)
        agent_list = ", ".join(sorted(VALID_AGENTS))

        characters_info = ""
        if game_state.characters:
            chars = []
            for c in game_state.characters:
                chars.append(f"  - {c.name} (Level {c.level} {c.race} {c.char_class})")
            characters_info = "\n".join(chars)

        return (
            "You are an intent classifier for a tabletop RPG game.\n"
            "Classify the player's input into one of these intents and assign agents.\n\n"
            f"Available intents: {intent_list}\n"
            f"Available agents: {agent_list}\n\n"
            "Game context:\n"
            f"  Location: {game_state.location}\n"
            f"  Time: {game_state.time_of_day}\n"
            f"  Characters:\n{characters_info}\n\n"
            f"Player input: {player_input}\n\n"
            "Respond with a JSON object containing:\n"
            '  "intent": one of the available intents\n'
            '  "agents": list of agent names to handle this action\n'
            '  "confidence": float between 0 and 1\n'
            '  "reasoning": brief explanation\n'
            '  "trigger_art": boolean, true if the scene is visually dramatic\n'
        )

    def _call_llm(self, prompt: str) -> str:
        """Call the LLM via claude -p subprocess. Overridden in tests via mock."""
        if not self.llm_enabled:
            raise NotImplementedError("LLM backend not enabled")
        import asyncio
        import json as _json
        import logging as _logging

        _log = _logging.getLogger(__name__)

        async def _run() -> str:
            proc = await asyncio.create_subprocess_exec(
                "claude",
                "--setting-sources", "user",
                "-p",
                prompt,
                "--output-format",
                "json",
                "--model", "haiku",
                "--permission-mode",
                "bypassPermissions",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)
            if proc.returncode != 0:
                _log.warning(
                    "claude -p exited with code %d: %s",
                    proc.returncode,
                    stderr.decode(errors="replace"),
                )
                raise RuntimeError(f"claude -p failed with exit code {proc.returncode}")
            try:
                envelope = _json.loads(stdout)
                return envelope["result"]
            except (_json.JSONDecodeError, KeyError, TypeError):
                _log.warning("IntentRouter: claude -p returned unparseable envelope")
                raise RuntimeError("Unparseable LLM envelope")

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop is not None and loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, _run()).result()
        else:
            return asyncio.run(_run())

    def _parse_response(self, raw: str) -> IntentRoute:
        """Parse LLM JSON response into an IntentRoute, with fallbacks."""
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return _fallback_route()

        # Resolve intent
        raw_intent = data.get("intent", "exploration")
        try:
            intent = Intent(raw_intent)
        except ValueError:
            return _fallback_route()

        # Resolve agents
        raw_agents = data.get("agents", [])
        agents = [a for a in raw_agents if a in VALID_AGENTS]
        if not agents:
            agents = [DEFAULT_AGENT_FOR_INTENT[intent]]

        confidence = data.get("confidence", 0.5)
        confidence = max(0.0, min(1.0, float(confidence)))

        reasoning = data.get("reasoning", "")
        trigger_art = bool(data.get("trigger_art", False))

        return IntentRoute(
            intent=intent,
            agents=agents,
            confidence=confidence,
            reasoning=reasoning,
            trigger_art=trigger_art,
        )
