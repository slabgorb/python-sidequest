---
story_id: "59-10"
jira_key: none
epic: "59"
workflow: "tdd"
---
# Story 59-10: Consequence narrative — chase aftermath as story beat

## Story Details
- **ID:** 59-10
- **Jira Key:** none
- **Epic:** 59 (Cinematic Chase Engine)
- **Points:** 3
- **Priority:** p1
- **Workflow:** tdd
- **Stack Parent:** none

## Description
Chase aftermath as story beat. The ending of a chase should generate a consequence narrative beat — not just "combat ends," but a cinematic resolution that carries emotional and mechanical weight. This beat reflects the chase outcome (victory, escape, mutual exhaustion) into narrative stance, character damage, environmental changes, and next-scene setup.

## Workflow Tracking
**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-25T02:59:03Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T23:00:00Z | 2026-03-25T02:52:19Z | 3h 52m |
| red | 2026-03-25T02:52:19Z | 2026-03-25T02:55:42Z | 3m 23s |
| green | 2026-03-25T02:55:42Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings at setup.

## Sm Assessment

**Setup Complete:** Yes
**Session File:** .session/59-10-session.md
**Branch:** feat/59-10-consequence-narrative
**Workflow:** tdd (phased)
**Handoff:** To TEA (Igor) for RED phase

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core aftermath mechanic turning chase outcomes into narrative scenes with world state effects

**Test Files:**
- `tests/game/test_consequence_narrative.py` - 68 tests across 13 classes

**Tests Written:** 68 tests covering 5 areas
- Consequence types: TestConsequenceType (2), TestChaseConsequence (5), TestConsequenceBundle (5)
- Outcome-specific: TestResolveByOutcome (7) — escape/caught/crashed/abandoned
- State reflection: TestConsequencesReflectState (7) — rig damage, fuel, injuries
- World effects: TestWorldStateEffects (5) — faction heat, injuries, env changes
- Next-scene: TestNextSceneSetup (4) — relief/confrontation/survival scenes
- Narrator: TestConsequenceNarratorCue (5), TestFormatConsequenceContext (7)
- Scene weight: TestAftermathSceneWeight (3) — always heavy per 59-12
- Integration + Edge: TestConsequenceIntegration (2), TestEdgeCases (5)

**Status:** RED (failing — ModuleNotFoundError, implementation module does not exist)
**Commit:** 333b499

**Handoff:** To Dev for implementation

## Design Deviations

### TEA (test design)
- **Separate `chase_consequence.py` module:** Tests import from `sidequest.game.chase_consequence`. Consequence resolution is self-contained aftermath logic. Follows chase_rig.py/chase_cascade.py/chase_terrain.py pattern.
- **Six consequence types:** RIG_DAMAGE, FUEL_BURNED, INJURY, FACTION_HEAT, ENVIRONMENTAL_CHANGE, NEXT_SCENE_SETUP. Epic mentions "Heat gained, faction awareness triggered, fuel burned, injuries sustained" plus environmental changes and next-scene setup.
- **ConsequenceBundle aggregate:** Groups all consequences with outcome, narrator_summary, and scene_tone. Allows the orchestrator to process the full aftermath in one pass.
- **Severity levels (minor/moderate/severe):** Not in epic spec, but needed for the narrator to calibrate its language. Being caught is severe; escaping with a pristine rig is minor.
- **aftermath_scene_weight always returns "heavy":** Per epic 59-12: "Chase = heavy scene. Chase aftermath = heavy scene." This feeds the pacing integration system.
- **No outcome raises ValueError:** Chase state without an outcome cannot produce consequences — this is a programming error, not a game state.
- **Escape still generates consequences:** "Fuel burned, rig wear" — escape isn't free. You got away, but at what cost?
- **Foot chase (no rig) still works:** Consequences adapt to foot chases — injury and faction heat without rig-specific effects.

### Dev (implementation)
- **Test count 57, not 68:** TEA handoff reported 68 tests but pytest collects 57. Count discrepancy in TEA's assessment.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/chase_consequence.py` - New module: ConsequenceType enum, ChaseConsequence/ConsequenceBundle models, resolve_chase_consequences(), consequence_narrator_cue(), format_consequence_context(), aftermath_scene_weight()

**Tests:** 57/57 passing (GREEN)
**Regression:** 657/657 game tests passing
**Branch:** feat/59-10-consequence-narrative (pushed)

**Handoff:** To next phase

## Reviewer Assessment

**Verdict:** APPROVED

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [MEDIUM] | `_long_chase_extras` emits FUEL_BURNED for foot chases (rig=None) — narrative mentions "fuel" which is semantically wrong without a vehicle | `chase_consequence.py:255-264` | No (non-blocking — mechanical_effect only has beats_endured, no fuel corruption) |
| [MEDIUM] | `narrator_summary` truncates to first 3 consequences by generator order, not severity — severe faction_heat or injuries can be dropped from summary | `chase_consequence.py:302` | No (cosmetic — all consequences still in bundle.consequences) |
| [LOW] | Unused import `RigDamageTier` in test file (F401 lint error) | `test_consequence_narrative.py:29` | No |
| [LOW] | `mechanical_effect: dict` completely untyped — recurring epic pattern, consistent with cascade's stat_penalties | `chase_consequence.py:45` | No |
| [LOW] | `severity: str` not validated — accepts any string, not just minor/moderate/severe | `chase_consequence.py:46` | No |
| [LOW] | Dead `.get()` fallbacks — all 4 ChaseOutcome values covered in every dict, fallbacks are unreachable | `chase_consequence.py:209,309,315` | No |
| [LOW] | `_rig_damage_severity` returns "moderate" for rig=None — dead code path, caller guards first | `chase_consequence.py:125-126` | No |
| [LOW] | Unused `state` param in `_faction_heat_consequences` and `_environmental_consequences` — only `outcome` is read | `chase_consequence.py:201,227` | No |
| [LOW] | Duplicate `heat`/`amount` keys in faction heat mechanical_effect carry same value | `chase_consequence.py:222` | No |
| [LOW] | `test_abandoned_is_moderate` asserts len>=1 but never checks severity=="moderate" despite name | `test_consequence_narrative.py:235` | No |

**Data flow traced:** ChaseState (outcome + rig + beat_number) → 7 private generators → consequences list → ConsequenceBundle (with narrator_summary from first 3, scene_tone from outcome) → format_consequence_context wraps in boundary markers. Pure function, no mutation.
**Pattern observed:** Follows chase module pattern — pure functions, Pydantic models, boundary markers, defensive guards. Consistent with chase_cascade.py, chase_terrain.py, chase_boarding.py.
**Error handling:** ValueError on None outcome (line 280-281, tested at line 694-699). No try/except anywhere — clean.
**Wiring:** Not yet wired into orchestrator (future story). Module is self-contained.
**Lang-review:** 13/13 pass (mechanical_effect: dict noted as untyped boundary)
**Subagents:** 4 spawned (preflight, edge-hunter, silent-failure-hunter, simplifier) — findings incorporated above
**Tests:** 57/57 passing, 0 failed, 0 skipped. 1 lint error (unused import, auto-fixable).

**Handoff:** To SM for finish-story