"""Tests for server-side TTS streaming — story 57-5.

Covers: VOICE_AUDIO protocol type, TTSService, binary frame packing,
dispatch routing with audio, and graceful degradation.

RED phase — all tests should FAIL until implementation is complete.
"""

import asyncio
import json
import struct
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.narration_segment import Audience, NarrationSegment
from sidequest.server.protocol import MessageType


# --------------------------------------------------------------------------- #
# AC-1: VOICE_AUDIO type exists in protocol
# --------------------------------------------------------------------------- #


class TestVoiceAudioMessageType:
    """AC-1: MessageType.VOICE_AUDIO is a valid enum value."""

    def test_voice_audio_exists(self) -> None:
        assert hasattr(MessageType, "VOICE_AUDIO")

    def test_voice_audio_value(self) -> None:
        assert MessageType.VOICE_AUDIO == "VOICE_AUDIO"

    def test_voice_audio_is_str_enum(self) -> None:
        assert isinstance(MessageType.VOICE_AUDIO, str)

    def test_voice_audio_lookup_by_value(self) -> None:
        assert MessageType("VOICE_AUDIO") is MessageType.VOICE_AUDIO

    def test_voice_audio_round_trip_serialization(self) -> None:
        """VOICE_AUDIO survives JSON round-trip via GameMessage."""
        from sidequest.server.protocol import GameMessage

        msg = GameMessage(type=MessageType.VOICE_AUDIO, payload={"segment_id": "abc"})
        restored = GameMessage.from_dict(msg.to_dict())
        assert restored.type is MessageType.VOICE_AUDIO

    def test_total_member_count_includes_voice_audio(self) -> None:
        """MessageType enum count includes the new VOICE_AUDIO member."""
        assert len(MessageType) == 20  # 19 base + THINKING


# --------------------------------------------------------------------------- #
# AC-2: TTSService synthesizes audio
# --------------------------------------------------------------------------- #


class TestTTSService:
    """AC-2: TTSService wraps Kokoro for server-side synthesis."""

    def test_import(self) -> None:
        from sidequest.server.tts_service import TTSService  # noqa: F401

    def test_init_enabled(self) -> None:
        from sidequest.server.tts_service import TTSService

        svc = TTSService(enable=True)
        assert svc._enable is True

    def test_init_disabled(self) -> None:
        from sidequest.server.tts_service import TTSService

        svc = TTSService(enable=False)
        assert svc._enable is False

    def test_init_default_enabled(self) -> None:
        """Default is enabled."""
        from sidequest.server.tts_service import TTSService

        svc = TTSService()
        assert svc._enable is True

    @pytest.mark.asyncio
    async def test_synthesize_returns_bytes(self) -> None:
        """synthesize() returns non-empty bytes for valid text."""
        from sidequest.server.tts_service import TTSService

        svc = TTSService(enable=True)
        # Mock the engine to return fake audio
        mock_engine = AsyncMock()
        mock_engine.synthesize = AsyncMock(return_value=b"\x00\x01\x02\x03")
        svc._engine = mock_engine

        result = await svc.synthesize("Hello world")
        assert isinstance(result, bytes)
        assert len(result) > 0

    @pytest.mark.asyncio
    async def test_synthesize_calls_engine_with_text(self) -> None:
        """synthesize() passes text to the underlying engine."""
        from sidequest.server.tts_service import TTSService

        svc = TTSService(enable=True)
        mock_engine = AsyncMock()
        mock_engine.synthesize = AsyncMock(return_value=b"\x00")
        svc._engine = mock_engine

        await svc.synthesize("The tavern grows quiet.")
        mock_engine.synthesize.assert_called_once()
        call_args = mock_engine.synthesize.call_args
        assert "The tavern grows quiet." in str(call_args)

    @pytest.mark.asyncio
    async def test_synthesize_disabled_returns_empty(self) -> None:
        """When disabled, synthesize() returns empty bytes without calling engine."""
        from sidequest.server.tts_service import TTSService

        svc = TTSService(enable=False)
        result = await svc.synthesize("Should not synthesize")
        assert result == b""

    @pytest.mark.asyncio
    async def test_synthesize_with_voice_preset(self) -> None:
        """Voice preset is passed through to the engine."""
        from sidequest.server.tts_service import TTSService

        svc = TTSService(enable=True)
        mock_engine = AsyncMock()
        mock_engine.synthesize = AsyncMock(return_value=b"\x00")
        svc._engine = mock_engine

        await svc.synthesize("Hello", voice_preset="af_bella")
        call_args = mock_engine.synthesize.call_args
        assert "af_bella" in str(call_args)

    @pytest.mark.asyncio
    async def test_synthesize_empty_text_returns_empty(self) -> None:
        """Empty or whitespace-only text returns empty bytes."""
        from sidequest.server.tts_service import TTSService

        svc = TTSService(enable=True)
        mock_engine = AsyncMock()
        mock_engine.synthesize = AsyncMock(return_value=b"")
        svc._engine = mock_engine

        result = await svc.synthesize("")
        assert result == b""

    @pytest.mark.asyncio
    async def test_lazy_init_engine(self) -> None:
        """Engine is not initialized until first synthesize call."""
        from sidequest.server.tts_service import TTSService

        svc = TTSService(enable=True)
        assert svc._engine is None

    def test_type_annotations_on_public_methods(self) -> None:
        """TTSService public methods have type annotations (rule #3)."""
        from sidequest.server.tts_service import TTSService
        import inspect

        sig = inspect.signature(TTSService.synthesize)
        for name, param in sig.parameters.items():
            if name == "self":
                continue
            assert param.annotation != inspect.Parameter.empty, (
                f"TTSService.synthesize param '{name}' missing type annotation"
            )
        assert sig.return_annotation != inspect.Signature.empty


# --------------------------------------------------------------------------- #
# AC-3: Binary frames pack and unpack correctly
# --------------------------------------------------------------------------- #


class TestBinaryFramePacking:
    """AC-3: _pack_binary_frame produces recoverable frames."""

    def _make_server(self) -> "GameServer":
        """Create a minimal GameServer for testing pack/unpack."""
        from sidequest.server.app import GameServer
        from pathlib import Path

        return GameServer(genre="low_fantasy", save_dir=Path("/tmp/test_tts"))

    def test_pack_binary_frame_exists(self) -> None:
        """GameServer has _pack_binary_frame method."""
        server = self._make_server()
        assert hasattr(server, "_pack_binary_frame")

    def test_pack_returns_bytes(self) -> None:
        server = self._make_server()
        frame = server._pack_binary_frame(
            MessageType.VOICE_AUDIO, b"test_audio", {"segment_id": "abc"}
        )
        assert isinstance(frame, bytes)

    def test_pack_header_length_prefix(self) -> None:
        """First 4 bytes are big-endian uint32 header length."""
        server = self._make_server()
        frame = server._pack_binary_frame(
            MessageType.VOICE_AUDIO, b"audio", {"segment_id": "s1"}
        )
        header_len = struct.unpack(">I", frame[:4])[0]
        assert header_len > 0

    def test_pack_json_header_parseable(self) -> None:
        """JSON header can be parsed from the frame."""
        server = self._make_server()
        frame = server._pack_binary_frame(
            MessageType.VOICE_AUDIO, b"audio", {"segment_id": "s1"}
        )
        header_len = struct.unpack(">I", frame[:4])[0]
        header_bytes = frame[4 : 4 + header_len]
        header = json.loads(header_bytes)
        assert isinstance(header, dict)

    def test_pack_header_contains_type(self) -> None:
        """JSON header includes the message type."""
        server = self._make_server()
        frame = server._pack_binary_frame(
            MessageType.VOICE_AUDIO, b"audio", {"segment_id": "s1"}
        )
        header_len = struct.unpack(">I", frame[:4])[0]
        header = json.loads(frame[4 : 4 + header_len])
        assert header["type"] == "VOICE_AUDIO"

    def test_pack_header_contains_metadata(self) -> None:
        """JSON header includes the segment_id metadata."""
        server = self._make_server()
        frame = server._pack_binary_frame(
            MessageType.VOICE_AUDIO, b"audio", {"segment_id": "abc123"}
        )
        header_len = struct.unpack(">I", frame[:4])[0]
        header = json.loads(frame[4 : 4 + header_len])
        assert header["segment_id"] == "abc123"

    def test_pack_audio_data_recoverable(self) -> None:
        """Audio data bytes follow the header and match input."""
        server = self._make_server()
        audio_data = b"\x00\x01\x02\x03\xff\xfe"
        frame = server._pack_binary_frame(
            MessageType.VOICE_AUDIO, audio_data, {"segment_id": "s1"}
        )
        header_len = struct.unpack(">I", frame[:4])[0]
        recovered_audio = frame[4 + header_len :]
        assert recovered_audio == audio_data

    def test_pack_empty_audio(self) -> None:
        """Packing with empty audio data still produces valid frame."""
        server = self._make_server()
        frame = server._pack_binary_frame(
            MessageType.VOICE_AUDIO, b"", {"segment_id": "s1"}
        )
        header_len = struct.unpack(">I", frame[:4])[0]
        recovered_audio = frame[4 + header_len :]
        assert recovered_audio == b""

    def test_pack_large_audio_data(self) -> None:
        """Large audio payloads pack correctly."""
        server = self._make_server()
        # ~100KB of fake PCM data
        audio_data = b"\x42" * 100_000
        frame = server._pack_binary_frame(
            MessageType.VOICE_AUDIO, audio_data, {"segment_id": "big"}
        )
        header_len = struct.unpack(">I", frame[:4])[0]
        recovered = frame[4 + header_len :]
        assert recovered == audio_data
        assert len(recovered) == 100_000

    def test_pack_header_includes_format_metadata(self) -> None:
        """Frame header can include format and sample_rate."""
        server = self._make_server()
        frame = server._pack_binary_frame(
            MessageType.VOICE_AUDIO,
            b"audio",
            {"segment_id": "s1", "format": "pcm_f32le", "sample_rate": 24000},
        )
        header_len = struct.unpack(">I", frame[:4])[0]
        header = json.loads(frame[4 : 4 + header_len])
        assert header["format"] == "pcm_f32le"
        assert header["sample_rate"] == 24000

    def test_pack_empty_metadata(self) -> None:
        """Packing with empty metadata dict still works."""
        server = self._make_server()
        frame = server._pack_binary_frame(
            MessageType.VOICE_AUDIO, b"audio", {}
        )
        header_len = struct.unpack(">I", frame[:4])[0]
        header = json.loads(frame[4 : 4 + header_len])
        assert header["type"] == "VOICE_AUDIO"


# --------------------------------------------------------------------------- #
# AC-4: Voice segments dispatch audio to correct players
# --------------------------------------------------------------------------- #


class TestDispatchVoiceWithAudio:
    """AC-4: dispatch_voice_segments sends VOICE_AUDIO frames + VOICE_TEXT."""

    def _make_server_with_clients(self) -> tuple:
        """Set up a GameServer with 2 mock clients and a mock TTSService."""
        from sidequest.server.app import GameServer
        from pathlib import Path

        server = GameServer(genre="low_fantasy", save_dir=Path("/tmp/test_tts"))

        # Mock WebSocket clients
        ws1 = AsyncMock()
        ws1.closed = False
        ws1.send_bytes = AsyncMock()
        ws1.send_json = AsyncMock()

        ws2 = AsyncMock()
        ws2.closed = False
        ws2.send_bytes = AsyncMock()
        ws2.send_json = AsyncMock()

        server.clients = {"player1": ws1, "player2": ws2}

        return server, ws1, ws2

    @pytest.mark.asyncio
    async def test_send_binary_exists(self) -> None:
        """GameServer has send_binary method."""
        server, _, _ = self._make_server_with_clients()
        assert hasattr(server, "send_binary")

    @pytest.mark.asyncio
    async def test_broadcast_binary_exists(self) -> None:
        """GameServer has broadcast_binary method."""
        server, _, _ = self._make_server_with_clients()
        assert hasattr(server, "broadcast_binary")

    @pytest.mark.asyncio
    async def test_broadcast_binary_sends_to_all(self) -> None:
        """broadcast_binary sends the same frame to all connected clients."""
        server, ws1, ws2 = self._make_server_with_clients()

        await server.broadcast_binary(
            MessageType.VOICE_AUDIO, b"audio_data", metadata={"segment_id": "s1"}
        )

        ws1.send_bytes.assert_called_once()
        ws2.send_bytes.assert_called_once()
        # Both should receive the same frame
        assert ws1.send_bytes.call_args == ws2.send_bytes.call_args

    @pytest.mark.asyncio
    async def test_send_binary_targets_single_player(self) -> None:
        """send_binary sends only to the specified player."""
        server, ws1, ws2 = self._make_server_with_clients()

        await server.send_binary(
            "player1", MessageType.VOICE_AUDIO, b"secret_audio",
            metadata={"segment_id": "whisper1"}
        )

        ws1.send_bytes.assert_called_once()
        ws2.send_bytes.assert_not_called()

    @pytest.mark.asyncio
    async def test_send_binary_unknown_player_no_error(self) -> None:
        """send_binary silently skips unknown player IDs."""
        server, ws1, ws2 = self._make_server_with_clients()

        # Should not raise
        await server.send_binary(
            "nonexistent_player", MessageType.VOICE_AUDIO, b"audio",
            metadata={"segment_id": "s1"}
        )

        ws1.send_bytes.assert_not_called()
        ws2.send_bytes.assert_not_called()

    @pytest.mark.asyncio
    async def test_send_binary_skips_closed_ws(self) -> None:
        """send_binary does not send to a closed WebSocket."""
        server, ws1, ws2 = self._make_server_with_clients()
        ws1.closed = True

        await server.send_binary(
            "player1", MessageType.VOICE_AUDIO, b"audio",
            metadata={"segment_id": "s1"}
        )

        ws1.send_bytes.assert_not_called()

    @pytest.mark.asyncio
    async def test_broadcast_binary_skips_closed(self) -> None:
        """broadcast_binary skips closed WebSockets."""
        server, ws1, ws2 = self._make_server_with_clients()
        ws2.closed = True

        await server.broadcast_binary(
            MessageType.VOICE_AUDIO, b"audio", metadata={"segment_id": "s1"}
        )

        ws1.send_bytes.assert_called_once()
        ws2.send_bytes.assert_not_called()

    @pytest.mark.asyncio
    async def test_dispatch_broadcast_segment_sends_audio(self) -> None:
        """dispatch_voice_segments sends VOICE_AUDIO for broadcast segments."""
        server, ws1, ws2 = self._make_server_with_clients()

        # Mock the TTS service
        mock_tts = AsyncMock()
        mock_tts.synthesize = AsyncMock(return_value=b"\x00\x01\x02")
        server.tts_service = mock_tts

        segment = NarrationSegment(
            text="The dragon roars.",
            audience=Audience.ALL,
        )
        await server.dispatch_voice_segments([segment])

        # Both clients should receive binary audio
        assert ws1.send_bytes.called
        assert ws2.send_bytes.called

    @pytest.mark.asyncio
    async def test_dispatch_whisper_segment_targets_player(self) -> None:
        """Whisper segments send audio only to the target player."""
        server, ws1, ws2 = self._make_server_with_clients()

        mock_tts = AsyncMock()
        mock_tts.synthesize = AsyncMock(return_value=b"\x00\x01\x02")
        server.tts_service = mock_tts

        whisper = NarrationSegment(
            text="Only you hear the whisper.",
            audience=Audience.SPECIFIC_PLAYER,
            target_player="player1",
        )
        await server.dispatch_voice_segments([whisper])

        # player1 gets binary audio, player2 does not
        assert ws1.send_bytes.called
        assert not ws2.send_bytes.called

    @pytest.mark.asyncio
    async def test_dispatch_also_sends_voice_text(self) -> None:
        """dispatch_voice_segments sends VOICE_TEXT alongside VOICE_AUDIO."""
        server, ws1, ws2 = self._make_server_with_clients()

        mock_tts = AsyncMock()
        mock_tts.synthesize = AsyncMock(return_value=b"\x00\x01\x02")
        server.tts_service = mock_tts

        segment = NarrationSegment(
            text="The door opens.",
            audience=Audience.ALL,
        )
        await server.dispatch_voice_segments([segment])

        # Should also get VOICE_TEXT JSON messages
        json_calls = ws1.send_json.call_args_list
        voice_text_sent = any(
            call.args[0].get("type") == "VOICE_TEXT"
            for call in json_calls
            if call.args
        )
        assert voice_text_sent, "VOICE_TEXT should also be sent alongside VOICE_AUDIO"

    @pytest.mark.asyncio
    async def test_dispatch_empty_audio_skips_binary(self) -> None:
        """If TTS returns empty bytes, no binary frame is sent."""
        server, ws1, ws2 = self._make_server_with_clients()

        mock_tts = AsyncMock()
        mock_tts.synthesize = AsyncMock(return_value=b"")
        server.tts_service = mock_tts

        segment = NarrationSegment(
            text="Silent segment.",
            audience=Audience.ALL,
        )
        await server.dispatch_voice_segments([segment])

        # No binary frames sent (TTS returned empty)
        ws1.send_bytes.assert_not_called()
        ws2.send_bytes.assert_not_called()

    @pytest.mark.asyncio
    async def test_dispatch_multiple_segments(self) -> None:
        """Multiple segments each get their own audio frame."""
        server, ws1, ws2 = self._make_server_with_clients()

        mock_tts = AsyncMock()
        mock_tts.synthesize = AsyncMock(return_value=b"\x00\x01")
        server.tts_service = mock_tts

        segments = [
            NarrationSegment(text="First.", audience=Audience.ALL),
            NarrationSegment(text="Second.", audience=Audience.ALL),
        ]
        await server.dispatch_voice_segments(segments)

        # Each client should get 2 binary frames
        assert ws1.send_bytes.call_count == 2
        assert ws2.send_bytes.call_count == 2


# --------------------------------------------------------------------------- #
# AC-5: Graceful degradation without Kokoro
# --------------------------------------------------------------------------- #


class TestGracefulDegradation:
    """AC-5: Missing Kokoro → only VOICE_TEXT sent, no errors."""

    @pytest.mark.asyncio
    async def test_disabled_tts_no_binary_frames(self) -> None:
        """With TTS disabled, dispatch sends no binary frames."""
        from sidequest.server.app import GameServer
        from pathlib import Path

        server = GameServer(genre="low_fantasy", save_dir=Path("/tmp/test_tts"))

        ws1 = AsyncMock()
        ws1.closed = False
        ws1.send_bytes = AsyncMock()
        ws1.send_json = AsyncMock()
        server.clients = {"player1": ws1}

        # TTS disabled
        mock_tts = AsyncMock()
        mock_tts.synthesize = AsyncMock(return_value=b"")
        mock_tts._enable = False
        server.tts_service = mock_tts

        segment = NarrationSegment(text="Hello.", audience=Audience.ALL)
        await server.dispatch_voice_segments([segment])

        ws1.send_bytes.assert_not_called()

    @pytest.mark.asyncio
    async def test_disabled_tts_still_sends_voice_text(self) -> None:
        """With TTS disabled, VOICE_TEXT is still sent normally."""
        from sidequest.server.app import GameServer
        from pathlib import Path

        server = GameServer(genre="low_fantasy", save_dir=Path("/tmp/test_tts"))

        ws1 = AsyncMock()
        ws1.closed = False
        ws1.send_bytes = AsyncMock()
        ws1.send_json = AsyncMock()
        server.clients = {"player1": ws1}

        mock_tts = AsyncMock()
        mock_tts.synthesize = AsyncMock(return_value=b"")
        mock_tts._enable = False
        server.tts_service = mock_tts

        segment = NarrationSegment(text="Hello.", audience=Audience.ALL)
        await server.dispatch_voice_segments([segment])

        # VOICE_TEXT should still be sent
        assert ws1.send_json.called

    @pytest.mark.asyncio
    async def test_synthesis_error_does_not_propagate(self) -> None:
        """If synthesis raises an exception, it's handled gracefully."""
        from sidequest.server.app import GameServer
        from pathlib import Path

        server = GameServer(genre="low_fantasy", save_dir=Path("/tmp/test_tts"))

        ws1 = AsyncMock()
        ws1.closed = False
        ws1.send_bytes = AsyncMock()
        ws1.send_json = AsyncMock()
        server.clients = {"player1": ws1}

        mock_tts = AsyncMock()
        mock_tts.synthesize = AsyncMock(side_effect=RuntimeError("Kokoro crashed"))
        server.tts_service = mock_tts

        segment = NarrationSegment(text="Hello.", audience=Audience.ALL)

        # Should not raise — errors are caught internally
        await server.dispatch_voice_segments([segment])

        # VOICE_TEXT should still be sent despite synthesis failure
        assert ws1.send_json.called

    @pytest.mark.asyncio
    async def test_tts_service_init_failure_handled(self) -> None:
        """If TTSService engine init fails, it degrades to disabled."""
        from sidequest.server.tts_service import TTSService

        svc = TTSService(enable=True)

        # Mock _init_engine to fail
        async def fail_init() -> None:
            raise ImportError("kokoro not installed")

        svc._init_engine = fail_init  # type: ignore[assignment]

        # synthesize should handle the error gracefully
        result = await svc.synthesize("Hello")
        assert result == b""


# --------------------------------------------------------------------------- #
# Rule enforcement tests (Python review checklist)
# --------------------------------------------------------------------------- #


class TestRuleEnforcement:
    """Tests derived from .pennyfarthing/gates/lang-review/python.md."""

    def test_tts_service_no_mutable_default_args(self) -> None:
        """Rule #2: No mutable default arguments in TTSService."""
        from sidequest.server.tts_service import TTSService
        import inspect

        sig = inspect.signature(TTSService.__init__)
        for name, param in sig.parameters.items():
            if name == "self":
                continue
            if param.default is not inspect.Parameter.empty:
                assert not isinstance(param.default, (list, dict, set)), (
                    f"TTSService.__init__ param '{name}' has mutable default"
                )

    def test_tts_service_synthesize_is_async(self) -> None:
        """Rule #9: synthesize() must be async (not blocking)."""
        from sidequest.server.tts_service import TTSService
        import asyncio

        assert asyncio.iscoroutinefunction(TTSService.synthesize)

    def test_tts_service_init_engine_is_async(self) -> None:
        """Rule #9: _init_engine must be async."""
        from sidequest.server.tts_service import TTSService
        import asyncio

        assert asyncio.iscoroutinefunction(TTSService._init_engine)

    def test_send_binary_is_async(self) -> None:
        """Rule #9: send_binary must be async."""
        from sidequest.server.app import GameServer
        import asyncio

        assert asyncio.iscoroutinefunction(GameServer.send_binary)

    def test_broadcast_binary_is_async(self) -> None:
        """Rule #9: broadcast_binary must be async."""
        from sidequest.server.app import GameServer
        import asyncio

        assert asyncio.iscoroutinefunction(GameServer.broadcast_binary)
