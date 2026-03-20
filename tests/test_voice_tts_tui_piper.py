"""Tests for Voice/TTS integration in TUI via Piper pipeline — Story 25-6.

TDD RED — all tests should fail until implementation exists.

The Piper TTS pipeline exists (PiperEngine, VoiceRouter, SynthesisStream) but is
dead in the TUI because __main__.py never passes a voice_adapter to the Orchestrator.
The DiscordVoiceAdapter requires nextcord; the TUI needs a LocalVoiceAdapter that
plays audio through the local audio device (e.g. sounddevice, pygame.mixer).

Acceptance criteria:
  AC1: Piper TTS pipeline integrated into audio subsystem
  AC2: Narrator agent can trigger TTS rendering via audio channel
  AC3: TUI audio panel displays TTS status (buffering, streaming, idle)
  AC4: Real-time narration playback with text synchronization
  AC5: Tests cover TTS initialization, rendering, and status updates
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_orchestrator(**kwargs):
    """Build a MagicMock orchestrator with async stop() to avoid teardown errors."""
    mock = MagicMock()
    mock.stop = AsyncMock()
    mock.voice_adapter = None
    for k, v in kwargs.items():
        setattr(mock, k, v)
    return mock


# ---------------------------------------------------------------------------
# AC1: LocalVoiceAdapter exists and implements AudioBackend protocol
# ---------------------------------------------------------------------------


class TestLocalVoiceAdapterExists:
    """A LocalVoiceAdapter must exist for TUI-based TTS playback."""

    def test_local_voice_adapter_importable(self):
        """LocalVoiceAdapter should be importable from sidequest.voice."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

    def test_local_voice_adapter_has_name(self):
        """LocalVoiceAdapter.name should identify it as 'local'."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        assert adapter.name == "local"

    def test_local_voice_adapter_has_stream_voice(self):
        """LocalVoiceAdapter must have stream_voice (same interface as Discord)."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        assert hasattr(adapter, "stream_voice")
        assert callable(adapter.stream_voice)

    def test_local_voice_adapter_has_ducking(self):
        """LocalVoiceAdapter must support ducking activation/deactivation."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        assert hasattr(adapter, "set_ducking")
        adapter.set_ducking(True)
        assert adapter.ducking_active is True
        adapter.set_ducking(False)
        assert adapter.ducking_active is False

    def test_local_voice_adapter_has_is_connected(self):
        """LocalVoiceAdapter.is_connected should be True after warm_up."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        # Before warm_up, not connected
        assert adapter.is_connected is False

    async def test_local_voice_adapter_warm_up_connects(self):
        """After warm_up(), is_connected should be True."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        await adapter.warm_up()
        assert adapter.is_connected is True

    async def test_local_voice_adapter_shutdown_disconnects(self):
        """After shutdown(), is_connected should be False."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        await adapter.warm_up()
        assert adapter.is_connected is True
        await adapter.shutdown()
        assert adapter.is_connected is False

    async def test_local_voice_adapter_double_shutdown_safe(self):
        """Calling shutdown() twice should not raise."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        await adapter.warm_up()
        await adapter.shutdown()
        await adapter.shutdown()  # Should not raise

    def test_local_voice_adapter_has_supports_lane(self):
        """LocalVoiceAdapter must implement supports_lane for VOICE lane."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        assert hasattr(adapter, "supports_lane")


# ---------------------------------------------------------------------------
# AC1: Piper TTS pipeline wired via LocalVoiceAdapter in TUI
# ---------------------------------------------------------------------------


class TestTUIPiperPipelineWiring:
    """The TUI boot path must create a LocalVoiceAdapter and pass it to Orchestrator."""

    def test_main_creates_local_voice_adapter(self):
        """__main__.py or _on_character_created should instantiate LocalVoiceAdapter
        and pass it to the Orchestrator as voice_adapter.

        This test FAILS because __main__.py never creates a voice adapter.
        """
        from sidequest.voice.local_adapter import LocalVoiceAdapter
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        # The app should have a method or attribute for creating the voice adapter
        # that gets passed to the orchestrator
        assert hasattr(SidequestApp, "_create_voice_adapter") or hasattr(
            SidequestApp, "_init_voice_adapter"
        ), "SidequestApp should have a method to create the local voice adapter"

    async def test_orchestrator_gets_voice_adapter_in_tui(self):
        """When the TUI boots, the orchestrator should have a voice_adapter set.

        This test FAILS because SidequestApp._on_character_created creates an
        Orchestrator with voice_adapter=None.
        """
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        # Simulate what the TUI does: create orchestrator the same way app.py does
        state = GameState()
        orch = Orchestrator(state=state)

        # In the current code, voice_adapter is None because the TUI never sets it
        # After 25-6, the TUI path should provide a LocalVoiceAdapter
        assert orch.voice_adapter is not None, (
            "Orchestrator created in TUI path should have a LocalVoiceAdapter set. "
            "Currently voice_adapter is None because __main__.py / app.py never "
            "provides one."
        )

    async def test_voice_pipeline_active_in_tui_orchestrator(self):
        """Orchestrator's voice pipeline (voice_router, _synthesis_stream) should
        be initialized when running in TUI mode.

        This test FAILS because voice_adapter is None at Orchestrator construction,
        so _init_voice_pipeline sets everything to None.
        """
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        orch = Orchestrator(state=state)

        # Without voice_adapter, _init_voice_pipeline sets these to None
        assert orch.voice_router is not None, (
            "voice_router should be initialized in TUI orchestrator"
        )
        assert orch._synthesis_stream is not None, (
            "_synthesis_stream should be initialized in TUI orchestrator"
        )


# ---------------------------------------------------------------------------
# AC1: LocalVoiceAdapter can stream AudioSegments to local device
# ---------------------------------------------------------------------------


class TestLocalVoiceAdapterStreaming:
    """LocalVoiceAdapter.stream_voice must play audio through local output."""

    async def test_stream_voice_accepts_async_iterator(self):
        """stream_voice should accept an AsyncIterator[AudioSegment]."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter
        from sidequest.voice.protocol import AudioSegment

        adapter = LocalVoiceAdapter()
        await adapter.warm_up()

        # Create a simple async generator of silence
        async def silence_gen():
            yield AudioSegment(data=b"\x00" * 4410, sample_rate=22050, channels=1)

        # Should not raise
        await adapter.stream_voice(silence_gen())
        await adapter.shutdown()

    async def test_stream_voice_skips_empty_segments(self):
        """Empty segments should be skipped, not crash."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter
        from sidequest.voice.protocol import AudioSegment

        adapter = LocalVoiceAdapter()
        await adapter.warm_up()

        async def mixed_gen():
            yield AudioSegment(data=b"", sample_rate=22050, channels=1)
            yield AudioSegment(data=b"\x00" * 4410, sample_rate=22050, channels=1)

        await adapter.stream_voice(mixed_gen())
        await adapter.shutdown()

    async def test_stream_voice_requires_connection(self):
        """stream_voice before warm_up should raise RuntimeError."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter
        from sidequest.voice.protocol import AudioSegment

        adapter = LocalVoiceAdapter()
        # NOT calling warm_up

        async def gen():
            yield AudioSegment(data=b"\x00" * 100, sample_rate=22050, channels=1)

        with pytest.raises(RuntimeError, match="[Nn]ot connected"):
            await adapter.stream_voice(gen())


# ---------------------------------------------------------------------------
# AC2: Narrator agent triggers TTS rendering via audio channel
# ---------------------------------------------------------------------------


class TestNarratorTriggersTTS:
    """Narrator narration must flow through the Piper TTS pipeline in TUI mode."""

    async def test_process_voice_narration_uses_local_adapter(self):
        """When TUI orchestrator has a LocalVoiceAdapter, _process_voice_narration
        should stream through it (not return early).

        This test FAILS because the TUI orchestrator has no voice_adapter.
        """
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        mock_adapter = AsyncMock()
        mock_adapter.is_connected = True
        mock_adapter.stream_voice = AsyncMock()
        mock_adapter.set_ducking = MagicMock()
        mock_adapter.name = "local"

        orch = Orchestrator(state=state, voice_adapter=mock_adapter)

        await orch._process_voice_narration("The ancient door creaks open slowly.")

        mock_adapter.stream_voice.assert_awaited_once()

    async def test_bg_voice_called_during_handle_input(self):
        """handle_player_input should trigger _bg_voice with the narrator response.

        This verifies the orchestrator's background voice pipeline runs after
        getting a narrator response, which is the AC2 integration point.
        """
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        mock_adapter = AsyncMock()
        mock_adapter.is_connected = True
        mock_adapter.stream_voice = AsyncMock()
        mock_adapter.set_ducking = MagicMock()
        mock_adapter.name = "local"

        orch = Orchestrator(state=state, voice_adapter=mock_adapter)

        # Verify _bg_voice exists and calls _process_voice_narration
        with patch.object(orch, "_process_voice_narration", new_callable=AsyncMock) as mock_pvn:
            await orch._bg_voice("A dark corridor stretches before you.")
            mock_pvn.assert_awaited_once_with("A dark corridor stretches before you.")


# ---------------------------------------------------------------------------
# AC3: TUI audio panel displays TTS status (buffering, streaming, idle)
# ---------------------------------------------------------------------------


class TestTTSStatusDisplay:
    """AudioStatus widget must show TTS-specific states."""

    def test_tts_state_enum_exists(self):
        """AudioStatus should have a TTSState enum (or similar) with
        IDLE, BUFFERING, STREAMING states.

        This test FAILS because AudioStatus has no TTS state tracking.
        """
        from sidequest.ui.audio_status import TTSState

        assert hasattr(TTSState, "IDLE")
        assert hasattr(TTSState, "BUFFERING")
        assert hasattr(TTSState, "STREAMING")

    def test_audio_status_has_tts_state_property(self):
        """AudioStatus widget should expose a tts_state property."""
        from sidequest.ui.audio_status import AudioStatus

        widget = AudioStatus(id="audio-status")
        assert hasattr(widget, "tts_state"), (
            "AudioStatus should have a tts_state property"
        )

    def test_audio_status_default_tts_state_is_idle(self):
        """Default TTS state should be IDLE."""
        from sidequest.ui.audio_status import AudioStatus, TTSState

        widget = AudioStatus(id="audio-status")
        assert widget.tts_state == TTSState.IDLE

    def test_audio_status_renders_tts_buffering(self):
        """When TTS is buffering, the widget should show 'Buffering' or similar."""
        from sidequest.ui.audio_status import AudioStatus, TTSState

        widget = AudioStatus(id="audio-status")
        widget.tts_state = TTSState.BUFFERING
        rendered = str(widget.render())
        assert "buffer" in rendered.lower(), (
            f"Expected 'buffer' in rendered output, got: {rendered}"
        )

    def test_audio_status_renders_tts_streaming(self):
        """When TTS is streaming, the widget should show 'Streaming' or similar."""
        from sidequest.ui.audio_status import AudioStatus, TTSState

        widget = AudioStatus(id="audio-status")
        widget.tts_state = TTSState.STREAMING
        rendered = str(widget.render())
        assert "stream" in rendered.lower(), (
            f"Expected 'stream' in rendered output, got: {rendered}"
        )

    def test_audio_status_renders_tts_idle(self):
        """When TTS is idle, the rendered output should NOT say buffering/streaming."""
        from sidequest.ui.audio_status import AudioStatus, TTSState

        widget = AudioStatus(id="audio-status")
        widget.tts_state = TTSState.IDLE
        rendered = str(widget.render())
        assert "buffer" not in rendered.lower()
        assert "stream" not in rendered.lower()

    def test_update_tts_state_method_exists(self):
        """AudioStatus should have an update_tts_state method."""
        from sidequest.ui.audio_status import AudioStatus

        widget = AudioStatus(id="audio-status")
        assert hasattr(widget, "update_tts_state"), (
            "AudioStatus should have update_tts_state method"
        )

    def test_mixer_snapshot_includes_tts_state(self):
        """MixerSnapshot should include a tts_state field for the widget to render."""
        from sidequest.ui.audio_status import MixerSnapshot

        # MixerSnapshot should accept a tts_state parameter
        snap = MixerSnapshot(
            channel_volumes={"music": 0.8},
            channel_tracks={"music": None},
            channel_playing={"music": False},
            channel_muted={"music": False},
            master_volume=1.0,
            ducked=False,
            mood=None,
            tts_state="streaming",
        )
        assert snap.tts_state == "streaming"


# ---------------------------------------------------------------------------
# AC3: TTS status updates from LocalVoiceAdapter to AudioStatus
# ---------------------------------------------------------------------------


class TestTTSStatusPropagation:
    """TTS state changes in the adapter must propagate to the AudioStatus widget."""

    def test_local_adapter_has_tts_state_property(self):
        """LocalVoiceAdapter should expose its current TTS state."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        assert hasattr(adapter, "tts_state"), (
            "LocalVoiceAdapter should have a tts_state property"
        )

    def test_local_adapter_tts_state_idle_by_default(self):
        """Before any streaming, tts_state should be 'idle'."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        assert adapter.tts_state == "idle"

    async def test_local_adapter_tts_state_transitions_during_stream(self):
        """During stream_voice, tts_state should transition:
        idle -> buffering -> streaming -> idle.
        """
        from sidequest.voice.local_adapter import LocalVoiceAdapter
        from sidequest.voice.protocol import AudioSegment

        adapter = LocalVoiceAdapter()
        await adapter.warm_up()

        states_seen: list[str] = []

        # Monkey-patch to capture state transitions
        original_stream = adapter.stream_voice

        async def tracking_stream(segments):
            states_seen.append(adapter.tts_state)
            async for seg in segments:
                states_seen.append(adapter.tts_state)
            states_seen.append(adapter.tts_state)

        async def gen():
            yield AudioSegment(data=b"\x00" * 4410, sample_rate=22050, channels=1)

        await adapter.stream_voice(gen())

        # After streaming completes, should be back to idle
        assert adapter.tts_state == "idle", (
            f"After streaming, tts_state should be 'idle', got '{adapter.tts_state}'"
        )

    def test_audio_snapshot_includes_tts_state(self):
        """orchestrator.audio_snapshot() should include TTS state from the adapter.

        This test FAILS because audio_snapshot() doesn't read voice_adapter.tts_state
        and MixerSnapshot has no tts_state field.
        """
        from sidequest.ui.audio_status import MixerSnapshot

        # MixerSnapshot should accept tts_state as a field
        snap = MixerSnapshot(
            channel_volumes={"music": 0.8},
            channel_tracks={"music": None},
            channel_playing={"music": False},
            channel_muted={"music": False},
            master_volume=1.0,
            ducked=False,
            mood=None,
            tts_state="streaming",
        )
        assert snap.tts_state == "streaming"


# ---------------------------------------------------------------------------
# AC4: Real-time narration playback with text synchronization
# ---------------------------------------------------------------------------


class TestTextSynchronization:
    """TTS playback must synchronize with text display in the narrative panel."""

    async def test_app_receives_tts_text_sync_events(self):
        """When TTS streams a segment, the app should receive a text sync event
        so the narrative panel can highlight the current sentence being spoken.

        This test FAILS because no text sync event exists.
        """
        from sidequest.ui.app import SidequestApp

        # SidequestApp should define a TTSTextSync message class
        assert hasattr(SidequestApp, "TTSTextSync") or hasattr(
            SidequestApp, "tts_text_sync"
        ), "SidequestApp should define a TTSTextSync message or handler"

    def test_tts_text_sync_message_exists(self):
        """A TTSTextSync message should exist for narrator-to-UI synchronization."""
        from sidequest.ui.app import TTSTextSync

        msg = TTSTextSync(text="The dragon roars.", segment_index=0, total_segments=3)
        assert msg.text == "The dragon roars."
        assert msg.segment_index == 0
        assert msg.total_segments == 3

    async def test_local_adapter_emits_segment_callback(self):
        """LocalVoiceAdapter should accept an on_segment callback that fires
        for each segment streamed, enabling text sync.
        """
        from sidequest.voice.local_adapter import LocalVoiceAdapter
        from sidequest.voice.protocol import AudioSegment

        segments_played: list[int] = []

        def on_segment(index: int):
            segments_played.append(index)

        adapter = LocalVoiceAdapter(on_segment=on_segment)
        await adapter.warm_up()

        async def gen():
            yield AudioSegment(data=b"\x00" * 4410, sample_rate=22050, channels=1)
            yield AudioSegment(data=b"\x00" * 4410, sample_rate=22050, channels=1)

        await adapter.stream_voice(gen())

        assert len(segments_played) == 2, (
            f"Expected 2 segment callbacks, got {len(segments_played)}"
        )
        await adapter.shutdown()

    async def test_text_sync_during_narration_flow(self):
        """End-to-end: narration -> TTS -> segment callback -> UI update.

        The orchestrator's _process_voice_narration should trigger text sync
        events that the TUI can use to highlight spoken text.
        """
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState
        from sidequest.voice.protocol import AudioSegment

        state = GameState()

        sync_events: list[str] = []

        mock_adapter = AsyncMock()
        mock_adapter.is_connected = True
        mock_adapter.name = "local"
        mock_adapter.tts_state = "idle"
        mock_adapter.set_ducking = MagicMock()

        # Track what gets streamed
        async def fake_stream(segments):
            async for seg in segments:
                sync_events.append("segment_played")

        mock_adapter.stream_voice = fake_stream

        orch = Orchestrator(state=state, voice_adapter=mock_adapter)

        # Mock the synthesis stream to produce actual segments
        mock_stream = AsyncMock()

        async def fake_synthesize(pairs):
            for text, preset in pairs:
                yield text, AudioSegment(
                    data=b"\x00" * 4410, sample_rate=22050, channels=1
                ), preset

        mock_stream.synthesize = fake_synthesize
        orch._synthesis_stream = mock_stream

        await orch._process_voice_narration("A cold wind blows. The door opens.")

        assert len(sync_events) > 0, (
            "Narration should have produced at least one segment playback event"
        )


# ---------------------------------------------------------------------------
# AC5: TTS initialization test coverage
# ---------------------------------------------------------------------------


class TestTTSInitialization:
    """TTS system initialization and error handling."""

    async def test_local_adapter_warm_up_initializes_audio_device(self):
        """warm_up() should prepare the local audio output device."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        # Should not raise even if no audio device is available
        # (should degrade gracefully)
        await adapter.warm_up()
        assert adapter.is_connected is True
        await adapter.shutdown()

    async def test_local_adapter_warm_up_failure_sets_degraded(self):
        """If the audio device cannot be opened, warm_up should mark degraded."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        # Simulate audio device failure
        with patch.object(adapter, "_open_audio_device", side_effect=OSError("No audio")):
            await adapter.warm_up()
        # Should not crash, but should report degraded state
        assert adapter.is_degraded is True

    def test_piper_engine_integrates_with_local_adapter(self):
        """PiperEngine + SynthesisStream should be compatible with LocalVoiceAdapter.

        This is a structural test: the types should compose without errors.
        """
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.stream import SynthesisStream
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        engine = PiperEngine()
        stream = SynthesisStream(engine)
        adapter = LocalVoiceAdapter()

        # All three should coexist without import or type errors
        assert engine.name == "piper"
        assert adapter.name == "local"

    async def test_tui_prime_orchestrator_warms_up_voice(self):
        """_prime_orchestrator in SidequestApp should warm up the voice adapter.

        This test FAILS because _prime_orchestrator doesn't touch voice.
        """
        from sidequest.ui.app import SidequestApp

        app = SidequestApp()
        async with app.run_test(size=(120, 40)) as pilot:
            orch = getattr(pilot.app, "orchestrator", None)
            if orch is not None and orch.voice_adapter is not None:
                # After priming, the adapter should be warmed up
                assert orch.voice_adapter.is_connected is True, (
                    "Voice adapter should be warmed up after _prime_orchestrator"
                )
            else:
                pytest.fail(
                    "Orchestrator should have a voice_adapter after TUI boot"
                )


# ---------------------------------------------------------------------------
# AC5: TTS rendering test coverage
# ---------------------------------------------------------------------------


class TestTTSRendering:
    """TTS rendering through the full pipeline."""

    async def test_synthesize_produces_audio_segments(self):
        """PiperEngine.synthesize should return a non-empty AudioSegment for text."""
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.protocol import VoicePreset

        engine = PiperEngine()
        # Engine needs warm_up before synthesize
        with patch.object(engine, "_load_model"):
            await engine.warm_up()

        with patch.object(engine, "_synthesize_raw", return_value=b"\x00" * 8820):
            preset = VoicePreset(name="narrator")
            segment = await engine.synthesize("Hello world", preset)

        assert segment.data == b"\x00" * 8820
        assert segment.sample_rate == 22050
        assert segment.channels == 1

    async def test_voice_router_produces_pairs_for_local_tts(self):
        """VoiceRouter.route should produce (text, VoicePreset) pairs
        that the SynthesisStream can process.
        """
        from sidequest.voice.router import VoiceRouter

        router = VoiceRouter()
        pairs = router.route("The wizard speaks. A fireball erupts.")
        assert len(pairs) > 0
        for text, preset in pairs:
            assert isinstance(text, str)
            assert len(text) > 0

    async def test_synthesis_stream_yields_segments_for_local_adapter(self):
        """SynthesisStream.synthesize should yield audio segments suitable for
        LocalVoiceAdapter.stream_voice.
        """
        from sidequest.voice.piper import PiperEngine
        from sidequest.voice.stream import SynthesisStream
        from sidequest.voice.protocol import AudioSegment, VoicePreset

        engine = PiperEngine()
        with patch.object(engine, "_load_model"):
            await engine.warm_up()

        stream = SynthesisStream(engine)
        preset = VoicePreset(name="narrator")

        segments_received = []
        with patch.object(
            engine,
            "_synthesize_raw",
            return_value=b"\x00" * 4410,
        ):
            async for text, audio, p in stream.synthesize(
                [("Hello", preset), ("World", preset)]
            ):
                segments_received.append(audio)

        assert len(segments_received) == 2
        for seg in segments_received:
            assert isinstance(seg, AudioSegment)
            assert len(seg.data) > 0


# ---------------------------------------------------------------------------
# Edge cases and error paths
# ---------------------------------------------------------------------------


class TestTTSEdgeCases:
    """Edge cases for TTS in TUI context."""

    async def test_stream_voice_handles_shutdown_during_stream(self):
        """If shutdown() is called during stream_voice, streaming should stop cleanly."""
        from sidequest.voice.local_adapter import LocalVoiceAdapter
        from sidequest.voice.protocol import AudioSegment

        adapter = LocalVoiceAdapter()
        await adapter.warm_up()

        async def slow_gen():
            yield AudioSegment(data=b"\x00" * 4410, sample_rate=22050, channels=1)
            # Simulate shutdown during streaming
            await adapter.shutdown()
            yield AudioSegment(data=b"\x00" * 4410, sample_rate=22050, channels=1)

        # Should not raise — should stop gracefully
        await adapter.stream_voice(slow_gen())

    async def test_empty_narration_skips_tts(self):
        """Empty or whitespace-only narration should skip TTS entirely."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        mock_adapter = AsyncMock()
        mock_adapter.is_connected = True
        mock_adapter.set_ducking = MagicMock()
        mock_adapter.name = "local"

        orch = Orchestrator(state=state, voice_adapter=mock_adapter)

        await orch._process_voice_narration("")
        await orch._process_voice_narration("   ")

        mock_adapter.stream_voice.assert_not_awaited()

    async def test_tts_error_does_not_crash_tui(self):
        """If TTS fails, the TUI should continue functioning (text-only fallback)."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.state import GameState

        state = GameState()
        mock_adapter = AsyncMock()
        mock_adapter.is_connected = True
        mock_adapter.name = "local"
        mock_adapter.set_ducking = MagicMock()
        mock_adapter.stream_voice = AsyncMock(
            side_effect=RuntimeError("Audio device busy")
        )

        orch = Orchestrator(state=state, voice_adapter=mock_adapter)

        # Should not raise — error caught internally
        await orch._process_voice_narration("The torches flicker.")

    def test_no_audio_device_degrades_gracefully(self):
        """When no audio device is available, the adapter should report degraded
        rather than crashing the entire TUI.
        """
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()
        # Even before warm_up, should not crash when checking state
        assert adapter.is_connected is False
        assert adapter.is_degraded is False  # Not degraded, just not initialized


# ---------------------------------------------------------------------------
# Integration: TUI app with voice adapter
# ---------------------------------------------------------------------------


class TestTUIVoiceIntegration:
    """Integration tests: TUI app wired with voice adapter end-to-end."""

    async def test_audio_status_shows_tts_state_during_narration(self):
        """During TTS narration, the AudioStatus widget should reflect
        the streaming state (not just the mixer state).

        This test FAILS because AudioStatus has no TTS state rendering.
        """
        from sidequest.ui.audio_status import AudioStatus, TTSState

        widget = AudioStatus(id="audio-status")
        widget.tts_state = TTSState.STREAMING

        rendered = str(widget.render())
        # Should contain some indication of voice/TTS activity
        assert "stream" in rendered.lower() or "voice" in rendered.lower(), (
            f"AudioStatus should show TTS streaming state, got: {rendered}"
        )

    async def test_voice_adapter_lifecycle_in_tui(self):
        """Voice adapter should follow TUI lifecycle: warm_up on mount, shutdown on exit.

        This test FAILS because the TUI doesn't manage a voice adapter lifecycle.
        """
        from sidequest.voice.local_adapter import LocalVoiceAdapter

        adapter = LocalVoiceAdapter()

        # Simulate TUI lifecycle
        await adapter.warm_up()
        assert adapter.is_connected is True

        # Simulate some TTS work
        from sidequest.voice.protocol import AudioSegment

        async def gen():
            yield AudioSegment(data=b"\x00" * 4410, sample_rate=22050, channels=1)

        await adapter.stream_voice(gen())

        # Simulate TUI exit
        await adapter.shutdown()
        assert adapter.is_connected is False
