"""Tests for WebSocket character selection and Previously On recap.

Story 43-2: Character selection and Previously On recap
TDD RED — tests for returning-player character selection flow.

Acceptance criteria:
  AC1: Returning player connects → receives list of saved characters
  AC2: Player selects a character via WS message
  AC3: After selection → "Previously On..." recap sent with location, last events
  AC4: New player (no saved characters) → routes to character creation
  AC5: Invalid character selection (wrong ID) → error handling
  AC6: Auto-select when only one character exists
  AC7: Confirmation message "You are playing {character_name}" after selection
"""

import json
from pathlib import Path

import pytest

from sidequest.game.character import Character
from sidequest.game.persistence import NarrativeLog
from sidequest.game.state import GameState
from sidequest.server.protocol import GameMessage, MessageType
from sidequest.server.session_handler import SessionHandler


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_state_with_characters(
    tmp_path: Path,
    characters: list[Character],
    location: str = "The Rusty Anchor",
    narrative_entries: list[dict] | None = None,
) -> Path:
    """Create a saved session directory with state and optional narrative log."""
    state = GameState(
        genre_slug="low_fantasy",
        characters=characters,
        location=location,
        time_of_day="dusk",
    )
    state.save(tmp_path / "state.json")
    if narrative_entries:
        log = NarrativeLog(tmp_path / "narrative_log.jsonl")
        for entry in narrative_entries:
            log.append(entry)
    return tmp_path


def _make_handler(session_dir: Path, player_name: str = "Keith") -> SessionHandler:
    """Create a SessionHandler for a player connecting to a saved session."""
    return SessionHandler(session_dir=session_dir, player_name=player_name)


# ---------------------------------------------------------------------------
# AC1: Returning player connects → receives list of saved characters
# ---------------------------------------------------------------------------


class TestCharacterListOnConnect:
    """AC1: When a returning player connects and has saved characters,
    the server sends a CHARACTER_CREATION message with state="select"
    and the list of their characters."""

    def test_returning_player_receives_character_list(self, tmp_path):
        """Player with saved characters gets a select message."""
        chars = [
            Character(name="Elara", char_class="Cleric", player_name="Keith"),
            Character(name="Gorm", char_class="Fighter", player_name="Keith"),
        ]
        session_dir = _make_state_with_characters(tmp_path, chars)
        handler = _make_handler(session_dir, player_name="Keith")

        messages = handler.on_connect()

        select_msg = _find_message(messages, MessageType.CHARACTER_CREATION)
        assert select_msg is not None
        assert select_msg.payload["state"] == "select"

    def test_character_list_contains_character_details(self, tmp_path):
        """The character list includes name, class, and level for each character."""
        chars = [
            Character(name="Elara", char_class="Cleric", level=3, player_name="Keith"),
            Character(name="Gorm", char_class="Fighter", level=5, player_name="Keith"),
        ]
        session_dir = _make_state_with_characters(tmp_path, chars)
        handler = _make_handler(session_dir, player_name="Keith")

        messages = handler.on_connect()

        select_msg = _find_message(messages, MessageType.CHARACTER_CREATION)
        char_list = select_msg.payload["characters"]
        assert len(char_list) == 2
        names = {c["name"] for c in char_list}
        assert names == {"Elara", "Gorm"}
        elara = next(c for c in char_list if c["name"] == "Elara")
        assert elara["char_class"] == "Cleric"
        assert elara["level"] == 3

    def test_only_players_own_characters_returned(self, tmp_path):
        """A player only sees their own characters, not other players'."""
        chars = [
            Character(name="Elara", char_class="Cleric", player_name="Keith"),
            Character(name="Gorm", char_class="Fighter", player_name="Alex"),
        ]
        session_dir = _make_state_with_characters(tmp_path, chars)
        handler = _make_handler(session_dir, player_name="Keith")

        messages = handler.on_connect()

        select_msg = _find_message(messages, MessageType.CHARACTER_CREATION)
        char_list = select_msg.payload["characters"]
        assert len(char_list) == 1
        assert char_list[0]["name"] == "Elara"


# ---------------------------------------------------------------------------
# AC2: Player selects a character via WS message
# ---------------------------------------------------------------------------


class TestCharacterSelection:
    """AC2: Player sends a character selection message and the server
    activates that character for the session."""

    def test_select_character_by_name(self, tmp_path):
        """Player selects a character by name and it becomes active."""
        chars = [
            Character(name="Elara", char_class="Cleric", player_name="Keith"),
            Character(name="Gorm", char_class="Fighter", player_name="Keith"),
        ]
        session_dir = _make_state_with_characters(tmp_path, chars)
        handler = _make_handler(session_dir, player_name="Keith")
        handler.on_connect()

        messages = handler.select_character("Elara")

        assert handler.active_character is not None
        assert handler.active_character.name == "Elara"

    def test_select_character_sends_confirmation(self, tmp_path):
        """After selection, server sends 'You are playing {name}' confirmation."""
        chars = [
            Character(name="Elara", char_class="Cleric", player_name="Keith"),
        ]
        session_dir = _make_state_with_characters(tmp_path, chars)
        handler = _make_handler(session_dir, player_name="Keith")
        handler.on_connect()

        messages = handler.select_character("Elara")

        confirm_msg = _find_message(messages, MessageType.SESSION_EVENT)
        assert confirm_msg is not None
        assert "You are playing Elara" in confirm_msg.payload.get("message", "")


# ---------------------------------------------------------------------------
# AC3: After selection → recap sent with location and last events
# ---------------------------------------------------------------------------


class TestRecapAfterSelection:
    """AC3: After character selection, a SESSION_EVENT with event="loaded"
    delivers the Previously On recap including location and narrative context."""

    def test_recap_sent_after_selection(self, tmp_path):
        """Selecting a character triggers a recap SESSION_EVENT."""
        chars = [Character(name="Elara", char_class="Cleric", player_name="Keith")]
        entries = [
            {"timestamp": "T1", "description": "Party arrived at the village"},
            {"timestamp": "T2", "description": "Discovered the hidden shrine"},
        ]
        session_dir = _make_state_with_characters(
            tmp_path, chars, narrative_entries=entries
        )
        handler = _make_handler(session_dir, player_name="Keith")
        handler.on_connect()

        messages = handler.select_character("Elara")

        recap_msg = _find_message_with_event(messages, "loaded")
        assert recap_msg is not None
        assert "recap" in recap_msg.payload

    def test_recap_includes_location(self, tmp_path):
        """Recap mentions the party's current location."""
        chars = [Character(name="Elara", char_class="Cleric", player_name="Keith")]
        entries = [{"timestamp": "T1", "description": "Something happened"}]
        session_dir = _make_state_with_characters(
            tmp_path, chars, location="The Rusty Anchor", narrative_entries=entries
        )
        handler = _make_handler(session_dir, player_name="Keith")
        handler.on_connect()

        messages = handler.select_character("Elara")

        recap_msg = _find_message_with_event(messages, "loaded")
        assert "Rusty Anchor" in recap_msg.payload["recap"]

    def test_recap_includes_last_events(self, tmp_path):
        """Recap includes descriptions from the narrative log."""
        chars = [Character(name="Elara", char_class="Cleric", player_name="Keith")]
        entries = [
            {"timestamp": "T1", "description": "Fought the bandits on the road"},
            {"timestamp": "T2", "description": "Made camp by the river"},
        ]
        session_dir = _make_state_with_characters(
            tmp_path, chars, narrative_entries=entries
        )
        handler = _make_handler(session_dir, player_name="Keith")
        handler.on_connect()

        messages = handler.select_character("Elara")

        recap_msg = _find_message_with_event(messages, "loaded")
        recap_text = recap_msg.payload["recap"]
        assert "bandits" in recap_text.lower()
        assert "camp" in recap_text.lower() or "river" in recap_text.lower()

    def test_recap_has_previously_on_header(self, tmp_path):
        """Recap starts with 'Previously On' header."""
        chars = [Character(name="Elara", char_class="Cleric", player_name="Keith")]
        entries = [{"timestamp": "T1", "description": "Something happened"}]
        session_dir = _make_state_with_characters(
            tmp_path, chars, narrative_entries=entries
        )
        handler = _make_handler(session_dir, player_name="Keith")
        handler.on_connect()

        messages = handler.select_character("Elara")

        recap_msg = _find_message_with_event(messages, "loaded")
        assert "previously on" in recap_msg.payload["recap"].lower()

    def test_no_recap_when_no_narrative_history(self, tmp_path):
        """No recap event when there's no narrative log (brand new session)."""
        chars = [Character(name="Elara", char_class="Cleric", player_name="Keith")]
        session_dir = _make_state_with_characters(tmp_path, chars)
        handler = _make_handler(session_dir, player_name="Keith")
        handler.on_connect()

        messages = handler.select_character("Elara")

        recap_msg = _find_message_with_event(messages, "loaded")
        # Either no recap message or recap is empty
        if recap_msg is not None:
            assert recap_msg.payload.get("recap", "") == ""


# ---------------------------------------------------------------------------
# AC4: New player (no saved characters) → routes to character creation
# ---------------------------------------------------------------------------


class TestNewPlayerRouting:
    """AC4: A player with no saved characters is routed to character creation
    instead of character selection."""

    def test_new_player_gets_creation_flow(self, tmp_path):
        """Player with no characters gets CHARACTER_CREATION with state='create'."""
        session_dir = _make_state_with_characters(tmp_path, characters=[])
        handler = _make_handler(session_dir, player_name="NewPlayer")

        messages = handler.on_connect()

        create_msg = _find_message(messages, MessageType.CHARACTER_CREATION)
        assert create_msg is not None
        assert create_msg.payload["state"] == "create"

    def test_new_player_no_select_message(self, tmp_path):
        """New player should NOT receive a select state."""
        # Other players have characters but this player doesn't
        chars = [Character(name="Elara", char_class="Cleric", player_name="Keith")]
        session_dir = _make_state_with_characters(tmp_path, chars)
        handler = _make_handler(session_dir, player_name="NewPlayer")

        messages = handler.on_connect()

        create_msg = _find_message(messages, MessageType.CHARACTER_CREATION)
        assert create_msg is not None
        assert create_msg.payload["state"] == "create"


# ---------------------------------------------------------------------------
# AC5: Invalid character selection → error handling
# ---------------------------------------------------------------------------


class TestInvalidSelection:
    """AC5: Selecting a character that doesn't exist or belongs to another
    player returns an error."""

    def test_select_nonexistent_character(self, tmp_path):
        """Selecting a character name that doesn't exist returns an error."""
        chars = [Character(name="Elara", char_class="Cleric", player_name="Keith")]
        session_dir = _make_state_with_characters(tmp_path, chars)
        handler = _make_handler(session_dir, player_name="Keith")
        handler.on_connect()

        messages = handler.select_character("Zephyr")

        error_msg = _find_message(messages, MessageType.ERROR)
        assert error_msg is not None
        assert handler.active_character is None

    def test_select_other_players_character(self, tmp_path):
        """Selecting another player's character returns an error."""
        chars = [
            Character(name="Elara", char_class="Cleric", player_name="Keith"),
            Character(name="Gorm", char_class="Fighter", player_name="Alex"),
        ]
        session_dir = _make_state_with_characters(tmp_path, chars)
        handler = _make_handler(session_dir, player_name="Keith")
        handler.on_connect()

        messages = handler.select_character("Gorm")

        error_msg = _find_message(messages, MessageType.ERROR)
        assert error_msg is not None
        assert handler.active_character is None

    def test_select_before_connect_raises(self, tmp_path):
        """Selecting a character before on_connect should raise or error."""
        chars = [Character(name="Elara", char_class="Cleric", player_name="Keith")]
        session_dir = _make_state_with_characters(tmp_path, chars)
        handler = _make_handler(session_dir, player_name="Keith")

        with pytest.raises(Exception):
            handler.select_character("Elara")


# ---------------------------------------------------------------------------
# AC6: Auto-select when only one character exists
# ---------------------------------------------------------------------------


class TestAutoSelect:
    """AC6: When a returning player has exactly one character, auto-select it
    and deliver the recap immediately on connect."""

    def test_single_character_auto_selected(self, tmp_path):
        """One character → auto-select, no selection prompt needed."""
        chars = [Character(name="Elara", char_class="Cleric", player_name="Keith")]
        entries = [{"timestamp": "T1", "description": "Left the village at dawn"}]
        session_dir = _make_state_with_characters(
            tmp_path, chars, narrative_entries=entries
        )
        handler = _make_handler(session_dir, player_name="Keith")

        messages = handler.on_connect()

        # Character should be auto-selected
        assert handler.active_character is not None
        assert handler.active_character.name == "Elara"

    def test_auto_select_sends_confirmation(self, tmp_path):
        """Auto-selected character still gets the confirmation message."""
        chars = [Character(name="Elara", char_class="Cleric", player_name="Keith")]
        session_dir = _make_state_with_characters(tmp_path, chars)
        handler = _make_handler(session_dir, player_name="Keith")

        messages = handler.on_connect()

        confirm_msg = _find_message(messages, MessageType.SESSION_EVENT)
        assert confirm_msg is not None
        assert "You are playing Elara" in confirm_msg.payload.get("message", "")

    def test_auto_select_delivers_recap(self, tmp_path):
        """Auto-selected character gets the recap in the same connect flow."""
        chars = [Character(name="Elara", char_class="Cleric", player_name="Keith")]
        entries = [{"timestamp": "T1", "description": "Defeated the swamp troll"}]
        session_dir = _make_state_with_characters(
            tmp_path, chars, narrative_entries=entries
        )
        handler = _make_handler(session_dir, player_name="Keith")

        messages = handler.on_connect()

        recap_msg = _find_message_with_event(messages, "loaded")
        assert recap_msg is not None
        assert "swamp troll" in recap_msg.payload["recap"].lower()

    def test_multiple_characters_not_auto_selected(self, tmp_path):
        """Two+ characters → no auto-select, player must choose."""
        chars = [
            Character(name="Elara", char_class="Cleric", player_name="Keith"),
            Character(name="Gorm", char_class="Fighter", player_name="Keith"),
        ]
        session_dir = _make_state_with_characters(tmp_path, chars)
        handler = _make_handler(session_dir, player_name="Keith")

        messages = handler.on_connect()

        assert handler.active_character is None
        select_msg = _find_message(messages, MessageType.CHARACTER_CREATION)
        assert select_msg.payload["state"] == "select"


# ---------------------------------------------------------------------------
# Helpers for message inspection
# ---------------------------------------------------------------------------


def _find_message(
    messages: list[GameMessage], msg_type: MessageType
) -> GameMessage | None:
    """Find the first message of a given type."""
    for msg in messages:
        if msg.type == msg_type:
            return msg
    return None


def _find_message_with_event(
    messages: list[GameMessage], event: str
) -> GameMessage | None:
    """Find a SESSION_EVENT message with a specific event value."""
    for msg in messages:
        if msg.type == MessageType.SESSION_EVENT and msg.payload.get("event") == event:
            return msg
    return None
