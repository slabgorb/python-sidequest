"""Tests for whisper TTS — private narration audio to one client.

Story 44-4: When a whisper narration segment is generated, TTS audio should
be synthesized and sent ONLY to the target player, not broadcast to all.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Server sends VOICE_TEXT with audience and target_player fields for whisper segments
  AC2: Client _on_voice_text filters by audience — only plays TTS if target_player matches self
  AC3: Non-whisper (audience=all) VOICE_TEXT still plays for everyone (backwards compat)
  AC4: Server has a method to send targeted VOICE_TEXT to specific WebSocket connections
"""

import asyncio
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.narration_segment import Audience, NarrationSegment
from sidequest.server.protocol import MessageType


# ---------------------------------------------------------------------------
# AC1: Server sends VOICE_TEXT with audience and target_player for whispers
# ---------------------------------------------------------------------------


class TestServerWhisperVoiceText:
    """Server includes audience/target_player in VOICE_TEXT payloads."""

    @pytest.mark.asyncio
    async def test_broadcast_voice_text_includes_audience_all(self):
        """Broadcast VOICE_TEXT for public narration includes audience='all'."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        ws = AsyncMock()
        ws.closed = False
        server.clients = {"player-1": ws, "player-2": ws}

        await server.broadcast_voice_text(
            segments=[NarrationSegment(text="The sun rises.", audience=Audience.ALL)],
        )

        # Should have been called — check the payload includes audience
        assert ws.send_json.called
        call_args = ws.send_json.call_args[0][0]
        payload = call_args["payload"]
        assert payload["audience"] == "all"

    @pytest.mark.asyncio
    async def test_send_whisper_voice_text_includes_target_player(self):
        """Whisper VOICE_TEXT payload includes audience='player' and target_player."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        ws_target = AsyncMock()
        ws_target.closed = False
        ws_other = AsyncMock()
        ws_other.closed = False
        server.clients = {"player-1": ws_target, "player-2": ws_other}

        segment = NarrationSegment(
            text="You notice a hidden dagger.",
            audience=Audience.SPECIFIC_PLAYER,
            target_player="player-1",
        )
        await server.send_whisper_voice_text(segment)

        # Target player should receive the message
        assert ws_target.send_json.called
        call_payload = ws_target.send_json.call_args[0][0]["payload"]
        assert call_payload["audience"] == "player"
        assert call_payload["target_player"] == "player-1"

    @pytest.mark.asyncio
    async def test_whisper_voice_text_only_sent_to_target(self):
        """Whisper VOICE_TEXT is sent ONLY to the target player, not broadcast."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        ws_target = AsyncMock()
        ws_target.closed = False
        ws_other = AsyncMock()
        ws_other.closed = False
        server.clients = {"player-1": ws_target, "player-2": ws_other}

        segment = NarrationSegment(
            text="A secret meant only for you.",
            audience=Audience.SPECIFIC_PLAYER,
            target_player="player-1",
        )
        await server.send_whisper_voice_text(segment)

        # Only target gets it
        assert ws_target.send_json.called
        assert not ws_other.send_json.called

    @pytest.mark.asyncio
    async def test_whisper_voice_text_segments_field(self):
        """Whisper VOICE_TEXT payload contains segments list with text."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        ws = AsyncMock()
        ws.closed = False
        server.clients = {"player-1": ws}

        segment = NarrationSegment(
            text="You feel a presence behind you.",
            audience=Audience.SPECIFIC_PLAYER,
            target_player="player-1",
        )
        await server.send_whisper_voice_text(segment)

        call_payload = ws.send_json.call_args[0][0]["payload"]
        segments = call_payload["segments"]
        assert len(segments) == 1
        assert segments[0]["text"] == "You feel a presence behind you."


# ---------------------------------------------------------------------------
# AC2: Client _on_voice_text filters by audience — plays only for target
# ---------------------------------------------------------------------------


class TestClientWhisperFilter:
    """Client _on_voice_text checks audience/target_player before playing TTS."""

    def test_whisper_voice_text_plays_for_target_player(self):
        """VOICE_TEXT with audience=player plays TTS when target_player matches self."""
        from PySide6.QtWidgets import QApplication

        _qapp = QApplication.instance() or QApplication(sys.argv)

        from sidequest.client.app import SidequestClientApp

        window = SidequestClientApp()
        window._player_id = "player-1"
        mock_audio = AsyncMock()
        window._local_audio = mock_audio

        payload = {
            "segments": [{"text": "Only you hear this.", "preset_name": "narrator"}],
            "audience": "player",
            "target_player": "player-1",
        }
        window._on_voice_text(payload)

        # Should forward to local_audio
        mock_audio.handle_voice_text.assert_called_once()
        window.close()

    def test_whisper_voice_text_skipped_for_other_player(self):
        """VOICE_TEXT with audience=player is NOT played when target_player differs."""
        from PySide6.QtWidgets import QApplication

        _qapp = QApplication.instance() or QApplication(sys.argv)

        from sidequest.client.app import SidequestClientApp

        window = SidequestClientApp()
        window._player_id = "player-1"
        mock_audio = AsyncMock()
        window._local_audio = mock_audio

        payload = {
            "segments": [{"text": "A secret for someone else."}],
            "audience": "player",
            "target_player": "player-2",
        }
        window._on_voice_text(payload)

        # Should NOT forward to local_audio
        mock_audio.handle_voice_text.assert_not_called()
        window.close()

    def test_whisper_voice_text_skipped_for_specific_player_audience(self):
        """VOICE_TEXT with audience='specific_player' also filters correctly."""
        from PySide6.QtWidgets import QApplication

        _qapp = QApplication.instance() or QApplication(sys.argv)

        from sidequest.client.app import SidequestClientApp

        window = SidequestClientApp()
        window._player_id = "player-1"
        mock_audio = AsyncMock()
        window._local_audio = mock_audio

        payload = {
            "segments": [{"text": "Whispered to another."}],
            "audience": "specific_player",
            "target_player": "player-3",
        }
        window._on_voice_text(payload)

        mock_audio.handle_voice_text.assert_not_called()
        window.close()


# ---------------------------------------------------------------------------
# AC3: Non-whisper VOICE_TEXT still plays for everyone (backwards compat)
# ---------------------------------------------------------------------------


class TestVoiceTextBackwardsCompat:
    """VOICE_TEXT with audience=all or no audience plays for all clients."""

    def test_voice_text_audience_all_plays(self):
        """VOICE_TEXT with audience='all' plays TTS normally."""
        from PySide6.QtWidgets import QApplication

        _qapp = QApplication.instance() or QApplication(sys.argv)

        from sidequest.client.app import SidequestClientApp

        window = SidequestClientApp()
        window._player_id = "player-1"
        mock_audio = AsyncMock()
        window._local_audio = mock_audio

        payload = {
            "segments": [{"text": "The narrator speaks to all."}],
            "audience": "all",
        }
        window._on_voice_text(payload)

        mock_audio.handle_voice_text.assert_called_once()
        window.close()

    def test_voice_text_no_audience_field_plays(self):
        """VOICE_TEXT with no audience field defaults to playing (backwards compat)."""
        from PySide6.QtWidgets import QApplication

        _qapp = QApplication.instance() or QApplication(sys.argv)

        from sidequest.client.app import SidequestClientApp

        window = SidequestClientApp()
        window._player_id = "player-1"
        mock_audio = AsyncMock()
        window._local_audio = mock_audio

        payload = {
            "segments": [{"text": "Old-format message without audience."}],
        }
        window._on_voice_text(payload)

        # Should play — backwards compat with pre-whisper payloads
        mock_audio.handle_voice_text.assert_called_once()
        window.close()

    @pytest.mark.asyncio
    async def test_server_broadcast_voice_text_goes_to_all_clients(self):
        """broadcast_voice_text sends to all connected clients."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        ws1 = AsyncMock()
        ws1.closed = False
        ws2 = AsyncMock()
        ws2.closed = False
        server.clients = {"player-1": ws1, "player-2": ws2}

        await server.broadcast_voice_text(
            segments=[NarrationSegment(text="Everyone hears this.", audience=Audience.ALL)],
        )

        assert ws1.send_json.called
        assert ws2.send_json.called


# ---------------------------------------------------------------------------
# AC4: Server has targeted send for specific WebSocket connections
# ---------------------------------------------------------------------------


class TestServerTargetedSend:
    """Server can send VOICE_TEXT to a specific player's WebSocket."""

    @pytest.mark.asyncio
    async def test_send_voice_text_to_player_exists(self):
        """GameServer has a send_voice_text_to_player method."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        assert hasattr(server, "send_voice_text_to_player"), (
            "GameServer must have send_voice_text_to_player method"
        )

    @pytest.mark.asyncio
    async def test_send_voice_text_to_player_targets_correct_ws(self):
        """send_voice_text_to_player sends only to the named player's WebSocket."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        ws_target = AsyncMock()
        ws_target.closed = False
        ws_bystander = AsyncMock()
        ws_bystander.closed = False
        server.clients = {"player-1": ws_target, "player-2": ws_bystander}

        segment = NarrationSegment(
            text="A secret for your ears only.",
            audience=Audience.SPECIFIC_PLAYER,
            target_player="player-1",
        )
        await server.send_voice_text_to_player("player-1", segment)

        assert ws_target.send_json.called
        assert not ws_bystander.send_json.called

    @pytest.mark.asyncio
    async def test_send_voice_text_to_player_payload_format(self):
        """send_voice_text_to_player sends a properly formatted VOICE_TEXT message."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        ws = AsyncMock()
        ws.closed = False
        server.clients = {"player-1": ws}

        segment = NarrationSegment(
            text="The floor creaks behind you.",
            audience=Audience.SPECIFIC_PLAYER,
            target_player="player-1",
        )
        await server.send_voice_text_to_player("player-1", segment)

        msg = ws.send_json.call_args[0][0]
        assert msg["type"] == "VOICE_TEXT"
        assert msg["payload"]["audience"] == "player"
        assert msg["payload"]["target_player"] == "player-1"
        assert msg["payload"]["segments"][0]["text"] == "The floor creaks behind you."

    @pytest.mark.asyncio
    async def test_send_voice_text_to_absent_player_no_error(self):
        """send_voice_text_to_player does not raise if player is not connected."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        server.clients = {}

        segment = NarrationSegment(
            text="No one hears this.",
            audience=Audience.SPECIFIC_PLAYER,
            target_player="player-ghost",
        )
        # Should not raise
        await server.send_voice_text_to_player("player-ghost", segment)

    @pytest.mark.asyncio
    async def test_dispatch_segments_routes_whisper_to_target_only(self):
        """A higher-level dispatch method routes whisper segments to target only."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=MagicMock())
        ws1 = AsyncMock()
        ws1.closed = False
        ws2 = AsyncMock()
        ws2.closed = False
        server.clients = {"player-1": ws1, "player-2": ws2}

        segments = [
            NarrationSegment(text="The group enters the cave.", audience=Audience.ALL),
            NarrationSegment(
                text="You spot a trap.",
                audience=Audience.SPECIFIC_PLAYER,
                target_player="player-1",
            ),
        ]

        await server.dispatch_voice_segments(segments)

        # player-1 should get both (public + whisper)
        p1_calls = ws1.send_json.call_args_list
        assert len(p1_calls) >= 1  # At least the broadcast

        # player-2 should only get the public segment, NOT the whisper
        p2_payloads = [call[0][0]["payload"] for call in ws2.send_json.call_args_list]
        for p in p2_payloads:
            assert p.get("audience") != "player" or p.get("target_player") != "player-1", (
                "player-2 should not receive whisper targeted at player-1"
            )
