"""Orchestrator — spawns and coordinates Claude Code sessions via `claude -p`.

Each agent is invoked as a `claude -p` subprocess with persistent sessions.
First call uses `--session-id` + `--system-prompt` to prime the agent;
subsequent calls use `--resume` to continue with full conversation history.

Architecture
------------
                 ┌──────────────┐
  Player ──────▶ │ Orchestrator │
                 └──┬───┬───┬──┘
                    │   │   │
           ┌────────┘   │   └────────┐
           ▼            ▼            ▼
      ┌─────────┐ ┌──────────┐ ┌─────────┐
      │Narrator │ │ Combat   │ │  NPC    │
      │ Agent   │ │ Agent    │ │  Agent  │
      └─────────┘ └──────────┘ └─────────┘
           │            │            │
           └────────────┴────────────┘
                        │
                  ┌─────────────┐
                  │ World State │  (shared JSON on disk)
                  └─────────────┘
"""

from __future__ import annotations

import asyncio
import json
import logging
from asyncio.subprocess import PIPE
from pathlib import Path
from typing import Any, TYPE_CHECKING
from uuid import uuid4

log = logging.getLogger("sidequest.orchestrator")

from sidequest.agents.narrator import NARRATOR_SYSTEM_PROMPT, compose_prompt as narrator_compose
from sidequest.agents.combat import COMBAT_SYSTEM_PROMPT, compose_prompt as combat_compose
from sidequest.agents.npc import NPC_SYSTEM_PROMPT, compose_prompt as npc_compose
from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT, compose_prompt as ws_compose

if TYPE_CHECKING:
    from sidequest.game.state import GameState
    from sidequest.genre.models import GenrePack, GenreTheme


# How long to wait for Claude to finish a response (seconds)
RESPONSE_TIMEOUT = 120


class ClaudeSessionError(Exception):
    """Raised when a claude -p subprocess fails."""


class ClaudeSession:
    """A Claude CLI session using `claude -p` with persistent session IDs."""

    def __init__(self, name: str, system_prompt: str, session_id: str | None = None) -> None:
        self.name = name
        self.system_prompt = system_prompt
        self.session_id = session_id or str(uuid4())
        self._primed = session_id is not None  # loaded from save = already primed

    async def send(self, message: str) -> str:
        """Send a message via `claude -p` and return the response text."""
        args = ["claude", "-p", "--output-format", "json"]

        if self._primed:
            args += ["--resume", self.session_id]
        else:
            args += ["--session-id", self.session_id,
                     "--system-prompt", self.system_prompt]

        args.append(message)

        log.debug("[%s] sending: %s", self.name, args[1:-1])

        proc = await asyncio.create_subprocess_exec(
            *args, stdout=PIPE, stderr=PIPE)

        try:
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=RESPONSE_TIMEOUT)
        except asyncio.TimeoutError:
            proc.kill()
            raise ClaudeSessionError(
                f"Session '{self.name}' timed out after {RESPONSE_TIMEOUT}s")

        stderr_text = stderr.decode().strip()
        if proc.returncode != 0:
            log.error("[%s] failed (rc=%d): %s", self.name, proc.returncode, stderr_text)
            raise ClaudeSessionError(
                f"Session '{self.name}' failed (rc={proc.returncode}): "
                f"{stderr_text}")

        stdout_text = stdout.decode()
        log.debug("[%s] raw response: %s", self.name, stdout_text[:200])

        try:
            result = json.loads(stdout_text)
        except json.JSONDecodeError as exc:
            raise ClaudeSessionError(
                f"Session '{self.name}' returned invalid JSON: {exc}")

        self._primed = True
        return result["result"]


class Orchestrator:
    """Manages the council of Claude agents that collectively act as DM."""

    def __init__(
        self,
        state: GameState,
        genre_pack: GenrePack | None = None,
        renderer: Any | None = None,
    ) -> None:
        self.state = state
        self.genre_pack = genre_pack
        self.renderer = renderer

        # Compose prompts — genre extensions augment base prompts
        narrator_prompt = NARRATOR_SYSTEM_PROMPT
        combat_prompt = COMBAT_SYSTEM_PROMPT
        npc_prompt = NPC_SYSTEM_PROMPT
        ws_prompt = WORLD_STATE_SYSTEM_PROMPT

        if genre_pack:
            narrator_prompt = narrator_compose(narrator_prompt, genre_pack.prompts.narrator)
            combat_prompt = combat_compose(combat_prompt, genre_pack.prompts.combat)
            npc_prompt = npc_compose(npc_prompt, genre_pack.prompts.npc)
            ws_prompt = ws_compose(ws_prompt, genre_pack.prompts.world_state)

        # Append SOUL.md player agency rules to all prompts
        soul_path = Path("SOUL.md")
        if soul_path.exists():
            soul_content = soul_path.read_text()
            soul_block = f"\n\n[PLAYER AGENCY RULES]\n{soul_content}"
            narrator_prompt += soul_block
            combat_prompt += soul_block
            npc_prompt += soul_block
            ws_prompt += soul_block

        self._theme: GenreTheme | None = genre_pack.theme if genre_pack else None

        # Restore session IDs from saved state, or create fresh ones
        saved = state.agent_sessions

        self.sessions: dict[str, ClaudeSession] = {
            "narrator": ClaudeSession(
                "narrator", narrator_prompt, saved.get("narrator")),
            "combat": ClaudeSession(
                "combat", combat_prompt, saved.get("combat")),
            "npc": ClaudeSession(
                "npc", npc_prompt, saved.get("npc")),
            "world_state": ClaudeSession(
                "world_state", ws_prompt, saved.get("world_state")),
        }

        # Persist session IDs back to state for save/load
        state.agent_sessions = {
            name: session.session_id
            for name, session in self.sessions.items()
        }

    @property
    def theme(self) -> GenreTheme | None:
        """Return the genre theme if a genre pack is loaded."""
        return self._theme

    async def start(self) -> None:
        """Prime all agent sessions with initial game state context."""
        context = f"[INITIAL GAME STATE]\n{self.state.to_json()}"
        # Prime agents concurrently
        await asyncio.gather(*(
            session.send(f"Acknowledge you are the {name} agent. {context}")
            for name, session in self.sessions.items()
        ))

    def stop(self) -> None:
        """No-op — sessions are stateless subprocesses."""
        pass

    def _route(self, player_input: str) -> str:
        """Decide which agent should handle the input.

        Simple keyword routing for now — will evolve into an LLM-based
        router that reads intent.
        """
        lower = player_input.lower()

        if any(kw in lower for kw in ("attack", "fight", "cast", "hit", "shoot")):
            return "combat"
        if any(kw in lower for kw in ("talk", "speak", "ask", "persuade", "barter")):
            return "npc"
        # Default to narrator for exploration, movement, investigation, etc.
        return "narrator"

    async def handle_player_input(self, player_input: str) -> str:
        """Route player input to the right agent and return the DM response."""
        agent_name = self._route(player_input)
        session = self.sessions[agent_name]

        # Include current state context with the player's action
        context = (
            f"[GAME STATE]\n{self.state.to_json()}\n\n"
            f"[PLAYER ACTION]\n{player_input}"
        )
        response = await session.send(context)

        # After each action, ask the world_state agent to update state
        state_update = await self.sessions["world_state"].send(
            f"Given this player action and DM response, output ONLY a JSON "
            f"patch to the game state. Action: {player_input} | "
            f"Response: {response}"
        )
        self._apply_state_update(state_update)

        return response

    def _apply_state_update(self, raw_update: str) -> None:
        """Try to parse and apply a JSON state patch from the world_state agent."""
        try:
            patch = json.loads(raw_update)
            self.state.apply_patch(patch)
        except (json.JSONDecodeError, KeyError):
            # World state agent didn't return valid JSON — that's ok for now
            pass
