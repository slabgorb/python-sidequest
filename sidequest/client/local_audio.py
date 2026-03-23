"""Local audio client — TTS synthesis and playback via LocalVoiceAdapter."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


class LocalAudioClient:
    """Handles VOICE_TEXT and AUDIO_CUE messages for local audio playback."""

    def __init__(self, *, engine: Any, adapter: Any, router: Any) -> None:
        self._engine = engine
        self._adapter = adapter
        self._router = router
        self._mixer: Any = None
        self._audio_dir: Path | None = None
        self._current_mood: str | None = None
        self._tts_volume: float = 1.0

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

    def handle_audio_cue(self, payload: dict) -> None:
        """Handle AUDIO_CUE payload — crossfade music, play SFX via AudioMixer."""
        try:
            mood = payload.get("mood")
            music_track = payload.get("music_track")
            sfx_triggers = payload.get("sfx_triggers", [])

            # Music crossfade on mood change
            if mood is not None and mood != self._current_mood:
                if music_track and self._audio_dir:
                    path = self._audio_dir / music_track
                    if path.exists():
                        self._mixer.crossfade(channel="music", path=path, duration_ms=3000)
                        self._current_mood = mood
                    else:
                        log.warning("Audio file not found: %s", path)
                elif self._audio_dir:
                    log.warning("Mood change but no music_track provided")

            # SFX triggers
            for sfx_id in sfx_triggers:
                if not self._audio_dir:
                    continue
                path = self._audio_dir / f"{sfx_id}.wav"
                if path.exists():
                    self._mixer.play(channel="sfx", path=path, loop=False)
                else:
                    log.warning("Audio file not found: %s", path)
        except Exception as exc:
            log.warning("Audio cue handling failed: %s", exc)

    def set_tts_volume(self, volume: float) -> None:
        """Set the TTS narration volume (0.0 to 1.0)."""
        self._tts_volume = max(0.0, min(1.0, volume))
