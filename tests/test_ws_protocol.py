"""Tests for WebSocket message protocol.

Covers MessageType enum, GameMessage dataclass, serialization/deserialization,
and type safety — updated to match the actual protocol implementation.
"""

import json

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
        """Enum values are strings for JSON serialization."""
        from sidequest.server.protocol import MessageType
        import enum
        assert issubclass(MessageType, str)
        assert issubclass(MessageType, enum.Enum)

    # -- Core types --

    def test_player_action(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.PLAYER_ACTION == "PLAYER_ACTION"

    def test_narration(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.NARRATION == "NARRATION"

    def test_narration_chunk(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.NARRATION_CHUNK == "NARRATION_CHUNK"

    def test_narration_end(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.NARRATION_END == "NARRATION_END"

    def test_session_event(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.SESSION_EVENT == "SESSION_EVENT"

    def test_character_creation(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.CHARACTER_CREATION == "CHARACTER_CREATION"

    def test_turn_status(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.TURN_STATUS == "TURN_STATUS"

    def test_party_status(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.PARTY_STATUS == "PARTY_STATUS"

    def test_map_update(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.MAP_UPDATE == "MAP_UPDATE"

    def test_character_sheet(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.CHARACTER_SHEET == "CHARACTER_SHEET"

    def test_inventory(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.INVENTORY == "INVENTORY"

    def test_image(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.IMAGE == "IMAGE"

    def test_audio_cue(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.AUDIO_CUE == "AUDIO_CUE"

    def test_voice_text(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.VOICE_TEXT == "VOICE_TEXT"

    def test_voice_signal(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.VOICE_SIGNAL == "VOICE_SIGNAL"

    def test_error(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.ERROR == "ERROR"

    def test_action_queue(self):
        from sidequest.server.protocol import MessageType
        assert MessageType.ACTION_QUEUE == "ACTION_QUEUE"

    def test_total_member_count(self):
        """All message types accounted for."""
        from sidequest.server.protocol import MessageType
        assert len(MessageType) == 18

    def test_all_values_are_strings(self):
        from sidequest.server.protocol import MessageType
        for member in MessageType:
            assert isinstance(member.value, str)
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

    def test_player_id_defaults_empty(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={})
        assert msg.player_id == ""

    def test_player_id_set(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "attack"},
            player_id="alice",
        )
        assert msg.player_id == "alice"

    def test_type_is_enum_not_string(self):
        """type field stores a MessageType enum value, not a raw string."""
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={})
        assert isinstance(msg.type, MessageType)


# --------------------------------------------------------------------------- #
# AC3: Serialization Round-Trip
# --------------------------------------------------------------------------- #

class TestSerialization:
    """GameMessage serializes to dict and deserializes back."""

    def test_to_dict_returns_dict(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={"text": "tavern"})
        result = msg.to_dict()
        assert isinstance(result, dict)

    def test_to_dict_type_is_string(self):
        """type field serializes as string value."""
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={})
        result = msg.to_dict()
        assert result["type"] == "NARRATION"

    def test_to_dict_payload(self):
        from sidequest.server.protocol import GameMessage, MessageType
        payload = {"text": "You enter a tavern.", "mood": "mysterious"}
        msg = GameMessage(type=MessageType.NARRATION, payload=payload)
        result = msg.to_dict()
        assert result["payload"] == payload

    def test_to_dict_player_id_present(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(
            type=MessageType.PLAYER_ACTION,
            payload={"action": "look"},
            player_id="alice",
        )
        result = msg.to_dict()
        assert result["player_id"] == "alice"

    def test_to_dict_has_all_keys(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={})
        result = msg.to_dict()
        assert set(result.keys()) == {"type", "payload", "player_id"}

    def test_to_dict_json_serializable(self):
        from sidequest.server.protocol import GameMessage, MessageType
        msg = GameMessage(type=MessageType.NARRATION, payload={"text": "tavern"})
        json_str = json.dumps(msg.to_dict())
        assert isinstance(json_str, str)

    def test_from_dict_restores_type(self):
        from sidequest.server.protocol import GameMessage, MessageType
        data = {
            "type": "NARRATION",
            "payload": {"text": "tavern"},
            "player_id": "alice",
        }
        msg = GameMessage.from_dict(data)
        assert msg.type == MessageType.NARRATION

    def test_from_dict_restores_payload(self):
        from sidequest.server.protocol import GameMessage
        data = {
            "type": "IMAGE",
            "payload": {"url": "http://example.com/img.png"},
        }
        msg = GameMessage.from_dict(data)
        assert msg.payload == {"url": "http://example.com/img.png"}

    def test_from_dict_restores_player_id(self):
        from sidequest.server.protocol import GameMessage
        data = {
            "type": "PLAYER_ACTION",
            "payload": {"action": "run"},
            "player_id": "bob",
        }
        msg = GameMessage.from_dict(data)
        assert msg.player_id == "bob"

    def test_round_trip(self):
        """Serialize then deserialize preserves all fields."""
        from sidequest.server.protocol import GameMessage, MessageType
        original = GameMessage(
            type=MessageType.NARRATION,
            payload={"text": "You enter a tavern."},
            player_id="alice",
        )
        restored = GameMessage.from_dict(original.to_dict())
        assert restored.type == original.type
        assert restored.payload == original.payload
        assert restored.player_id == original.player_id

    def test_round_trip_all_message_types(self):
        """Every MessageType survives a serialization round-trip."""
        from sidequest.server.protocol import GameMessage, MessageType
        for msg_type in MessageType:
            original = GameMessage(type=msg_type, payload={"test": True})
            restored = GameMessage.from_dict(original.to_dict())
            assert restored.type == msg_type, f"Round-trip failed for {msg_type}"


# --------------------------------------------------------------------------- #
# AC4: Type Safety
# --------------------------------------------------------------------------- #

class TestTypeSafety:
    """Type safety and validation."""

    def test_invalid_type_string_raises(self):
        """from_dict raises ValueError for unrecognized type strings."""
        from sidequest.server.protocol import GameMessage
        data = {"type": "not_a_real_type", "payload": {}}
        with pytest.raises(ValueError):
            GameMessage.from_dict(data)

    def test_empty_type_string_raises(self):
        from sidequest.server.protocol import GameMessage
        data = {"type": "", "payload": {}}
        with pytest.raises(ValueError):
            GameMessage.from_dict(data)

    def test_enum_identity(self):
        """Enum members can be compared by identity."""
        from sidequest.server.protocol import MessageType
        assert MessageType.NARRATION is MessageType.NARRATION
        assert MessageType.NARRATION is not MessageType.IMAGE

    def test_enum_lookup_by_value(self):
        from sidequest.server.protocol import MessageType
        assert MessageType("PLAYER_ACTION") is MessageType.PLAYER_ACTION

    def test_enum_lookup_invalid_raises(self):
        from sidequest.server.protocol import MessageType
        with pytest.raises(ValueError):
            MessageType("bogus")

    def test_message_type_is_proper_enum_not_literal(self):
        import enum
        from sidequest.server.protocol import MessageType
        assert isinstance(MessageType.NARRATION, enum.Enum)

    def test_from_dict_type_becomes_enum(self):
        from sidequest.server.protocol import GameMessage, MessageType
        data = {
            "type": "IMAGE",
            "payload": {"url": "http://example.com/img.png"},
        }
        msg = GameMessage.from_dict(data)
        assert isinstance(msg.type, MessageType)
