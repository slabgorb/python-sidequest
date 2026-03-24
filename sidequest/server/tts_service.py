"""Server-side TTS synthesis service wrapping Kokoro."""

from __future__ import annotations

import logging

log = logging.getLogger(__name__)


class TTSService:
    """Server-side TTS synthesis using Kokoro."""

    def __init__(self, enable: bool = True) -> None:
        self._enable = enable
        self._engine = None  # lazy init

    async def _init_engine(self) -> None:
        """Lazy-init the Kokoro TTS engine."""
        if self._engine is not None:
            return
        from sidequest.voice.kokoro import KokoroEngine
        self._engine = KokoroEngine()
        await self._engine.warm_up()

    async def synthesize(self, text: str, voice_preset: str = "") -> bytes:
        """Synthesize text to PCM audio bytes.

        Returns raw PCM float32 audio at 24kHz mono.
        Returns empty bytes if disabled, text is empty, or engine fails.
        """
        if not self._enable:
            return b""
        if not text or not text.strip():
            return b""
        try:
            await self._init_engine()
        except Exception as exc:
            log.warning("TTS engine init failed: %s", exc)
            return b""
        try:
            from sidequest.voice.protocol import VoicePreset
            if isinstance(voice_preset, str):
                voice_preset = VoicePreset(name=voice_preset) if voice_preset else VoicePreset(name="default")
            result = await self._engine.synthesize(text, voice_preset)
            if isinstance(result, bytes):
                return result
            # AudioSegment — extract raw data
            return getattr(result, "data", b"")
        except Exception as exc:
            log.warning("TTS synthesis failed: %s", exc)
            return b""
