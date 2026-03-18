"""Fake SynthesisEngine for testing — produces deterministic audio without real TTS."""

from __future__ import annotations

import asyncio

from sidequest.voice.protocol import (
    AudioSegment,
    SynthesisMode,
    VoicePreset,
    SynthesisEngine,
)


class FakeEngine(SynthesisEngine):
    """In-memory synthesis engine that returns dummy audio data.

    Useful for testing streaming and routing without a real TTS backend.
    """

    def __init__(self, *, delay: float = 0.0) -> None:
        self._delay = delay
        self.call_count = 0
        self._warmed_up = False

    @property
    def name(self) -> str:
        return "fake"

    @property
    def supported_modes(self) -> list[SynthesisMode]:
        return [SynthesisMode.BATCH, SynthesisMode.STREAMING]

    async def synthesize(self, text: str, voice_preset: VoicePreset) -> AudioSegment:
        self.call_count += 1
        if self._delay > 0:
            await asyncio.sleep(self._delay)
        # Generate deterministic audio — 2 bytes per sample, mono, 22050 Hz
        # Duration proportional to text length (rough approximation)
        num_samples = max(len(text) * 100, 100)
        data = b"\x00\x01" * num_samples
        return AudioSegment(
            data=data,
            sample_rate=22050,
            channels=1,
            format="pcm_s16le",
        )

    async def warm_up(self) -> None:
        self._warmed_up = True

    async def shutdown(self) -> None:
        self._warmed_up = False
