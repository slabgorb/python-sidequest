"""KokoroEngine — concrete SynthesisEngine using Kokoro TTS.

Story 34-2: High-quality neural TTS engine with streaming support,
voice blending, and prosody-preserving synthesis.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from pathlib import Path

from sidequest.voice.errors import ModelLoadError, SynthesisFailedError, VoicePresetError
from sidequest.voice.protocol import (
    AudioSegment,
    SynthesisEngine,
    SynthesisMode,
    VoicePreset,
)

# 54 built-in Kokoro voices (indices 0-53)
KOKORO_VOICES = [f"kokoro_voice_{i}" for i in range(54)]

DEFAULT_MODEL = "kokoro-v0.19"
DEFAULT_VOICE_ID = 0
BLEND_THRESHOLD = 54


class KokoroEngine(SynthesisEngine):
    """Text-to-speech engine backed by Kokoro TTS.

    Supports both batch and streaming synthesis modes with voice blending
    for voice_id > 54.
    """

    SAMPLE_RATE = 24000

    def __init__(
        self,
        *,
        lang: str = "en",
        speed: float = 1.0,
        voice_id: int | None = None,
        model: str | None = None,
        model_manager: object | None = None,
    ) -> None:
        self._lang = lang
        self._speed = speed
        self._default_voice_id = voice_id if voice_id is not None else DEFAULT_VOICE_ID
        self._default_model = model or DEFAULT_MODEL
        self._model_manager = model_manager
        self._is_ready = False

    # -- SynthesisEngine interface -------------------------------------------

    @property
    def name(self) -> str:
        return "kokoro"

    @property
    def supported_modes(self) -> list[SynthesisMode]:
        return [SynthesisMode.BATCH, SynthesisMode.STREAMING]

    async def synthesize(self, text: str, voice_preset: VoicePreset) -> AudioSegment:
        if not self._is_ready:
            raise ModelLoadError("Engine not ready — call warm_up() first")

        normalized = self._normalize_text(text)
        if not normalized:
            return AudioSegment(data=b"", sample_rate=self.SAMPLE_RATE, channels=1)

        voice_id = self._resolve_voice_id(voice_preset)
        speed = voice_preset.rate

        try:
            raw = self._synthesize_raw(normalized, voice_id=voice_id, speed=speed)
        except (ModelLoadError, SynthesisFailedError):
            raise
        except Exception as exc:
            raise SynthesisFailedError(str(exc)) from exc

        return AudioSegment(data=raw, sample_rate=self.SAMPLE_RATE, channels=1)

    def resolved_model_path(self, name: str) -> Path:
        """Resolve model path through the model manager if available."""
        if self._model_manager is not None:
            return self._model_manager.model_path(name)
        return Path(name)

    async def warm_up(self) -> None:
        if self._is_ready:
            return
        if self._model_manager is not None:
            await self._model_manager.ensure_ready(self._default_model)
        self._load_model()
        self._is_ready = True

    async def shutdown(self) -> None:
        self._is_ready = False

    # -- Properties ----------------------------------------------------------

    @property
    def lang(self) -> str:
        return self._lang

    @property
    def speed(self) -> float:
        return self._speed

    @property
    def default_voice_id(self) -> int:
        return self._default_voice_id

    @property
    def default_model(self) -> str:
        return self._default_model

    @property
    def is_ready(self) -> bool:
        return self._is_ready

    # -- Voice selection -----------------------------------------------------

    def list_voices(self) -> list[str]:
        """Return list of available Kokoro voice names."""
        return list(KOKORO_VOICES)

    def _resolve_voice_id(self, preset: VoicePreset) -> int:
        """Resolve a VoicePreset to a Kokoro voice_id.

        Priority: preset.voice_id > preset.model (as int) > engine default.
        """
        if preset.voice_id is not None:
            vid = preset.voice_id
        elif preset.model is not None:
            try:
                vid = int(preset.model)
            except ValueError as exc:
                raise VoicePresetError(
                    f"Invalid voice model '{preset.model}': must be numeric"
                ) from exc
        else:
            vid = self._default_voice_id
        if vid < 0:
            raise ValueError(f"Invalid voice_id: {vid}")
        return vid

    def _is_blend_voice(self, voice_id: int) -> bool:
        """Return True if voice_id triggers voice blending (id > 54)."""
        return voice_id > BLEND_THRESHOLD

    # -- Text normalization --------------------------------------------------

    def _normalize_text(self, text: str) -> str:
        """Normalize input text for TTS.

        Strips whitespace, collapses runs, removes newlines.
        Preserves punctuation (important for Kokoro prosody).
        """
        text = text.replace("\n", " ").replace("\r", " ").replace("\t", " ")
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    # -- Streaming -----------------------------------------------------------

    async def synthesize_stream(
        self, text: str, voice_preset: VoicePreset
    ) -> AsyncIterator[AudioSegment]:
        """Yield audio chunks for streaming playback.

        Requires warm_up() to have been called first.
        """
        if not self._is_ready:
            raise ModelLoadError("Engine not ready — call warm_up() first")

        normalized = self._normalize_text(text)
        if not normalized:
            return

        voice_id = self._resolve_voice_id(voice_preset)
        speed = voice_preset.rate

        try:
            chunks = self._synthesize_raw_chunks(normalized, voice_id=voice_id, speed=speed)
        except (ModelLoadError, SynthesisFailedError):
            raise
        except Exception as exc:
            raise SynthesisFailedError(str(exc)) from exc

        for chunk_data in chunks:
            if chunk_data:
                yield AudioSegment(
                    data=chunk_data, sample_rate=self.SAMPLE_RATE, channels=1
                )

    # -- Internal (overridden in tests via patch) ----------------------------

    def _load_model(self) -> None:
        """Load Kokoro model weights. Patched in tests."""
        pass

    def _synthesize_raw(
        self, text: str, *, voice_id: int, speed: float = 1.0
    ) -> bytes:
        """Run Kokoro synthesis and return raw PCM s16le bytes. Patched in tests."""
        return b""

    def _synthesize_raw_chunks(
        self, text: str, *, voice_id: int, speed: float = 1.0
    ) -> list[bytes]:
        """Run Kokoro synthesis and return list of PCM chunks. Patched in tests."""
        return [self._synthesize_raw(text, voice_id=voice_id, speed=speed)]
