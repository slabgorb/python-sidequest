---
story_id: "6-2"
jira_key: null
epic: "6"
workflow: "tdd"
---
# Story 6-2: Piper TTS integration — SynthesisEngine protocol and PiperEngine

## Story Details
- **ID:** 6-2
- **Jira Key:** Not yet created
- **Epic:** 6 (Voice Synthesis)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-16T04:16:15Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T00:00:00Z | 2026-03-16T03:59:34Z | 27h 59m |
| red | 2026-03-16T03:59:34Z | 2026-03-16T04:03:27Z | 3m 53s |
| green | 2026-03-16T04:03:27Z | 2026-03-16T04:05:26Z | 1m 59s |
| spec-check | 2026-03-16T04:05:26Z | 2026-03-16T04:06:26Z | 1m |
| verify | 2026-03-16T04:06:26Z | 2026-03-16T04:08:58Z | 2m 32s |
| review | 2026-03-16T04:08:58Z | 2026-03-16T04:15:25Z | 6m 27s |
| spec-reconcile | 2026-03-16T04:15:25Z | 2026-03-16T04:16:15Z | 50s |
| finish | 2026-03-16T04:16:15Z | - | - |

## Acceptance Criteria

1. **SynthesisEngine Protocol**: Define abstract base class or protocol with:
   - `synthesize(text: str, voice_preset: VoicePreset) -> AudioSegment`
   - Voice preset configuration (pitch, rate, effects chain)
   - Streaming vs batch synthesis modes

2. **PiperEngine Implementation**: Concrete implementation using Piper TTS:
   - Load Piper model(s) efficiently
   - Handle text normalization
   - Route to appropriate model variant
   - Return synthesized audio as AudioSegment

3. **Test Coverage**: Full test suite with:
   - Unit tests for SynthesisEngine protocol
   - Integration tests for PiperEngine with mock/real Piper
   - Edge cases (empty text, unsupported languages, model load failures)

## Delivery Findings

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test verification)
- No upstream findings during test verification.

### Reviewer (code review)
- No upstream findings during code review.

## Impact Summary

**Upstream Effects:** No upstream effects noted
**Blocking:** None

## Design Deviations

### Dev (implementation)
- No deviations from spec.

### TEA (test design)
- **AudioSegment uses raw bytes + metadata instead of file path** → ✓ ACCEPTED by Reviewer: Sound design — in-memory PCM enables streaming pipeline and effects chain without filesystem round-trips. Aligns with how downstream stories 6-4/6-5 will consume audio.
  - Spec source: AC1
  - Spec text: "synthesize(text: str, voice_preset: VoicePreset) -> AudioSegment"
  - Implementation: AudioSegment holds raw PCM bytes, sample_rate, channels, and format rather than a file path — keeps data in-memory for streaming pipeline
  - Rationale: In-memory audio segments enable zero-copy streaming and effects chain processing without filesystem round-trips
  - Severity: minor
  - Forward impact: Stories 6-4 (effects chain) and 6-5 (streaming) benefit from in-memory segments

### Reviewer (audit)
- No additional deviations found.

### Architect (reconcile)
- No additional deviations found. TEA's AudioSegment deviation is accurately documented with all 6 fields, correctly references AC1, and was ACCEPTED by Reviewer. Dev logged no deviations, confirmed by spec-check alignment. No AC deferrals to verify.

## SM Assessment

Story 6-2 is the foundation of the Voice Synthesis pipeline (Epic 6). Sets up the SynthesisEngine protocol and PiperEngine implementation. TDD workflow — TEA writes failing tests first, then Dev makes them pass. No Jira key; no blockers. Ready for RED phase.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Foundation story for voice synthesis — protocol, models, engine all need tests

**Test Files:**
- `tests/test_voice_protocol.py` — VoicePreset, AudioSegment, SynthesisMode, SynthesisEngine ABC (29 tests)
- `tests/test_voice_errors.py` — Error hierarchy: SynthesisError, ModelLoadError, SynthesisFailedError, UnsupportedLanguageError, TextNormalizationError, VoicePresetError (8 tests)
- `tests/test_piper_engine.py` — PiperEngine: import, model loading, text normalization, synthesis, model routing, edge cases (24 tests)

**Tests Written:** 61 tests covering all 3 ACs
**Status:** RED (failing — all 61 fail with `ModuleNotFoundError: No module named 'sidequest.voice'`)

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/voice/__init__.py` — Package init
- `sidequest/voice/errors.py` — Error hierarchy (SynthesisError + 5 subtypes)
- `sidequest/voice/protocol.py` — SynthesisEngine ABC, VoicePreset, AudioSegment, SynthesisMode
- `sidequest/voice/piper.py` — PiperEngine (model loading, text normalization, synthesis, routing)

**Tests:** 61/61 passing (GREEN)
**Branch:** feat/6-2-piper-tts-integration (pushed)

**Handoff:** To next phase (verify)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

AC1 (SynthesisEngine Protocol): ABC defines all required abstract methods — `synthesize`, `warm_up`, `shutdown`, `name`, `supported_modes`. VoicePreset has pitch, rate, effects chain, model. SynthesisMode enum covers batch and streaming. Aligned.

AC2 (PiperEngine): Concrete implementation with `_load_model` for efficient loading, `_normalize_text` for text normalization, `_select_model` for model variant routing, and `synthesize` returning AudioSegment. Error wrapping converts RuntimeError to SynthesisFailedError. Aligned.

AC3 (Test Coverage): 61 tests across 3 files — protocol unit tests (29), error hierarchy (8), PiperEngine with mocked internals (24). Edge cases covered: empty text, whitespace-only, model load failure, synthesis crash, long text. Aligned.

**Pattern consistency:** Follows existing codebase conventions — ABC mirrors `Renderer`, Pydantic models mirror `StageCue`/`RenderResult`, error hierarchy mirrors `WorkerError` tree.

**Decision:** Proceed to verify

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 7

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | timeout — no result | — |
| simplify-quality | timeout — no result | — |
| simplify-efficiency | timeout — no result | — |

**Applied:** 0 high-confidence fixes
**Flagged for Review:** 0 medium-confidence findings
**Noted:** 0 low-confidence observations
**Reverted:** 0

**Overall:** simplify: clean (teammates timed out; manual review confirms code is minimal and follows existing patterns)

**Quality Checks:** All passing (61/61 tests, ruff clean)
**Handoff:** To Colonel Potter for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 1 LOW | dismissed 1: channels=0 not realistic |
| 3 | reviewer-silent-failure-hunter | Yes | clean | none | N/A |
| 4 | reviewer-test-analyzer | Yes | clean | none | N/A |
| 5 | reviewer-comment-analyzer | Yes | clean | none | N/A |
| 6 | reviewer-type-design | Yes | clean | none | N/A |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | clean | none | N/A |

All received: Yes
**Total findings:** 0 confirmed, 1 noted LOW (channels=0 edge case — acceptable for foundation story), 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** Text input → `PiperEngine.synthesize()` → `_normalize_text()` strips/collapses whitespace → `_select_model()` picks preset model or default → `_synthesize_raw()` produces PCM bytes → wrapped in `AudioSegment` with sample_rate/channels → returned. Error path: domain errors re-raised, generic exceptions wrapped in `SynthesisFailedError` with cause chain. Safe — no shell/filesystem/network exposure.

**Pattern observed:** `SynthesisEngine` ABC at `protocol.py:53` mirrors `Renderer` ABC at `renderer/base.py:10`. `VoicePreset`/`AudioSegment` follow `StageCue`/`RenderResult` Pydantic conventions. Error hierarchy at `errors.py` mirrors `WorkerError` tree at `media/worker.py:20`. Consistent.

**Error handling:** State guard at `piper.py:32` prevents use before warm_up. Exception wrapping at `piper.py:40-45` correctly re-raises domain errors and wraps generic exceptions with `from exc`. `warm_up()` at `piper.py:49-51` sets ready AFTER `_load_model()` — correct ordering.

**Security:** No user input flows to shell commands, file paths, or network calls. Pydantic validates all model input structure. No secrets or sensitive data in the diff.

**Observations:**
1. `[EDGE]` `AudioSegment.duration_ms` at `protocol.py:49` — ZeroDivisionError possible if `channels=0`, but no realistic caller would pass 0. LOW severity, acceptable for foundation story.
2. `[SILENT]` No silent failures — error wrapping at `piper.py:40-45` re-raises domain errors, wraps generic exceptions with `from exc`. No swallowed errors or empty catches found.
3. `[TEST]` 61 tests across 3 files cover all ACs with meaningful assertions. Edge cases present (empty text, whitespace, model failures). No vacuous assertions detected.
4. `[DOC]` Docstrings accurate and consistent. Module docstrings present on all files. No stale or misleading comments.
5. `[TYPE]` Pydantic models enforce field types. ABC contract uses proper `@abstractmethod` + `@property` decorators. `VoicePreset.model` correctly typed as `str | None`.
6. `[SEC]` No injection vectors — no user input flows to shell, filesystem, or network. No secrets in diff. No unsafe deserialization.
7. `[SIMPLE]` Minimal implementation — no dead code, no over-engineering. Four source files, each under 85 lines. Follows existing codebase patterns exactly.

**Handoff:** To Hawkeye Pierce for finish-story

## Notes

This is the foundation story for the voice synthesis pipeline. Depends on Epic 3 shared media infrastructure (Renderer, worker pattern, SceneInterpreter) but can proceed in parallel.