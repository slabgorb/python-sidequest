"""Session handler for character selection and Previously On recap."""

from pathlib import Path

from sidequest.game.character import Character
from sidequest.game.persistence import NarrativeLog
from sidequest.game.state import GameState
from sidequest.server.protocol import GameMessage, MessageType


class SessionHandler:
    """Handles player connection: character selection and recap delivery."""

    def __init__(self, session_dir: Path, player_name: str) -> None:
        self.session_dir = session_dir
        self.player_name = player_name
        self.active_character: Character | None = None
        self._connected = False
        self._state: GameState | None = None
        self._player_characters: list[Character] = []

    def on_connect(self) -> list[GameMessage]:
        """Handle player connection. Returns messages to send to the client."""
        self._state = GameState.load(self.session_dir / "state.json")
        self._connected = True

        # Filter to this player's characters
        self._player_characters = [
            c for c in self._state.characters if c.player_name == self.player_name
        ]

        if not self._player_characters:
            return [GameMessage(
                type=MessageType.CHARACTER_CREATION,
                payload={"state": "create"},
            )]

        # Build character list message
        char_list = [
            {"name": c.name, "char_class": c.char_class, "level": c.level}
            for c in self._player_characters
        ]
        select_msg = GameMessage(
            type=MessageType.CHARACTER_CREATION,
            payload={"state": "select", "characters": char_list},
        )

        # Auto-select if only one character
        if len(self._player_characters) == 1:
            return [select_msg] + self._do_select(self._player_characters[0])

        return [select_msg]

    def select_character(self, name: str) -> list[GameMessage]:
        """Select a character by name. Returns messages to send."""
        if not self._connected:
            raise RuntimeError("Must call on_connect before select_character")

        # Find character among this player's characters
        match = next(
            (c for c in self._player_characters if c.name == name), None
        )
        if match is None:
            self.active_character = None
            return [GameMessage(
                type=MessageType.ERROR,
                payload={"message": f"Character '{name}' not found or not yours"},
            )]

        return self._do_select(match)

    def _do_select(self, character: Character) -> list[GameMessage]:
        """Activate a character and build confirmation + recap messages."""
        self.active_character = character
        messages: list[GameMessage] = []

        # Confirmation
        messages.append(GameMessage(
            type=MessageType.SESSION_EVENT,
            payload={"message": f"You are playing {character.name}"},
        ))

        # Recap from narrative log
        log_path = self.session_dir / "narrative_log.jsonl"
        log = NarrativeLog(log_path)
        entries = log.load()

        if entries:
            location = self._state.location if self._state else ""
            descriptions = [e.get("description", "") for e in entries if e.get("description")]
            events_text = "\n".join(f"- {d}" for d in descriptions)
            recap = f"Previously On...\n\nLocation: {location}\n\n{events_text}"
            messages.append(GameMessage(
                type=MessageType.SESSION_EVENT,
                payload={"event": "loaded", "recap": recap},
            ))

        return messages
