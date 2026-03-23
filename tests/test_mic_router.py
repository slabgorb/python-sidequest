"""Tests for MicRouter — local mic capture with push-to-talk.

Story 46-1: Local mic capture via sounddevice with push-to-talk key binding
RED phase — these tests define the MicRouter PTT state machine.

Acceptance criteria covered:
  AC1: PTT key press starts capture (InputStream opens, buffer clears)
  AC2: Audio chunks accumulate during hold
  AC3: PTT key release stops capture (InputStream stops, buffer returned)
  AC4: Auto-repeat key events filtered (only first press triggers)
  AC5: 30-second buffer cap (auto-stop + warning)
  AC6: PortAudioError handled gracefully (_available=False, no-op)
  AC7: PTT event hooks fire (on_ptt_start, on_ptt_end callbacks)
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch, PropertyMock
import struct

import pytest


# ---------------------------------------------------------------------------
# AC1: PTT key press starts capture
# ---------------------------------------------------------------------------


class TestPTTStartsCapture:
    """AC1: on_ptt_pressed() opens InputStream and clears buffer."""

    def test_import(self):
        from sidequest.client.mic_router import MicRouter  # noqa: F401

    def test_creates_with_defaults(self):
        from sidequest.client.mic_router import MicRouter

        with patch("sidequest.client.mic_router.sd"):
            router = MicRouter()
            assert router is not None

    def test_default_sample_rate(self):
        from sidequest.client.mic_router import MicRouter

        with patch("sidequest.client.mic_router.sd"):
            router = MicRouter()
            assert router.sample_rate == 48000

    def test_default_channels(self):
        from sidequest.client.mic_router import MicRouter

        with patch("sidequest.client.mic_router.sd"):
            router = MicRouter()
            assert router.channels == 1

    def test_default_dtype(self):
        from sidequest.client.mic_router import MicRouter

        with patch("sidequest.client.mic_router.sd"):
            router = MicRouter()
            assert router.dtype == "int16"

    def test_custom_sample_rate(self):
        from sidequest.client.mic_router import MicRouter

        with patch("sidequest.client.mic_router.sd"):
            router = MicRouter(sample_rate=16000)
            assert router.sample_rate == 16000

    def test_ptt_pressed_opens_stream(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()
            mock_sd.InputStream.assert_called_once()

    def test_ptt_pressed_uses_correct_params(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()
            call_kwargs = mock_sd.InputStream.call_args
            assert call_kwargs.kwargs.get("samplerate") == 48000 or call_kwargs[1].get("samplerate") == 48000
            assert call_kwargs.kwargs.get("channels") == 1 or call_kwargs[1].get("channels") == 1
            assert call_kwargs.kwargs.get("dtype") == "int16" or call_kwargs[1].get("dtype") == "int16"

    def test_ptt_pressed_starts_stream(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_stream = MagicMock()
        mock_sd.InputStream.return_value = mock_stream
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()
            mock_stream.start.assert_called_once()

    def test_ptt_pressed_clears_buffer(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            # Simulate prior buffer data
            router._buffer = bytearray(b"\x00\x01\x02")
            router.on_ptt_pressed()
            assert len(router._buffer) == 0

    def test_is_capturing_true_after_press(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()
            assert router.is_capturing is True

    def test_is_capturing_false_initially(self):
        from sidequest.client.mic_router import MicRouter

        with patch("sidequest.client.mic_router.sd"):
            router = MicRouter()
            assert router.is_capturing is False


# ---------------------------------------------------------------------------
# AC2: Audio chunks accumulate during hold
# ---------------------------------------------------------------------------


class TestAudioAccumulation:
    """AC2: sounddevice callback appends audio chunks to buffer."""

    def test_callback_appends_to_buffer(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()

            # Extract the callback passed to InputStream
            call_kwargs = mock_sd.InputStream.call_args
            callback = call_kwargs.kwargs.get("callback") or call_kwargs[1].get("callback")
            assert callback is not None, "InputStream must receive a callback"

            # Simulate audio data arriving
            fake_audio = MagicMock()
            fake_audio.tobytes.return_value = b"\x01\x02" * 480
            callback(fake_audio, None, None, None)

            assert len(router.get_audio_buffer()) > 0

    def test_multiple_chunks_accumulate(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()

            call_kwargs = mock_sd.InputStream.call_args
            callback = call_kwargs.kwargs.get("callback") or call_kwargs[1].get("callback")

            chunk = b"\x01\x02" * 480
            fake_audio = MagicMock()
            fake_audio.tobytes.return_value = chunk

            callback(fake_audio, None, None, None)
            callback(fake_audio, None, None, None)
            callback(fake_audio, None, None, None)

            assert len(router.get_audio_buffer()) == len(chunk) * 3

    def test_get_audio_buffer_returns_bytes(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            result = router.get_audio_buffer()
            assert isinstance(result, bytes)

    def test_buffer_empty_before_capture(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            assert len(router.get_audio_buffer()) == 0


# ---------------------------------------------------------------------------
# AC3: PTT key release stops capture
# ---------------------------------------------------------------------------


class TestPTTRelease:
    """AC3: on_ptt_released() stops InputStream, buffer is available."""

    def test_release_stops_stream(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_stream = MagicMock()
        mock_sd.InputStream.return_value = mock_stream
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()
            router.on_ptt_released()
            mock_stream.stop.assert_called_once()

    def test_release_closes_stream(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_stream = MagicMock()
        mock_sd.InputStream.return_value = mock_stream
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()
            router.on_ptt_released()
            mock_stream.close.assert_called_once()

    def test_is_capturing_false_after_release(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()
            router.on_ptt_released()
            assert router.is_capturing is False

    def test_buffer_preserved_after_release(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()

            # Inject data via callback
            call_kwargs = mock_sd.InputStream.call_args
            callback = call_kwargs.kwargs.get("callback") or call_kwargs[1].get("callback")
            fake_audio = MagicMock()
            fake_audio.tobytes.return_value = b"\xAB\xCD" * 100
            callback(fake_audio, None, None, None)

            router.on_ptt_released()
            assert len(router.get_audio_buffer()) == 200

    def test_release_without_press_is_noop(self):
        """Releasing without a prior press should not raise."""
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_released()  # Should not raise


# ---------------------------------------------------------------------------
# AC4: Auto-repeat key events filtered
# ---------------------------------------------------------------------------


class TestAutoRepeatFiltering:
    """AC4: Repeated on_ptt_pressed() calls while capturing are ignored."""

    def test_double_press_opens_stream_once(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()
            router.on_ptt_pressed()  # Auto-repeat
            router.on_ptt_pressed()  # Auto-repeat

            assert mock_sd.InputStream.call_count == 1

    def test_double_press_does_not_clear_buffer(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()

            # Inject data
            call_kwargs = mock_sd.InputStream.call_args
            callback = call_kwargs.kwargs.get("callback") or call_kwargs[1].get("callback")
            fake_audio = MagicMock()
            fake_audio.tobytes.return_value = b"\x01" * 100
            callback(fake_audio, None, None, None)

            # Second press should NOT clear buffer
            router.on_ptt_pressed()
            assert len(router.get_audio_buffer()) == 100


# ---------------------------------------------------------------------------
# AC5: 30-second buffer cap
# ---------------------------------------------------------------------------


class TestBufferCap:
    """AC5: 30-second cap auto-stops capture and logs warning."""

    def test_buffer_cap_default_30_seconds(self):
        from sidequest.client.mic_router import MicRouter

        with patch("sidequest.client.mic_router.sd"):
            router = MicRouter()
            assert router.max_capture_seconds == 30

    def test_buffer_cap_stops_capture(self):
        """When buffer exceeds 30s worth of audio, capture stops automatically."""
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_stream = MagicMock()
        mock_sd.InputStream.return_value = mock_stream
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()

            call_kwargs = mock_sd.InputStream.call_args
            callback = call_kwargs.kwargs.get("callback") or call_kwargs[1].get("callback")

            # 48000 samples/sec * 2 bytes/sample * 1 channel * 30 sec = 2,880,000 bytes
            max_bytes = 48000 * 2 * 1 * 30
            # Send chunks that exceed the cap
            chunk_size = 48000 * 2  # 1 second of audio
            fake_audio = MagicMock()
            fake_audio.tobytes.return_value = b"\x00" * chunk_size

            for _ in range(31):  # 31 seconds worth
                callback(fake_audio, None, None, None)

            # After exceeding 30s, capture should have stopped
            assert router.is_capturing is False

    def test_buffer_cap_logs_warning(self, caplog):
        """A warning should be logged when buffer cap is reached."""
        import logging
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_stream = MagicMock()
        mock_sd.InputStream.return_value = mock_stream
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()

            call_kwargs = mock_sd.InputStream.call_args
            callback = call_kwargs.kwargs.get("callback") or call_kwargs[1].get("callback")

            chunk_size = 48000 * 2  # 1 second
            fake_audio = MagicMock()
            fake_audio.tobytes.return_value = b"\x00" * chunk_size

            with caplog.at_level(logging.WARNING):
                for _ in range(31):
                    callback(fake_audio, None, None, None)

            assert any("30" in msg for msg in caplog.messages), (
                "Expected a warning about 30-second buffer cap"
            )

    def test_buffer_cap_invokes_on_ptt_end(self):
        """Buffer cap should fire the on_ptt_end hook."""
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_stream = MagicMock()
        mock_sd.InputStream.return_value = mock_stream
        hook = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_end = hook
            router.on_ptt_pressed()

            call_kwargs = mock_sd.InputStream.call_args
            callback = call_kwargs.kwargs.get("callback") or call_kwargs[1].get("callback")

            chunk_size = 48000 * 2
            fake_audio = MagicMock()
            fake_audio.tobytes.return_value = b"\x00" * chunk_size

            for _ in range(31):
                callback(fake_audio, None, None, None)

            hook.assert_called_once()

    def test_buffer_contains_only_30s_of_audio(self):
        """Buffer should contain at most 30 seconds of audio data."""
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_stream = MagicMock()
        mock_sd.InputStream.return_value = mock_stream
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()

            call_kwargs = mock_sd.InputStream.call_args
            callback = call_kwargs.kwargs.get("callback") or call_kwargs[1].get("callback")

            chunk_size = 48000 * 2  # 1 second
            fake_audio = MagicMock()
            fake_audio.tobytes.return_value = b"\x00" * chunk_size

            for _ in range(35):
                callback(fake_audio, None, None, None)

            max_bytes = 48000 * 2 * 1 * 30
            assert len(router.get_audio_buffer()) <= max_bytes


# ---------------------------------------------------------------------------
# AC6: PortAudioError handled gracefully
# ---------------------------------------------------------------------------


class TestPortAudioErrorHandling:
    """AC6: PortAudioError sets _available=False, PTT becomes no-op."""

    def test_port_audio_error_sets_unavailable(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_sd.PortAudioError = type("PortAudioError", (Exception,), {})
        mock_sd.InputStream.side_effect = mock_sd.PortAudioError("No device")
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()
            assert router.available is False

    def test_press_is_noop_when_unavailable(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_sd.PortAudioError = type("PortAudioError", (Exception,), {})
        mock_sd.InputStream.side_effect = mock_sd.PortAudioError("No device")
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_pressed()  # This triggers the error
            mock_sd.InputStream.reset_mock()

            router.on_ptt_pressed()  # Should be no-op now
            mock_sd.InputStream.assert_not_called()

    def test_port_audio_error_does_not_raise(self):
        """PortAudioError should be caught, not propagated."""
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_sd.PortAudioError = type("PortAudioError", (Exception,), {})
        mock_sd.InputStream.side_effect = mock_sd.PortAudioError("No device")
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            # Should not raise
            router.on_ptt_pressed()

    def test_available_true_by_default(self):
        from sidequest.client.mic_router import MicRouter

        with patch("sidequest.client.mic_router.sd"):
            router = MicRouter()
            assert router.available is True

    def test_port_audio_error_fires_error_callback(self):
        """An error callback should be invoked so the UI can display a warning."""
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_sd.PortAudioError = type("PortAudioError", (Exception,), {})
        mock_sd.InputStream.side_effect = mock_sd.PortAudioError("No device")
        error_cb = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter(on_error=error_cb)
            router.on_ptt_pressed()
            error_cb.assert_called_once()


# ---------------------------------------------------------------------------
# AC7: PTT event hooks fire
# ---------------------------------------------------------------------------


class TestPTTEventHooks:
    """AC7: on_ptt_start and on_ptt_end callbacks fire at correct times."""

    def test_on_ptt_start_fires_on_press(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        hook = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_start = hook
            router.on_ptt_pressed()
            hook.assert_called_once()

    def test_on_ptt_end_fires_on_release(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        hook = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_end = hook
            router.on_ptt_pressed()
            router.on_ptt_released()
            hook.assert_called_once()

    def test_hooks_default_to_none(self):
        from sidequest.client.mic_router import MicRouter

        with patch("sidequest.client.mic_router.sd"):
            router = MicRouter()
            assert router.on_ptt_start is None
            assert router.on_ptt_end is None

    def test_no_error_when_hooks_are_none(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            # Hooks are None — should not raise
            router.on_ptt_pressed()
            router.on_ptt_released()

    def test_on_ptt_start_not_fired_on_auto_repeat(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        hook = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_start = hook
            router.on_ptt_pressed()
            router.on_ptt_pressed()  # Auto-repeat
            router.on_ptt_pressed()  # Auto-repeat
            hook.assert_called_once()

    def test_on_ptt_end_not_fired_without_press(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        hook = MagicMock()
        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_end = hook
            router.on_ptt_released()  # No press before this
            hook.assert_not_called()


# ---------------------------------------------------------------------------
# Full PTT lifecycle
# ---------------------------------------------------------------------------


class TestPTTLifecycle:
    """Integration: full press → hold → release → re-press cycle."""

    def test_full_cycle(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_stream = MagicMock()
        mock_sd.InputStream.return_value = mock_stream
        start_hook = MagicMock()
        end_hook = MagicMock()

        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_start = start_hook
            router.on_ptt_end = end_hook

            # Press
            router.on_ptt_pressed()
            assert router.is_capturing is True
            start_hook.assert_called_once()

            # Simulate audio
            call_kwargs = mock_sd.InputStream.call_args
            callback = call_kwargs.kwargs.get("callback") or call_kwargs[1].get("callback")
            fake_audio = MagicMock()
            fake_audio.tobytes.return_value = b"\x42" * 960
            callback(fake_audio, None, None, None)

            # Release
            router.on_ptt_released()
            assert router.is_capturing is False
            end_hook.assert_called_once()
            assert len(router.get_audio_buffer()) == 960

    def test_second_press_after_release_starts_fresh(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        mock_stream = MagicMock()
        mock_sd.InputStream.return_value = mock_stream

        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()

            # First cycle
            router.on_ptt_pressed()
            call_kwargs = mock_sd.InputStream.call_args
            callback = call_kwargs.kwargs.get("callback") or call_kwargs[1].get("callback")
            fake_audio = MagicMock()
            fake_audio.tobytes.return_value = b"\xFF" * 500
            callback(fake_audio, None, None, None)
            router.on_ptt_released()
            assert len(router.get_audio_buffer()) == 500

            # Second cycle — buffer should be fresh
            router.on_ptt_pressed()
            assert len(router._buffer) == 0
            assert mock_sd.InputStream.call_count == 2

    def test_hooks_fire_each_cycle(self):
        from sidequest.client.mic_router import MicRouter

        mock_sd = MagicMock()
        start_hook = MagicMock()
        end_hook = MagicMock()

        with patch("sidequest.client.mic_router.sd", mock_sd):
            router = MicRouter()
            router.on_ptt_start = start_hook
            router.on_ptt_end = end_hook

            for _ in range(3):
                router.on_ptt_pressed()
                router.on_ptt_released()

            assert start_hook.call_count == 3
            assert end_hook.call_count == 3
