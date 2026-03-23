"""AudioCoordinator — three-stream ducking policy for voice chat + TTS + music.

Sits above AudioMixer and LocalVoiceAdapter. Listens for TTS state changes
and PTT events, applies ducking policy to keep audio streams from competing.

Policy:
  TTS starts → duck music to 30%
  TTS ends → unduck music after 500ms release
  PTT held → pause TTS (don't duck music)
  PTT released → resume TTS
  WebRTC voice → no ducking (casual chat doesn't interrupt soundtrack)
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

log = logging.getLogger(__name__)


class AudioCoordinator:
    """Coordinates ducking between TTS, music, and voice chat streams."""

    def __init__(self, *, mixer: Any, adapter: Any) -> None:
        self._mixer = mixer
        self._adapter = adapter
        self._release_delay_ms = 500
        self._tts_paused_by_ptt = False
        self._unduck_task: asyncio.TimerHandle | None = None

    def on_tts_state_changed(self, new_state: str) -> None:
        """Handle TTS state transitions — duck/unduck music accordingly."""
        if new_state == "streaming":
            # Cancel any pending unduck
            if self._unduck_task is not None:
                self._unduck_task.cancel()
                self._unduck_task = None
            # Duck music immediately
            self._mixer._ducked = True
            self._mixer._apply_volumes()
            log.debug("TTS streaming — music ducked")

        elif new_state == "idle":
            # Schedule unduck after release delay
            try:
                loop = asyncio.get_event_loop()
                self._unduck_task = loop.call_later(
                    self._release_delay_ms / 1000.0,
                    self._unduck_music,
                )
            except RuntimeError:
                # No event loop — unduck immediately
                self._unduck_music()

    def _unduck_music(self) -> None:
        """Restore music volume after TTS ends."""
        self._mixer._ducked = False
        self._mixer._apply_volumes()
        self._unduck_task = None
        log.debug("TTS idle — music unducked")

    def on_ptt_down(self) -> None:
        """Push-to-talk key pressed — pause TTS if streaming."""
        if getattr(self._adapter, "tts_state", "idle") == "streaming":
            self._adapter.pause()
            self._tts_paused_by_ptt = True
            log.debug("PTT down — TTS paused")

    def on_ptt_up(self) -> None:
        """Push-to-talk key released — resume TTS if it was paused by PTT."""
        if self._tts_paused_by_ptt:
            self._adapter.resume()
            self._tts_paused_by_ptt = False
            log.debug("PTT up — TTS resumed")

    def on_voice_activity(self, active: bool) -> None:
        """WebRTC voice activity — no-op by design (E49 stub)."""
        pass
