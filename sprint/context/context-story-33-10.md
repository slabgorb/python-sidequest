---
parent: context-epic-33.md
workflow: trivial
---

# Story 33-10: Pipeline latency monitor — per-stage timing log for VAD/STT/LLM/TTS debugging

## Business Context

When Sunday's session feels laggy, we need to know exactly which stage is slow. Was it VAD taking too long to detect silence? Whisper being slow? The LLM thinking? TTS synthesis? A per-stage timing log answers this instantly.

## Technical Guardrails

### Key files to create

| File | Role |
|------|------|
| `sidequest/discord/voice_telemetry.py` | Per-stage timing instrumentation for the voice pipeline |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/game/pacing_telemetry.py` | Existing pacing telemetry in the orchestrator — reference pattern for timing instrumentation. Follow the same approach. |

### Patterns to follow

- **Structured logging.** Use Python's `logging` module with structured fields: `logger.info("voice_pipeline", extra={"vad_ms": 1200, "stt_ms": 2100, "llm_ms": 4300, "tts_ms": 1800, "total_ms": 9400, "user_id": 12345, "character": "Thorin"})`.
- **Timer context manager.** Create a simple `PipelineTimer` that records start/end for each stage.
- **Minimal overhead.** Just `time.monotonic()` calls — no heavy profiling.

### What NOT to touch

- `sidequest/game/pacing_telemetry.py` — Read for patterns, don't modify
- Existing logging configuration

## Scope Boundaries

### In scope

- Create `VoicePipelineTelemetry` class with `start_stage(name)` / `end_stage(name)` methods
- Track: VAD detection time, STT transcription time, LLM processing time, TTS synthesis time, total end-to-end time
- Log per-utterance timing as structured log entries
- Include user ID and character name in log entries

### Out of scope

- Debug Discord channel posting (logging is sufficient for MVP)
- Grafana/metrics export (use log analysis for now)
- Performance alerting

## AC Context

- **AC1:** Each voice utterance produces a structured log entry with per-stage timing
- **AC2:** Timing covers all stages: VAD, STT, classification, LLM, TTS
- **AC3:** Total end-to-end time is computed (player finishes speaking → narrator begins speaking)
- **AC4:** Log entries include user ID and character name for per-player analysis
- **AC5:** Timer has negligible overhead (< 1ms per stage)
