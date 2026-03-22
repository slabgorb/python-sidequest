"""Tests for story 45-2: Wire LocalVoiceAdapter and TTS pipeline to client.

Client receives VOICE_TEXT messages, synthesizes via TTS engine,
and plays through LocalVoiceAdapter.stream_voice().
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.server.protocol import MessageType
from sidequest.voice.protocol import AudioSegment, VoicePreset


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_engine():
    """Mock SynthesisEngine that returns fake AudioSegments."""
    engine = AsyncMock()
    engine.synthesize.return_value = AudioSegment(
        data=b"\x00" * 1000,
        sample_rate=22050,
        channels=1,
        duration_ms=500,
    )
    return engine


@pytest.fixture
def mock_adapter():
    """Mock LocalVoiceAdapter."""
    adapter = AsyncMock()
    adapter.is_connected = True
    adapter.warm_up = AsyncMock()
    adapter.stream_voice = AsyncMock()
    return adapter


@pytest.fixture
def mock_router():
    """Mock VoiceRouter that maps preset names to VoicePresets."""
    router = MagicMock()
    narrator_preset = VoicePreset(name="narrator")
    router.route.return_value = [("The merchant greets you.", narrator_preset)]
    return router


# ---------------------------------------------------------------------------
# AC-0: VOICE_TEXT message type exists in protocol
# ---------------------------------------------------------------------------

class TestVoiceTextMessageType:
    """VOICE_TEXT must be a recognized message type."""

    def test_voice_text_in_message_type_enum(self):
        """MessageType enum includes VOICE_TEXT."""
        assert hasattr(MessageType, "VOICE_TEXT")
        assert MessageType.VOICE_TEXT.value == "VOICE_TEXT"


# ---------------------------------------------------------------------------
# AC-1: VOICE_TEXT triggers TTS playback
# ---------------------------------------------------------------------------

class TestVoiceTextTriggersPlayback:
    """handle_voice_text synthesizes and plays audio."""

    @pytest.mark.asyncio
    async def test_handle_voice_text_calls_synthesize(self, mock_engine, mock_adapter, mock_router):
        """handle_voice_text calls engine.synthesize for each segment."""
        from sidequest.client.local_audio import LocalAudioClient

        client = LocalAudioClient(
            engine=mock_engine,
            adapter=mock_adapter,
            router=mock_router,
        )

        payload = {
            "segments": [
                {"text": "The merchant greets you.", "preset_name": "narrator"},
            ]
        }

        await client.handle_voice_text(payload)

        mock_engine.synthesize.assert_called_once()
        args = mock_engine.synthesize.call_args
        assert "The merchant greets you." in str(args)

    @pytest.mark.asyncio
    async def test_handle_voice_text_calls_stream_voice(self, mock_engine, mock_adapter, mock_router):
        """handle_voice_text calls adapter.stream_voice with synthesized audio."""
        from sidequest.client.local_audio import LocalAudioClient

        client = LocalAudioClient(
            engine=mock_engine,
            adapter=mock_adapter,
            router=mock_router,
        )

        payload = {
            "segments": [
                {"text": "The merchant greets you.", "preset_name": "narrator"},
            ]
        }

        await client.handle_voice_text(payload)

        mock_adapter.stream_voice.assert_called_once()


# ---------------------------------------------------------------------------
# AC-2: VoiceRouter maps speaker names to presets
# ---------------------------------------------------------------------------

class TestVoiceRouterPresetMapping:
    """Unknown preset names fall back to narrator preset."""

    @pytest.mark.asyncio
    async def test_unknown_preset_falls_back_to_narrator(self, mock_engine, mock_adapter):
        """Unknown preset_name resolves to narrator preset via VoiceRouter."""
        from sidequest.client.local_audio import LocalAudioClient

        router = MagicMock()
        narrator_preset = VoicePreset(name="narrator")
        # VoiceRouter.route returns narrator preset for unknown speakers
        router.route.return_value = [("Hello traveler.", narrator_preset)]

        client = LocalAudioClient(
            engine=mock_engine,
            adapter=mock_adapter,
            router=router,
        )

        payload = {
            "segments": [
                {"text": "Hello traveler.", "preset_name": "unknown_npc"},
            ]
        }

        await client.handle_voice_text(payload)

        # Engine should be called with narrator preset (fallback)
        mock_engine.synthesize.assert_called_once()
        call_args = mock_engine.synthesize.call_args
        preset_arg = call_args[0][1] if len(call_args[0]) > 1 else call_args[1].get("voice_preset")
        assert preset_arg.name == "narrator"


# ---------------------------------------------------------------------------
# AC-3: Multiple segments play sequentially
# ---------------------------------------------------------------------------

class TestSequentialSegments:
    """Multiple segments synthesize and play in order."""

    @pytest.mark.asyncio
    async def test_multiple_segments_all_synthesized(self, mock_engine, mock_adapter, mock_router):
        """Each segment in the payload is synthesized."""
        from sidequest.client.local_audio import LocalAudioClient

        # Router returns different pairs for multi-segment
        narrator = VoicePreset(name="narrator")
        mock_router.route.side_effect = [
            [("Kael speaks.", narrator)],
            [("The Narrator responds.", narrator)],
        ]

        client = LocalAudioClient(
            engine=mock_engine,
            adapter=mock_adapter,
            router=mock_router,
        )

        payload = {
            "segments": [
                {"text": "Kael speaks.", "preset_name": "kael"},
                {"text": "The Narrator responds.", "preset_name": "narrator"},
            ]
        }

        await client.handle_voice_text(payload)

        assert mock_engine.synthesize.call_count == 2

    @pytest.mark.asyncio
    async def test_segments_play_in_order(self, mock_engine, mock_adapter, mock_router):
        """Segments are played in the order they appear in the payload."""
        from sidequest.client.local_audio import LocalAudioClient

        call_order = []
        narrator = VoicePreset(name="narrator")

        async def track_synthesize(text, preset):
            call_order.append(text)
            return AudioSegment(data=b"\x00" * 100, sample_rate=22050, channels=1, duration_ms=100)

        mock_engine.synthesize.side_effect = track_synthesize
        mock_router.route.side_effect = [
            [("First.", narrator)],
            [("Second.", narrator)],
        ]

        client = LocalAudioClient(
            engine=mock_engine,
            adapter=mock_adapter,
            router=mock_router,
        )

        payload = {
            "segments": [
                {"text": "First.", "preset_name": "narrator"},
                {"text": "Second.", "preset_name": "narrator"},
            ]
        }

        await client.handle_voice_text(payload)

        assert call_order == ["First.", "Second."]


# ---------------------------------------------------------------------------
# AC-4: Graceful degradation if not connected
# ---------------------------------------------------------------------------

class TestGracefulDegradation:
    """If LocalVoiceAdapter.is_connected is False, log and return."""

    @pytest.mark.asyncio
    async def test_not_connected_does_not_raise(self, mock_engine, mock_router):
        """handle_voice_text returns without raising when adapter not connected."""
        from sidequest.client.local_audio import LocalAudioClient

        adapter = AsyncMock()
        adapter.is_connected = False

        client = LocalAudioClient(
            engine=mock_engine,
            adapter=adapter,
            router=mock_router,
        )

        payload = {
            "segments": [
                {"text": "Hello.", "preset_name": "narrator"},
            ]
        }

        # Should not raise
        await client.handle_voice_text(payload)

    @pytest.mark.asyncio
    async def test_not_connected_skips_synthesis(self, mock_engine, mock_router):
        """When not connected, engine.synthesize is never called."""
        from sidequest.client.local_audio import LocalAudioClient

        adapter = AsyncMock()
        adapter.is_connected = False

        client = LocalAudioClient(
            engine=mock_engine,
            adapter=adapter,
            router=mock_router,
        )

        payload = {
            "segments": [
                {"text": "Hello.", "preset_name": "narrator"},
            ]
        }

        await client.handle_voice_text(payload)

        mock_engine.synthesize.assert_not_called()


# ---------------------------------------------------------------------------
# AC-5: Non-blocking — handle_voice_text is async
# ---------------------------------------------------------------------------

class TestNonBlocking:
    """handle_voice_text must be a coroutine."""

    def test_handle_voice_text_is_coroutine(self):
        """handle_voice_text is an async method."""
        from sidequest.client.local_audio import LocalAudioClient

        assert asyncio.iscoroutinefunction(LocalAudioClient.handle_voice_text)


# ---------------------------------------------------------------------------
# Client dispatch: IMAGE handler in app.py
# ---------------------------------------------------------------------------

class TestClientDispatch:
    """Client app.py dispatches VOICE_TEXT to local_audio handler."""

    def test_client_dispatch_includes_voice_text(self):
        """SidequestClientApp dispatch table includes VOICE_TEXT handler."""
        from sidequest.client.app import SidequestClientApp

        # Create app instance — check dispatch table at connect time
        app = SidequestClientApp.__new__(SidequestClientApp)
        # The dispatch table is built in _on_connect_requested
        # We verify the handler method exists
        assert hasattr(app, "_on_voice_text") or hasattr(SidequestClientApp, "_on_voice_text"), \
            "SidequestClientApp must have _on_voice_text handler"
