"""Tests for VoicePipelineTelemetry — per-stage timing instrumentation.

Story 33-10: Pipeline latency monitor

Acceptance criteria covered:
  - AC1: Each utterance produces structured log with per-stage timing
  - AC2: Covers all stages: VAD, STT, classification, LLM, TTS
  - AC3: Total end-to-end time computed
  - AC4: Log entries include user ID and character name
  - AC5: Negligible overhead (< 1ms per stage call)
"""

from __future__ import annotations

import time

import pytest

from sidequest.discord.voice_telemetry import PipelineTimer, VoicePipelineTelemetry


# ---------------------------------------------------------------------------
# AC1: Structured log with per-stage timing
# ---------------------------------------------------------------------------


class TestStructuredLog:
    """AC1: Each utterance produces a structured log entry."""

    def test_log_returns_dict_with_stage_timings(self):
        timer = PipelineTimer()
        timer.record_stage("vad", 120.5)
        timer.record_stage("stt", 2100.0)
        log_data = timer.log(user_id=111, character="Thorin")

        assert "vad_ms" in log_data
        assert "stt_ms" in log_data
        assert log_data["vad_ms"] == 120.5
        assert log_data["stt_ms"] == 2100.0

    def test_log_emitted_via_logger(self, caplog):
        import logging

        timer = PipelineTimer()
        timer.record_stage("vad", 50.0)
        with caplog.at_level(logging.INFO):
            timer.log(user_id=111, character="Thorin")
        assert any("voice_pipeline" in r.message for r in caplog.records)


# ---------------------------------------------------------------------------
# AC2: Covers all pipeline stages
# ---------------------------------------------------------------------------


class TestAllStages:
    """AC2: Timing covers VAD, STT, classification, LLM, TTS."""

    def test_all_five_stages(self):
        timer = PipelineTimer()
        for stage_name in ["vad", "stt", "classification", "llm", "tts"]:
            timer.record_stage(stage_name, 100.0)

        log_data = timer.log()
        for stage_name in ["vad", "stt", "classification", "llm", "tts"]:
            assert f"{stage_name}_ms" in log_data

    def test_context_manager_records_timing(self):
        timer = PipelineTimer()
        with timer.stage("vad"):
            time.sleep(0.01)
        with timer.stage("stt"):
            time.sleep(0.01)

        stages = timer.stages
        assert "vad" in stages
        assert "stt" in stages
        assert stages["vad"] >= 5  # At least 5ms (sleep 10ms, allow jitter)
        assert stages["stt"] >= 5


# ---------------------------------------------------------------------------
# AC3: Total end-to-end time
# ---------------------------------------------------------------------------


class TestTotalTime:
    """AC3: Total time computed from pipeline start to end."""

    def test_total_ms_from_stages(self):
        timer = PipelineTimer()
        timer.record_stage("vad", 100.0)
        timer.record_stage("stt", 200.0)
        timer.record_stage("llm", 300.0)
        # Without pipeline_start/end, total = sum of stages
        assert timer.total_ms == 600.0

    def test_total_ms_from_context_managers(self):
        timer = PipelineTimer()
        with timer.stage("vad"):
            time.sleep(0.01)
        with timer.stage("stt"):
            time.sleep(0.01)
        # Total should reflect wall-clock from first to last stage
        assert timer.total_ms >= 15  # At least 15ms for two 10ms sleeps

    def test_log_includes_total(self):
        timer = PipelineTimer()
        timer.record_stage("vad", 100.0)
        log_data = timer.log()
        assert "total_ms" in log_data
        assert log_data["total_ms"] == 100.0


# ---------------------------------------------------------------------------
# AC4: User ID and character name in log
# ---------------------------------------------------------------------------


class TestUserContext:
    """AC4: Log entries include user and character metadata."""

    def test_log_includes_user_id(self):
        timer = PipelineTimer()
        timer.record_stage("vad", 50.0)
        log_data = timer.log(user_id=12345)
        assert log_data["user_id"] == 12345

    def test_log_includes_character(self):
        timer = PipelineTimer()
        timer.record_stage("vad", 50.0)
        log_data = timer.log(character="Thorin")
        assert log_data["character"] == "Thorin"

    def test_log_includes_both(self):
        timer = PipelineTimer()
        timer.record_stage("vad", 50.0)
        log_data = timer.log(user_id=111, character="Elara")
        assert log_data["user_id"] == 111
        assert log_data["character"] == "Elara"


# ---------------------------------------------------------------------------
# AC5: Negligible overhead
# ---------------------------------------------------------------------------


class TestOverhead:
    """AC5: Timer overhead is negligible (< 1ms per stage)."""

    def test_timer_overhead_under_1ms(self):
        timer = PipelineTimer()
        start = time.monotonic()
        for i in range(100):
            with timer.stage(f"stage_{i}"):
                pass
        elapsed_ms = (time.monotonic() - start) * 1000
        # 100 stages should complete in well under 100ms (< 1ms each)
        assert elapsed_ms < 100, f"100 stages took {elapsed_ms:.1f}ms"


# ---------------------------------------------------------------------------
# VoicePipelineTelemetry (factory + history)
# ---------------------------------------------------------------------------


class TestTelemetryFactory:
    """VoicePipelineTelemetry manages timers and history."""

    def test_start_utterance_returns_timer(self):
        telemetry = VoicePipelineTelemetry()
        timer = telemetry.start_utterance()
        assert isinstance(timer, PipelineTimer)

    def test_record_stores_history(self):
        telemetry = VoicePipelineTelemetry()
        telemetry.record({"vad_ms": 50, "total_ms": 200})
        telemetry.record({"vad_ms": 60, "total_ms": 300})
        assert telemetry.utterance_count == 2

    def test_average_total_ms(self):
        telemetry = VoicePipelineTelemetry()
        telemetry.record({"total_ms": 200})
        telemetry.record({"total_ms": 400})
        assert telemetry.average_total_ms() == 300.0

    def test_average_total_empty(self):
        telemetry = VoicePipelineTelemetry()
        assert telemetry.average_total_ms() is None

    def test_history_is_copy(self):
        telemetry = VoicePipelineTelemetry()
        telemetry.record({"total_ms": 100})
        history = telemetry.history
        history.clear()
        assert telemetry.utterance_count == 1
