---
parent: context-epic-35.md
workflow: tdd
---

# Story 35-4: Validate required_voice_models at startup

## Business Context

Genre packs can declare `required_voice_models: ["kokoro", "piper"]` — a list of TTS engines the genre needs. Currently this field is loaded but never validated. If a genre pack requires Kokoro but the model isn't downloaded, the game starts fine but crashes mid-narration when voice synthesis attempts to use a missing engine. Early validation at startup prevents this.

## Technical Guardrails

- **Add validation to:** Game startup path — wherever the genre pack is loaded and the voice system is initialized. Check `main.py` or `orchestrator.py` `__init__()`.
- **Read from:** `sidequest/genre/models.py` — `GenrePack.required_voice_models: list[str]`
- **Check against:** Available engines from the voice subsystem. Each engine (Kokoro, Piper, XTTS) should be checkable for availability (model downloaded, dependencies installed).
- **Failure mode:** Log a warning and continue (graceful degradation, per `adr-graceful-degradation.md`). Do NOT crash — fall back to whatever engines ARE available. The warning should clearly state which models are missing.
- **Pattern:** Follow existing graceful degradation pattern — warn, don't crash.

## Scope Boundaries

**In scope:**
- Validate `required_voice_models` list against available engines at startup
- Log clear warning for missing models
- Tests proving validation runs and warnings fire for missing models

**Out of scope:**
- Auto-downloading missing models (that's `KokoroModelManager`'s job, already exists)
- Blocking game startup for missing models (graceful degradation)
- Adding `required_voice_models` to genre packs that don't have it

## AC Context

1. **Validation runs at startup:** When a genre pack declares `required_voice_models: ["kokoro"]` and Kokoro is not installed, a warning is logged before the first turn.

2. **Game continues:** Missing voice models produce warnings, not crashes. The game falls back to available engines.

3. **No validation when field empty:** Genre packs without `required_voice_models` skip validation silently.

## Assumptions

- Each voice engine can report whether it's available (model downloaded, runnable)
- `KokoroModelManager` already has availability-check methods
- The voice system is initialized after genre pack loading
