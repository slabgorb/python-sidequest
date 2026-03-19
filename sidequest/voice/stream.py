"""Async synthesis stream — concurrent streaming TTS with cancellation."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from sidequest.voice.protocol import AudioSegment, SynthesisEngine, VoicePreset
from sidequest.voice.segmenter import SentenceSegmenter


_LOOKAHEAD = 3  # max concurrent synthesis tasks


class SynthesisStream:
    """Streams synthesis results as an async iterator of (text, audio, preset) tuples.

    Launches concurrent synthesis tasks and yields results in input order.
    Supports cancellation to interrupt in-flight synthesis.
    """

    def __init__(self, engine: SynthesisEngine) -> None:
        self._engine = engine
        self._cancelled = False
        self._tasks: list[asyncio.Task[AudioSegment]] = []
        self._segmenter = SentenceSegmenter()

    async def warm_up(self) -> None:
        """Warm up the underlying synthesis engine."""
        await self._engine.warm_up()

    def cancel(self) -> None:
        """Cancel in-flight synthesis. Idempotent."""
        self._cancelled = True
        for task in self._tasks:
            if not task.done():
                task.cancel()

    async def synthesize(
        self, pairs: list[tuple[str, VoicePreset]]
    ) -> AsyncIterator[tuple[str, AudioSegment, VoicePreset]]:
        """Synthesize pairs concurrently, yielding (text, audio, preset) in order."""
        if not pairs:
            return

        self._cancelled = False
        self._tasks = []

        # Pre-launch up to _LOOKAHEAD tasks.
        next_launch = 0
        for i in range(min(_LOOKAHEAD, len(pairs))):
            text, preset = pairs[i]
            self._tasks.append(
                asyncio.create_task(self._engine.synthesize(text, preset))
            )
            next_launch = i + 1

        try:
            for i, (text, preset) in enumerate(pairs):
                if self._cancelled:
                    break
                try:
                    audio = await self._tasks[i]
                except asyncio.CancelledError:
                    break
                if self._cancelled:
                    break

                # Launch the next task before yielding so synthesis stays ahead.
                if next_launch < len(pairs):
                    t, p = pairs[next_launch]
                    self._tasks.append(
                        asyncio.create_task(self._engine.synthesize(t, p))
                    )
                    next_launch += 1

                yield text, audio, preset
        finally:
            for task in self._tasks:
                if not task.done():
                    task.cancel()
            self._tasks = []

    async def synthesize_text(
        self, text: str, preset: VoicePreset
    ) -> AsyncIterator[tuple[str, AudioSegment, VoicePreset]]:
        """Segment text into sentences, then synthesize each one.

        Composes SentenceSegmenter with the synthesis stream.
        """
        sentences = self._segmenter.segment(text)
        pairs = [(sentence, preset) for sentence in sentences]
        async for item in self.synthesize(pairs):
            yield item
