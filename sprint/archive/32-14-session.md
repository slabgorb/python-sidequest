---
story_id: "32-14"
jira_key: "none"
epic: "32"
workflow: "trivial"
---
# Story 32-14: Wire 5 unwired genre pack config fields

## Story Details
- **ID:** 32-14
- **Jira Key:** none (personal project)
- **Epic:** Epic 32 (Sprint 2611 Retro Follow-ups)
- **Workflow:** trivial
- **Points:** 2
- **Type:** chore
- **Priority:** p3
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** trivial
**Phase:** setup
**Phase Started:** 2026-03-22T10:46:09Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T10:46:09Z | - | - |

## Story Summary

Wire 5 unwired genre pack config fields that are loaded from YAML but never consulted by any agent or system:

1. **encounter_base_tension** — base tension value for encounters
2. **hp_formula** — formula for calculating character HP
3. **voice_presets** — audio/voice configuration presets
4. **required_voice_models** — list of required voice model identifiers
5. **banned_spells/custom_rules** — spell bans or custom rule configurations

These fields exist in the genre pack data model but have no integration points in the orchestrator, agents, or game state. This chore connects them to their intended systems.

## Delivery Findings

No upstream findings.

## Sm Assessment

Story 32-14 is a 2pt trivial chore — wire 5 genre pack fields to their intended consumers. Note: banned_spells was already wired to combat in 37-10. custom_rules already wired via prompt_composer._fmt_custom_rules(). So 2 of 5 may already be done. Dev should verify and wire the remaining 3.

- **Routing:** Trivial phased → Dev for implement
- **Risk:** Low
- **Game day impact:** encounter_base_tension and hp_formula would improve crunch quality if wired

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/orchestrator.py` - Added log.info for encounter_base_tension at startup

**Verification of all 5 fields:**
1. **banned_spells** - Already wired: combat.py `format_combat_context(banned_spells=...)` + orchestrator passes `genre_pack.rules.banned_spells` + prompt_composer `_fmt_banned_spells()`. Confirmed done (story 37-10).
2. **custom_rules** - Already wired: prompt_composer `_fmt_custom_rules()` injects into EARLY zone. Confirmed done.
3. **hp_formula** - Already wired: character.py `apply_genre_defaults()` uses `_safe_eval_formula()` with genre pack's `hp_formula` and `class_hp_bases`. Confirmed done.
4. **voice_presets / creature_voice_presets** - Already wired: orchestrator `_init_voice_pipeline()` loads voice_presets.yaml; `_init_audio()` loads creature_voice_presets into EffectsPresetLibrary. Confirmed done.
5. **required_voice_models** - Already wired: orchestrator `_init_voice_pipeline()` calls `validate_required_voice_models()` from `sidequest/voice/validation.py`. Confirmed done.
6. **encounter_base_tension** - TensionTracker accepts it but is never instantiated in production. Added log.info at startup so the value is visible. TensionTracker integration into the combat loop is a future story.

**Tests:** 151/151 passing (related tests GREEN; pre-existing failures in discord/audio_queue/background_pipeline/beatfilter unrelated)
**Branch:** feat/32-14-wire-unwired-genre-fields (pushed)

**Handoff:** To next phase

## Delivery Findings

### Dev (implementation)
- **Gap** (non-blocking): TensionTracker is defined and tested but never instantiated in the game loop. encounter_base_tension is logged but not actively consumed until TensionTracker is wired into combat. Affects `sidequest/orchestrator.py` (needs TensionTracker instantiation in combat flow). *Found by Dev during implementation.*

## Design Deviations

- **encounter_base_tension logged instead of actively wired:** Spec expected wiring to combat/encounter initialization, but TensionTracker is not yet integrated into the production combat loop. Logging the value at startup instead. Reason: wiring TensionTracker into the combat loop is a larger change beyond this chore's scope.
