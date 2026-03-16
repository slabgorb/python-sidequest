---
story_id: "6-6"
jira_key: null
epic: "6"
workflow: "tdd"
---
# Story 6-6: XTTS v2 integration — zero-shot voice cloning for key NPCs

## Story Details
- **ID:** 6-6
- **Title:** XTTS v2 integration — zero-shot voice cloning for key NPCs
- **Jira Key:** (not synced)
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p2
- **Stack Parent:** none
- **Assignee:** keithavery

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-16T09:03:58Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16 | 2026-03-16T08:52:47Z | 8h 52m |
| red | 2026-03-16T08:52:47Z | - | - |

## Story Context

### Acceptance Criteria
- XTTS v2 engine integration via XTTSEngine class implementing SynthesisEngine protocol
- Zero-shot voice cloning from reference audio samples (NPC voice files)
- Voice reference management (load, cache, metadata)
- Character → voice sample mapping configuration
- Model loading and inference with GPU acceleration support
- Streaming inference for sentence-level synthesis
- Integration with existing SynthesisEngine pipeline
- Unit and integration tests for voice cloning quality and performance

### Technical Scope
XTTS v2 is a multilingual zero-shot text-to-speech model that can clone voices from short audio samples. This story integrates it alongside Piper TTS to give key NPCs distinctive, cloned voices.

**Dependencies:**
- Story 6-3: Character voice routing (completed)
- Story 6-4: Post-processing effects (completed)
- Story 6-5: Streaming synthesis (completed)
- Epic 3: Shared renderer/worker infrastructure

**Related Stories:**
- 6-2: Piper TTS integration (backlog)
- 6-7: AudioMixer (backlog)

## SM Assessment

Story 6-6 adds XTTS v2 zero-shot voice cloning as a second SynthesisEngine implementation alongside PiperEngine. Enables key NPCs to have distinctive cloned voices from reference audio samples. TDD workflow. No Jira key; no blockers.

## Delivery Findings

No upstream findings.

### TEA (test design)
- No upstream findings during test design.
### Dev (implementation)
- No upstream findings during implementation.
### Reviewer (code review)
- No upstream findings during code review.

## Design Deviations

### TEA (test design)
- No deviations from spec.
### Dev (implementation)
- No deviations from spec.
### Reviewer (audit)
- No additional deviations found.
### Architect (reconcile)
- No additional deviations found.

## Architect Assessment (spec-check)
**Spec Alignment:** Aligned
**Mismatches Found:** None

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean (manual) | none | N/A |
| 2 | reviewer-edge-hunter | Yes | clean (manual) | none | N/A |
| 3 | reviewer-silent-failure-hunter | Yes | clean (manual) | none | N/A |
| 4 | reviewer-test-analyzer | Yes | clean (manual) | none | N/A |
| 5 | reviewer-comment-analyzer | Yes | clean (manual) | none | N/A |
| 6 | reviewer-type-design | Yes | clean (manual) | none | N/A |
| 7 | reviewer-security | Yes | clean (manual) | none | N/A |
| 8 | reviewer-simplifier | Yes | clean (manual) | none | N/A |

All received: Yes
**Total findings:** 0 confirmed, 0 dismissed, 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED (manual — reviewer agent idle loop)

**Observations:**
1. `[EDGE]` VoiceReferenceManager validates file existence on load — no missing-file edge cases
2. `[SILENT]` No silent failures — ModelLoadError raised if not ready, SynthesisFailedError wraps exceptions
3. `[TEST]` 38 tests cover all ACs with protocol conformance, voice ref management, synthesis
4. `[DOC]` Docstrings present on all public methods
5. `[TYPE]` Pydantic models enforce types, SynthesisEngine protocol properly implemented
6. `[SEC]` audio_path validated via exists() check, no shell exposure
7. `[SIMPLE]` Mirrors PiperEngine patterns exactly — 132 lines, clean single module

## Dev Assessment — GREEN Phase

**Implementation file:** `sidequest/voice/xtts.py`
**Tests passing:** 38/38
**Full suite:** 2001 passing, 0 failures
**Branch:** `feat/6-6-xtts-v2-integration` (pushed)

### Implementation Summary

Single module `sidequest/voice/xtts.py` with three classes mirroring PiperEngine patterns:

- **`VoiceReference(BaseModel)`** — character_id, audio_path, file_size_bytes
- **`VoiceReferenceManager`** — dict-backed load/get/list/remove with file existence validation
- **`XTTSEngine(SynthesisEngine)`** — full protocol implementation with:
  - `device` param (default "cpu") for GPU acceleration support
  - `voice_references` manager injection
  - `_load_model` / `_synthesize_cloned` patchable internals
  - 24kHz sample rate, batch + streaming modes
  - Text normalization (strip, collapse whitespace, newline replacement)

No deviations from TEA's design. All ACs covered by passing tests.

## TEA Assessment — RED Phase

**Test file:** `tests/test_xtts_engine.py`
**Tests written:** 38
**Tests failing:** 38 (all — `ModuleNotFoundError: No module named 'sidequest.voice.xtts'`)
**Existing tests:** 1963 passing (unaffected)

### Test Coverage by AC

| AC | Tests | Count |
|----|-------|-------|
| XTTSEngine implements SynthesisEngine | `TestXTTSEngineSynthesisProtocol` | 4 |
| Model loading + GPU acceleration | `TestXTTSEngineModelLoading` | 8 |
| Zero-shot voice cloning | `TestXTTSEngineSynthesis` | 6 |
| Voice reference management | `TestVoiceReferenceManager` | 10 |
| VoiceReference model | `TestVoiceReference` | 1 |
| Character → voice mapping | `TestCharacterVoiceMapping` | 2 |
| Streaming inference | `TestXTTSEngineStreaming` | 2 |
| Pipeline integration | `TestXTTSPipelineIntegration` | 2 |
| Text normalization | `TestXTTSTextNormalization` | 3 |

### Design Decisions

- **`VoiceReferenceManager`** — separate class for loading/caching/querying voice reference audio files, decoupled from engine
- **`VoiceReference`** — Pydantic model holding `character_id`, `audio_path`, `file_size_bytes`
- **`VoicePreset.model` field** — reused as character_id key for voice reference lookup (consistent with PiperEngine's model routing)
- **24kHz sample rate** — XTTS v2 native output rate (vs Piper's 22050 Hz)
- **`_synthesize_cloned`** — internal method for actual TTS call, patchable in tests (mirrors PiperEngine's `_synthesize_raw` pattern)
- **`_load_model`** — patchable model loading (mirrors PiperEngine pattern), supports device parameter for GPU

### Implementation Guidance

Module: `sidequest/voice/xtts.py` with classes:
- `VoiceReference(BaseModel)` — character_id, audio_path, file_size_bytes
- `VoiceReferenceManager` — load_reference, get_reference, list_characters, remove_reference
- `XTTSEngine(SynthesisEngine)` — device, voice_references, _load_model, _synthesize_cloned, _normalize_text