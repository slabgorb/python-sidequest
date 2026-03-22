"""Tests for WebSocket message protocol (Story 50-1).

Covers MessageType enum, GameMessage dataclass, serialization/deserialization,
and type safety per ADR §1 and session acceptance criteria.
"""

import json
import time

import pytest


# --------------------------------------------------------------------------- #
# AC1: MessageType Enum
# --------------------------------------------------------------------------- #

class TestMessageTypeEnum:
    """MessageType enum defines all valid message types."""

    def test_import(self):
        from sidequest.server.protocol import MessageType  # noqa: F401

    def test_is_enum(self):
        from sidequest.server.protocol import MessageType
        import enum
        assert issubclass(MessageType, enum.Enum)

    def test_is_str_enum(self):
        """Enum values are snake_case strings for JSON serialization."""
        from sidequest.server.protocol import MessageType
        import enum
        assert issubclass(MessageType, str)
        assert issubclass(MessageType, enum.Enum)

    # -- Client → Server types --

    def test_player_action(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.PLAYER_ACTION == "player_action"

    def test_session_control(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.SESSION_CONTROL == "session_control"

    def test_voice_signal(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.VOICE_SIGNAL == "voice_signal"

    # -- Server → Client types --

    def test_narration(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.NARRATION == "narration"

    def test_combat_event(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.COMBAT_EVENT == "combat_event"

    def test_map_update(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.MAP_UPDATE == "map_update"

    def test_audio_cue(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.AUDIO_CUE == "audio_cue"

    def test_image(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.IMAGE == "image"

    def test_voice_text(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.VOICE_TEXT == "voice_text"

    def test_turn_status(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.TURN_STATUS == "turn_status"

    def test_party_status(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.PARTY_STATUS == "party_status"

    def test_session_event(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.SESSION_EVENT == "session_event"

    def test_character_creation(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.CHARACTER_CREATION == "character_creation"

    def test_total_member_count(self):
        """Exactly 14 message types: 3 client→server + 11 server→client."""
        from sidequest.server.protocol import MessageType
        assert len(MessageType) == 14

    def test_all_values_are_snake_case_strings(self):
        from sidequest.server.protocol import MessageType
        for member in MessageType:
            assert isinstance(member.value, str)
            assert member.value == member.value.lower()
            assert " " not in member.value


# --------------------------------------------------------------------------- #
# AC2: GameMessage Dataclass
# --------------------------------------------------------------------------- #

class TestGameMessageDataclass:
    """GameMessage wraps all typed messages."""

    def test_import(self):
        from sidequest.server.protocol import GameMessage  # noqa: F401

    def test_is_dataclass(self):
        import dataclasses
        from sidequest.server.protocol import GameMessage
        assert dataclasses.is_dataclass(GameMessage)

    def test_required_fields(self):
        """type and payload are required."""
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={"text": "hello"})
        assert msg.type == MessageType.NARRATION
        assert msg.payload == {"text": "hello"}

    def test_player_id_defaults_none(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={})
        assert msg.player_id is None

    def test_player_id_set(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "attack"},
            player_id="alice",
        )
        assert msg.player_id == "alice"

    def test_timestamp_auto_set(self):
        """Timestamp defaults to current UNIX time."""
        from sidequest.server.protocol import GameMessage, MessageType
        before = time.time()
        msg = GameMessage(type=MessageType.NARRATION, payload={})
        after = time.time()
        assert before <= msg.timestamp <= after

    def test_timestamp_explicit(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(
            type=MessageType.NARRATION,
            payload={},
            timestamp=1234567890.0,
        )
        assert msg.timestamp == 1234567890.0

    def test_type_is_enum_not_string(self):
        """type field stores a MessageType enum value, not a raw string."""
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={})
        assert isinstance(msg.type, MessageType)


# --------------------------------------------------------------------------- #
# AC3: Serialization Round-Trip
# --------------------------------------------------------------------------- #

class TestSerialization:
    """GameMessage serializes to JSON and deserializes back."""

    def test_to_json_returns_string(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={"text": "tavern"})
        result = msg.to_json()
        assert isinstance(result, str)

    def test_to_json_valid_json(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={"text": "tavern"})
        parsed = json.loads(msg.to_json())
        assert isinstance(parsed, dict)

    def test_to_json_type_is_string(self):
        """type field serializes as snake_case string, not enum repr."""
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={})
        parsed = json.loads(msg.to_json())
        assert parsed["type"] == "narration"

    def test_to_json_payload(self):
        from sidequest.server.protocol import GameMessage, MessageType
        payload = {"text": "You enter a tavern.", "mood": "mysterious"}
        msg = GameMessage(type=MessageType.NARRATION, payload=payload)
        parsed = json.loads(msg.to_json())
        assert parsed["payload"] == payload

    def test_to_json_player_id_present(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "look"},
            player_id="alice",
        )
        parsed = json.loads(msg.to_json())
        assert parsed["player_id"] == "alice"

    def test_to_json_player_id_null(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={})
        parsed = json.loads(msg.to_json())
        assert parsed["player_id"] is None

    def test_to_json_timestamp_is_float(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(
            type=MessageType.NARRATION, payload={}, timestamp=1234567890.5
        )
        parsed = json.loads(msg.to_json())
        assert parsed["timestamp"] == 1234567890.5

    def test_to_json_has_all_keys(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={})
        parsed = json.loads(msg.to_json())
        assert set(parsed.keys()) == {"type", "payload", "player_id", "timestamp"}

    def test_from_json_restores_type(self):
        from sidequest.server.protocol import GameMessage, MessageType
        data = {
            "type": "narration",
            "payload": {"text": "tavern"},
            "player_id": "alice",
            "timestamp": 1234567890.0,
        }
        msg = GameMessage.from_json(data)
        assert msg.type == MessageType.NARRATION

    def test_from_json_restores_payload(self):
        from sidequest.server.protocol import GameMessage
        data = {
            "type": "combat_event",
            "payload": {"attacker": "goblin", "damage": 5},
            "player_id": None,
            "timestamp": 1234567890.0,
        }
        msg = GameMessage.from_json(data)
        assert msg.payload == {"attacker": "goblin", "damage": 5}

    def test_from_json_restores_player_id(self):
        from sidequest.server.protocol import GameMessage
        data = {
            "type": "player_action",
            "payload": {"action": "run"},
            "player_id": "bob",
            "timestamp": 1234567890.0,
        }
        msg = GameMessage.from_json(data)
        assert msg.player_id == "bob"

    def test_from_json_restores_timestamp(self):
        from sidequest.server.protocol import GameMessage
        data = {
            "type": "narration",
            "payload": {},
            "player_id": None,
            "timestamp": 9999999999.99,
        }
        msg = GameMessage.from_json(data)
        assert msg.timestamp == 9999999999.99

    def test_round_trip(self):
        """Serialize then deserialize preserves all fields."""
        from sidequest.server.protocol import GameMessage, MessageType
        original = GameMessage(
            type=MessageType.NARRATION,
            payload={"text": "You enter a tavern."},
            player_id="alice",
            timestamp=1234567890.0,
        )
        json_str = original.to_json()
        restored = GameMessage.from_json(json.loads(json_str))
        assert restored.type == original.type
        assert restored.payload == original.payload
        assert restored.player_id == original.player_id
        assert restored.timestamp == original.timestamp

    def test_round_trip_all_message_types(self):
        """Every MessageType survives a serialization round-trip."""
        from sidequest.server.protocol import GameMessage, MessageType
        for msg_type in MessageType:
            original = GameMessage(
                type=msg_type,
                payload={"test": True},
                timestamp=1000000000.0,
            )
            restored = GameMessage.from_json(json.loads(original.to_json()))
            assert restored.type == msg_type, f"Round-trip failed for {msg_type}"

    def test_round_trip_no_player_id(self):
        from sidequest.server.protocol import GameMessage, MessageType
        original = GameMessage(
            type=MessageType.TURN_STATUS,
            payload={"status": "waiting", "pending": ["bob"]},
            timestamp=1234567890.0,
        )
        restored = GameMessage.from_json(json.loads(original.to_json()))
        assert restored.player_id is None


# --------------------------------------------------------------------------- #
# AC4: Type Safety
# --------------------------------------------------------------------------- #

class TestTypeSafety:
    """Type safety and validation."""

    def test_invalid_type_string_raises(self):
        """from_json raises ValueError for unrecognized type strings."""
        from sidequest.server.protocol import GameMessage
        data = {
            "type": "not_a_real_type",
            "payload": {},
            "player_id": None,
            "timestamp": 1234567890.0,
        }
        with pytest.raises(ValueError):
            GameMessage.from_json(data)

    def test_empty_type_string_raises(self):
        from sidequest.server.protocol import GameMessage
        data = {
            "type": "",
            "payload": {},
            "player_id": None,
            "timestamp": 1234567890.0,
        }
        with pytest.raises(ValueError):
            GameMessage.from_json(data)

    def test_enum_identity(self):
        """Enum members can be compared by identity."""
        from sidequest.server.protocol import MessageType
        assert MessageType.NARRATION is MessageType.NARRATION
        assert MessageType.NARRATION is not MessageType.COMBAT_EVENT

    def test_enum_lookup_by_value(self):
        from sidequest.server.protocol import MessageType
        assert MessageType("player_action") is MessageType.PLAYER_ACTION

    def test_enum_lookup_invalid_raises(self):
        from sidequest.server.protocol import MessageType
        with pytest.raises(ValueError):
            MessageType("bogus")

    def test_message_type_is_proper_enum_not_literal(self):
        """MessageType is a real Enum class, not typing.Literal."""
        import enum
        from sidequest.server.protocol import MessageType
        assert isinstance(MessageType.NARRATION, enum.Enum)

    def test_from_json_type_becomes_enum(self):
        """Deserialized type is a MessageType enum, not a string."""
        from sidequest.server.protocol import GameMessage, MessageType
        data = {
            "type": "image",
            "payload": {"url": "http://example.com/img.png"},
            "player_id": None,
            "timestamp": 1234567890.0,
        }
        msg = GameMessage.from_json(data)
        assert isinstance(msg.type, MessageType)
        assert not isinstance(msg.type, str) or isinstance(msg.type, MessageType)
