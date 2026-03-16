"""Orchestrator — spawns and coordinates interactive Claude Code sessions.

Each agent is a live `claude` CLI process (Claude Max subscription) running
in interactive mode.  No `-p` flag, no API keys — just your Max sub doing
the heavy lifting across multiple specialist sessions.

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

import json
import tempfile
from pathlib import Path
from typing import Any, TYPE_CHECKING

import pexpect

from sidequest.agents.narrator import NARRATOR_SYSTEM_PROMPT, compose_prompt as narrator_compose
from sidequest.agents.combat import COMBAT_SYSTEM_PROMPT, compose_prompt as combat_compose
from sidequest.agents.npc import NPC_SYSTEM_PROMPT, compose_prompt as npc_compose
from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT, compose_prompt as ws_compose
from sidequest.comms.channel import Channel

if TYPE_CHECKING:
    from sidequest.game.state import GameState
    from sidequest.genre.models import GenrePack, GenreTheme


# How long to wait for Claude to finish a response (seconds)
RESPONSE_TIMEOUT = 120

# Prompt marker that Claude Code prints when ready for input
READY_MARKER = ">"


class ClaudeSession:
    """A single interactive `claude` CLI session."""

    def __init__(self, name: str, system_prompt: str, workdir: Path) -> None:
        self.name = name
        self.system_prompt = system_prompt
        self.workdir = workdir
        self.process: pexpect.spawn | None = None

    def start(self) -> None:
        """Spawn an interactive claude process with a system prompt file."""
        prompt_file = self.workdir / f"{self.name}_prompt.md"
        prompt_file.write_text(self.system_prompt)

        # Launch claude in interactive mode, reading system prompt from
        # a CLAUDE.md-style file in the working directory.
        self.process = pexpect.spawn(
            "claude",
            args=["--system-prompt", str(prompt_file)],
            cwd=str(self.workdir),
            encoding="utf-8",
            timeout=RESPONSE_TIMEOUT,
        )
        # Wait for the initial ready prompt
        self.process.expect(READY_MARKER)

    def send(self, message: str) -> str:
        """Send a message and return Claude's response."""
        if self.process is None:
            raise RuntimeError(f"Session '{self.name}' not started")

        self.process.sendline(message)
        self.process.expect(READY_MARKER)
        # Everything between our send and the next prompt marker is the response
        return self.process.before.strip()

    def stop(self) -> None:
        if self.process and self.process.isalive():
            self.process.sendline("/exit")
            self.process.close(force=True)


class Orchestrator:
    """Manages the council of Claude agents that collectively act as DM."""

    def __init__(
        self,
        state: GameState,
        genre_pack: GenrePack | None = None,
        renderer: Any | None = None,
        save_dir: Path | None = None,
    ) -> None:
        self.state = state
        self.genre_pack = genre_pack
        self.renderer = renderer
        self.save_dir = save_dir
        self.workdir = Path(tempfile.mkdtemp(prefix="sidequest_"))
        self.channel = Channel(self.workdir / "channel")

        # Write initial game state so agents can read it
        self._sync_state()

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

        self._theme: GenreTheme | None = genre_pack.theme if genre_pack else None

        self.sessions: dict[str, ClaudeSession] = {
            "narrator": ClaudeSession("narrator", narrator_prompt, self.workdir),
            "combat": ClaudeSession("combat", combat_prompt, self.workdir),
            "npc": ClaudeSession("npc", npc_prompt, self.workdir),
            "world_state": ClaudeSession(
                "world_state", ws_prompt, self.workdir
            ),
        }

    @property
    def theme(self) -> GenreTheme | None:
        """Return the genre theme if a genre pack is loaded."""
        return self._theme

    def _sync_state(self) -> None:
        """Write current game state to disk so all agents can reference it."""
        state_file = self.workdir / "game_state.json"
        state_file.write_text(self.state.to_json())

    def start(self) -> None:
        """Boot all agent sessions."""
        for session in self.sessions.values():
            session.start()

    def stop(self) -> None:
        """Tear down all agent sessions."""
        for session in self.sessions.values():
            session.stop()

    def _route(self, player_input: str) -> str:
        """Decide which agent(s) should handle the input.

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

    def handle_player_input(self, player_input: str) -> str:
        """Route player input to the right agent and return the DM response."""
        agent_name = self._route(player_input)
        session = self.sessions[agent_name]

        # Include current state context with the player's action
        context = (
            f"[GAME STATE]\n{self.state.to_json()}\n\n"
            f"[PLAYER ACTION]\n{player_input}"
        )
        response = session.send(context)

        # After each action, ask the world_state agent to update state
        state_update = self.sessions["world_state"].send(
            f"Given this player action and DM response, output ONLY a JSON "
            f"patch to the game state. Action: {player_input} | "
            f"Response: {response}"
        )
        self._apply_state_update(state_update)
        self._sync_state()
        self._auto_save()

        return response

    def _auto_save(self) -> None:
        """Save game state to save_dir after each turn."""
        if self.save_dir is not None:
            self.save_dir.mkdir(parents=True, exist_ok=True)
            self.state.save(self.save_dir / "state.json")

    def _apply_state_update(self, raw_update: str) -> None:
        """Try to parse and apply a JSON state patch from the world_state agent."""
        try:
            patch = json.loads(raw_update)
            self.state.apply_patch(patch)
        except (json.JSONDecodeError, KeyError):
            # World state agent didn't return valid JSON — that's ok for now
            pass
