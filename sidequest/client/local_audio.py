"""Local audio client — TTS synthesis and playback via LocalVoiceAdapter."""

from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)


class LocalAudioClient:
    """Handles VOICE_TEXT messages by synthesizing and playing TTS audio."""

    def __init__(self, *, engine: Any, adapter: Any, router: Any) -> None:
        self._engine = engine
        self._adapter = adapter
        self._router = router

    async def handle_voice_text(self, payload: dict) -> None:
        """Synthesize and play voice segments from a VOICE_TEXT payload."""
        if not self._adapter.is_connected:
            log.warning("TTS unavailable — skipping voice playback")
            return

        try:
            segments = payload.get("segments", [])

            # Synthesize all segments eagerly, then stream to adapter
            audio_segments = []
            for seg in segments:
                text = seg.get("text", "")
                if not text:
                    continue
                try:
                    pairs = self._router.route(text)
                    for chunk_text, preset in pairs:
                        audio = await self._engine.synthesize(chunk_text, preset)
                        audio_segments.append(audio)
                except Exception as exc:
                    log.warning("TTS synthesis failed for segment: %s", exc)

            if audio_segments:

                async def _gen():
                    for a in audio_segments:
                        yield a

                await self._adapter.stream_voice(_gen())
        except Exception as exc:
            log.warning("Voice playback failed: %s", exc)
