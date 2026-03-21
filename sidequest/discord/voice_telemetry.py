"""Voice pipeline telemetry — per-stage timing instrumentation.

Story 33-10: Tracks timing for each stage of the voice pipeline
(VAD, STT, classification, LLM, TTS) and logs structured entries
for debugging latency issues.
"""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from typing import Generator

logger = logging.getLogger(__name__)


class PipelineTimer:
    """Context-manager-based timer for individual pipeline stages.

    Usage::

        timer = PipelineTimer()
        with timer.stage("vad"):
            await detect_speech(audio)
        with timer.stage("stt"):
            await transcribe(audio)
        timer.log(user_id=12345, character="Thorin")
    """

    def __init__(self) -> None:
        self._stages: dict[str, float] = {}
        self._active_stage: str | None = None
        self._active_start: float | None = None
        self._pipeline_start: float | None = None
        self._pipeline_end: float | None = None

    @contextmanager
    def stage(self, name: str) -> Generator[None, None, None]:
        """Time a pipeline stage.

        Args:
            name: Stage name (e.g. "vad", "stt", "llm", "tts").
        """
        if self._pipeline_start is None:
            self._pipeline_start = time.monotonic()

        start = time.monotonic()
        try:
            yield
        finally:
            elapsed_ms = (time.monotonic() - start) * 1000
            self._stages[name] = elapsed_ms
            self._pipeline_end = time.monotonic()

    def record_stage(self, name: str, duration_ms: float) -> None:
        """Manually record a stage duration.

        Args:
            name: Stage name.
            duration_ms: Duration in milliseconds.
        """
        self._stages[name] = duration_ms

    @property
    def total_ms(self) -> float:
        """Total pipeline duration in milliseconds."""
        if self._pipeline_start is not None and self._pipeline_end is not None:
            return (self._pipeline_end - self._pipeline_start) * 1000
        return sum(self._stages.values())

    @property
    def stages(self) -> dict[str, float]:
        """Copy of all recorded stage timings."""
        return dict(self._stages)

    def log(
        self,
        *,
        user_id: int | None = None,
        character: str | None = None,
    ) -> dict[str, float | int | str | None]:
        """Log the pipeline timing as a structured log entry.

        Args:
            user_id: Discord user ID.
            character: Character name.

        Returns:
            The log data dict (useful for testing).
        """
        stage_data = {f"{name}_ms": round(ms, 1) for name, ms in self._stages.items()}
        total = round(self.total_ms, 1)

        log_data: dict[str, float | int | str | None] = {
            **stage_data,
            "total_ms": total,
            "user_id": user_id,
            "character": character,
        }

        logger.info("voice_pipeline", extra=log_data)
        return log_data


class VoicePipelineTelemetry:
    """Factory for per-utterance pipeline timers.

    Provides a clean interface for the voice pipeline to create
    timers per utterance and access summary statistics.

    Usage::

        telemetry = VoicePipelineTelemetry()
        timer = telemetry.start_utterance()
        with timer.stage("vad"):
            ...
        timer.log(user_id=123, character="Thorin")
    """

    def __init__(self) -> None:
        self._history: list[dict] = []

    def start_utterance(self) -> PipelineTimer:
        """Create a new PipelineTimer for a single utterance."""
        return PipelineTimer()

    def record(self, log_data: dict) -> None:
        """Record a completed timer's data for history tracking.

        Args:
            log_data: The dict returned by ``PipelineTimer.log()``.
        """
        self._history.append(log_data)

    @property
    def history(self) -> list[dict]:
        """List of all recorded pipeline timing entries."""
        return list(self._history)

    @property
    def utterance_count(self) -> int:
        """Number of utterances tracked."""
        return len(self._history)

    def average_total_ms(self) -> float | None:
        """Average total pipeline latency across all utterances."""
        if not self._history:
            return None
        totals = [h.get("total_ms", 0) for h in self._history]
        return sum(totals) / len(totals)
