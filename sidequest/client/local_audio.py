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
        self._coordinator: Any = None

    async def handle_voice_text(self, payload: dict) -> None:
        """Synthesize and play voice segments from a VOICE_TEXT payload."""
        if not self._adapter.is_connected:
            log.warning("TTS unavailable — skipping voice playback")
            return

        # Duck music while TTS is streaming
        if self._coordinator is not None:
            self._coordinator.on_tts_state_changed("streaming")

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
        finally:
            # Unduck music after TTS finishes (or fails)
            if self._coordinator is not None:
                self._coordinator.on_tts_state_changed("idle")

    def set_server_url(self, url: str) -> None:
        """Set the server base URL for fetching audio files over HTTP."""
        self._server_url = url.rstrip("/")

    def _resolve_audio_path(self, track: str) -> Path | None:
        """Resolve an audio track to a local path.

        If _audio_dir is set and the track exists locally, use it directly.
        Otherwise, if a server URL is set, fetch via HTTP to a temp file.
        """
        # Try local path first
        if self._audio_dir:
            local = self._audio_dir / track
            if local.exists():
                return local

        # Try fetching from server
        server_url = getattr(self, "_server_url", None)
        if server_url:
            import tempfile
            import urllib.request
            url = f"{server_url}/genre/{track}"
            try:
                suffix = Path(track).suffix or ".mp3"
                tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
                urllib.request.urlretrieve(url, tmp.name)
                return Path(tmp.name)
            except Exception as exc:
                log.warning("Failed to fetch audio from %s: %s", url, exc)

        return None

    def handle_audio_cue(self, payload: dict) -> None:
        """Handle AUDIO_CUE payload — crossfade music, play SFX via AudioMixer."""
        if self._mixer is None:
            log.error("[AUDIO_CUE] mixer is None — audio playback impossible")
            return
        try:
            mood = payload.get("mood")
            music_track = payload.get("music_track")
            sfx_triggers = payload.get("sfx_triggers", [])
            log.info("[AUDIO_CUE] mood=%s, track=%s, sfx=%s, current_mood=%s, mixer=%s",
                     mood, music_track, sfx_triggers, self._current_mood,
                     type(self._mixer).__name__)

            # Music crossfade on mood change
            if mood is not None and mood != self._current_mood:
                if music_track:
                    path = self._resolve_audio_path(music_track)
                    if path is not None:
                        log.info("[AUDIO_CUE] crossfading to %s", path)
                        self._mixer.crossfade(channel="music", path=path, duration_ms=3000)
                        self._current_mood = mood
                    else:
                        log.warning("[AUDIO_CUE] track not found: %s", music_track)
                else:
                    log.warning("[AUDIO_CUE] mood change but no music_track provided")

            # SFX triggers
            for sfx_id in sfx_triggers:
                path = self._resolve_audio_path(sfx_id)
                if path is not None:
                    self._mixer.play(channel="sfx", path=path, loop=False)
                else:
                    log.warning("[AUDIO_CUE] SFX not found: %s", sfx_id)
        except Exception as exc:
            log.warning("[AUDIO_CUE] handling failed: %s", exc, exc_info=True)

    def set_tts_volume(self, volume: float) -> None:
        """Set the TTS narration volume (0.0 to 1.0)."""
        self._tts_volume = max(0.0, min(1.0, volume))
        # Forward to the voice adapter so the pygame channel uses this volume
        if hasattr(self._adapter, "_tts_volume"):
            self._adapter._tts_volume = self._tts_volume
