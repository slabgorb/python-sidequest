---
story_id: "35-4"
jira_key: "no-jira"
epic: "35"
workflow: "tdd"
---
# Story 35-4: Validate required_voice_models at startup

## Story Details
- **ID:** 35-4
- **Jira Key:** no-jira
- **Epic:** 35 (Genre Pack Config Wiring)
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p2
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-22T04:14:23Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T04:10:22Z | - | - |

## Story Summary

Genre packs can declare `required_voice_models: ["kokoro", "piper"]` — a list of TTS engines the genre needs. Currently this field is loaded but never validated. If a genre pack requires Kokoro but the model isn't downloaded, the game starts fine but crashes mid-narration when voice synthesis attempts to use a missing engine. Early validation at startup prevents this.

### Acceptance Criteria
1. **Validation runs at startup:** When a genre pack declares `required_voice_models: ["kokoro"]` and Kokoro is not installed, a warning is logged before the first turn.
2. **Game continues:** Missing voice models produce warnings, not crashes. The game falls back to available engines.
3. **No validation when field empty:** Genre packs without `required_voice_models` skip validation silently.

### Technical Guardrails
- **Add validation to:** Game startup path — wherever the genre pack is loaded and the voice system is initialized. Check `main.py` or `orchestrator.py` `__init__()`.
- **Read from:** `sidequest/genre/models.py` — `GenrePack.required_voice_models: list[str]`
- **Check against:** Available engines from the voice subsystem. Each engine (Kokoro, Piper, XTTS) should be checkable for availability (model downloaded, dependencies installed).
- **Failure mode:** Log a warning and continue (graceful degradation, per `adr-graceful-degradation.md`). Do NOT crash — fall back to whatever engines ARE available. The warning should clearly state which models are missing.
- **Pattern:** Follow existing graceful degradation pattern — warn, don't crash.

### Scope
**In scope:**
- Validate `required_voice_models` list against available engines at startup
- Log clear warning for missing models
- Tests proving validation runs and warnings fire for missing models

**Out of scope:**
- Auto-downloading missing models (that's `KokoroModelManager`'s job, already exists)
- Blocking game startup for missing models (graceful degradation)
- Adding `required_voice_models` to genre packs that don't have it

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/voice/validation.py` (new) - `validate_required_voice_models()` function with case-insensitive matching, warning logging, and graceful degradation

**Tests:** 12/12 passing (GREEN), 480 voice+game tests with zero regressions
**Branch:** feat/35-4-validate-required-voice-models (pushed)

**Handoff:** To next phase (review)

## Delivery Findings

<!-- agent findings below -->
### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

### Dev (implementation)
- No deviations from spec.