"""SlashCommandRouter — intercepts /-prefixed player input before IntentRouter.

Story 19-13: Bridges text-based slash commands to registered handlers
without LLM classification.
"""

from __future__ import annotations

import logging
from typing import Callable

from sidequest.game.state import GameState

logger = logging.getLogger(__name__)

# Handler signature: (state, args) -> response string
CommandHandler = Callable[[GameState, str], str]


class SlashCommandRouter:
    """Routes /-prefixed text input to registered command handlers."""

    def __init__(self) -> None:
        self._commands: dict[str, CommandHandler] = {}

    def register(self, name: str, handler: CommandHandler) -> None:
        """Register a command handler. Overwrites any existing handler for the same name."""
        self._commands[name.lower()] = handler

    def match(self, player_input: str) -> tuple[str, str] | None:
        """Check if input is a registered slash command.

        Returns (command_name, args) if matched, None otherwise.
        """
        stripped = player_input.strip()
        if not stripped.startswith("/"):
            return None

        # Split into command and args
        parts = stripped[1:].split(None, 1)
        if not parts:
            return None

        cmd_name = parts[0].lower()
        args = parts[1] if len(parts) > 1 else ""

        if cmd_name not in self._commands:
            return None

        return (cmd_name, args)

    def dispatch(self, command: str, args: str, state: GameState) -> str:
        """Execute a registered command handler. Returns result or error string."""
        handler = self._commands.get(command.lower())
        if handler is None:
            return f"Unknown command: /{command}"

        try:
            return handler(state, args)
        except Exception as exc:
            logger.warning("Slash command /%s failed: %s", command, exc)
            return f"Error executing /{command}: {exc}"
