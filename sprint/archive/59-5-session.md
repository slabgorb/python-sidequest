---
story_id: "59-5"
jira_key: "none"
epic: "59"
workflow: "tdd"
---
# Story 59-5: Rig-as-character — vehicle stats feed narrative stakes

## Story Details
- **ID:** 59-5
- **Title:** Rig-as-character — vehicle stats feed narrative stakes
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 5
- **Priority:** p1

## Story Context

**Epic 59:** Cinematic Chase Engine - First-class chase system with beat engine, multi-actor crews, rig-as-armor damage model, terrain escalation, attrition narrative. Genre-agnostic foundation, Road Warrior is the proving ground.

**Objective:** Integrate vehicle/rig stats as character-like mechanical stakes that feed into narrative narrator rendering, so that damage, wear, and capability changes feel like character progression rather than mechanical abstraction.

## Acceptance Criteria
1. Vehicle/rig data model supports stats (integrity, speed_tier, handling, fuel/resource) that can degrade during chase
2. Narrator receives rig state in chase context and references conditions in narration (e.g., "the engine sounds labored")
3. Test coverage for stat degradation during multi-beat chases
4. Rig condition changes trigger narrative callbacks (e.g., "the left tire is shredded")
5. Damage callbacks integrate with existing Character model where applicable

## Workflow Tracking
**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-25T02:06:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-25T01:50:56Z | 2026-03-25T01:51:46Z | 50s |
| red | 2026-03-25T01:51:46Z | 2026-03-25T01:56:57Z | 5m 11s |
| green | 2026-03-25T01:56:57Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Sm Assessment

**Setup Complete:** Yes
**Session File:** .session/59-5-session.md
**Branch:** feat/59-5-rig-as-character
**Workflow:** tdd (phased)
**Handoff:** To TEA (Igor) for RED phase

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core rig-as-character mechanic with stat models, damage tiers, narrative callbacks, and narrator integration

**Test Files:**
- `tests/game/test_rig_as_character.py` - 67 tests across 13 classes

**Tests Written:** 67 tests covering 5 ACs
- AC-1 (Rig data model): TestRigType (2), TestRigDamageTier (2), TestRigStats (11), TestRigProfile (8)
- AC-2 (Narrator receives rig state): TestRigNarrativeCondition (7), TestFormatRigContext (9)
- AC-3 (Stat degradation): TestRigDamageTierMapping (9), TestApplyRigDamage (7), TestMultiBeatDegradation (4)
- AC-4 (Narrative callbacks): TestRigDamageCallbacks (7)
- AC-5 (Character integration): TestCharacterRigIntegration (2), TestRigInChaseContext (7)
- Edge cases: TestEdgeCases (7)

**Status:** RED (failing — ModuleNotFoundError, implementation module does not exist)
**Commit:** c7805d2

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/chase_rig.py` - New module: RigType, RigDamageTier, RigStats, RigProfile, RigDamageCallback, DamageResult, rig_damage_tier(), rig_profile_for(), apply_rig_damage(), rig_narrative_condition(), format_rig_context()
- `sidequest/game/chase.py` - Added rig field to ChaseState, rig_damage to ChasePatch
- `sidequest/game/character.py` - Added rig_hp/rig_max_hp fields
- `sidequest/game/chase_cinematography.py` - Wired rig context into format_chase_context()

**Tests:** 82/82 passing (GREEN)
**Regression:** 600/600 game tests passing
**Branch:** feat/59-5-rig-as-character (pushed)

**Handoff:** To next phase

## Reviewer Assessment

**Verdict:** REJECTED
**Tests:** 82/82 GREEN
**Lint:** Clean (0 issues from this branch)

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [HIGH] | `ChaseState.rig: object \| None` — type erasure bypasses Pydantic validation, breaks serialization/deserialization, save/load will corrupt rig data. Every other field on ChaseState is properly typed. | `chase.py:125` | Move RigStats (and RigType, RigDamageTier) into chase.py, re-export from chase_rig.py — same pattern as 59-3 crew models. Then type field as `rig: RigStats \| None = None`. |
| [HIGH] | `ChasePatch.rig_damage: int \| None` has no non-negative validator — negative damage accepted at the LLM boundary. Inconsistent with `apply_rig_damage` which rejects negative, and with `drama_weight` which validates range on ChasePatch. | `chase.py:165` | Add field_validator: `if v is not None and v < 0: raise ValueError("rig_damage must be >= 0")` |
| [LOW] | `_TIER_DESCRIPTIONS` and `_TIER_CONDITIONS` are redundant near-duplicate dicts | `chase_rig.py:194,270` | Non-blocking — consolidate later |
| [LOW] | `_TIER_ORDER` duplicates enum declaration order | `chase_rig.py:210` | Non-blocking — use `list(RigDamageTier)` |
| [LOW] | Gold-plated issubclass/inspect tests | `test_rig_as_character.py:737-780` | Harmless |

**Data flow traced:** LLM sends `{"rig_damage": 5}` → ChasePatch accepts (int|None, NO non-negative check ✗) → orchestrator calls `apply_rig_damage(state.rig, 5)` → validates amount ≥ 0 ✓ → returns DamageResult with new RigStats. But `state.rig` is typed `object` — after save/load it's a plain dict, `apply_rig_damage(dict, 5)` crashes with AttributeError on `rig.rig_hp`.

**Pattern observed:** chase_rig.py follows established module pattern (separate module, frozen dataclass for reference data, Pydantic for mutable state, `__all__` defined, boundary markers in context). EXCEPT for the `object` type on ChaseState which breaks the pattern entirely.

**Error handling:** apply_rig_damage rejects negative damage ✓ (`chase_rig.py:236`). RigStats validates rig_hp ≥ 0, max_rig_hp > 0, fuel ≥ 0, hp ≤ max, fuel ≤ max ✓. rig_narrative_condition guards fuel division with `if max_fuel > 0` ✓. format_rig_context handles None ✓.

**Subagent results:**

| Subagent | Status | Findings | Confirmed |
|----------|--------|----------|-----------|
| Preflight | GREEN | 82/82 pass, 0 lint issues | — |
| Edge Hunter | 9 findings | object type, max_fuel no validator, ChasePatch no validator, tier gaps | 3/9 (6 dismissed: future scope or guarded) |
| Silent Failure | 6 findings | object type, armor ignored, rig_damage no handler | 2/6 (4 dismissed: by-design or future scope) |
| Simplifier | 8 findings | redundant dicts, _TIER_ORDER, gold-plated tests, object type | 4/8 (4 dismissed: valid patterns) |

**Design deviation audit:**
- TEA: Separate chase_rig.py module — **ACCEPTED.** Follows chase_crew.py/chase_modes.py pattern.
- TEA: Five rig types — **ACCEPTED.** Matches epic spec.
- TEA: RigStats Pydantic, RigProfile frozen dataclass — **ACCEPTED.** Mutable vs static distinction is correct.
- TEA: DamageResult pattern — **ACCEPTED.** Pure function, consistent with apply_mode_transition.
- TEA: Character.rig_hp/rig_max_hp — **ACCEPTED.** Road Warrior stat_display_fields already references these.
- TEA: ChaseState.rig field — **FLAGGED.** TEA spec says `rig: RigStats | None = None` but dev implemented `rig: object | None = None`. This is a deviation FROM the test spec.
- TEA: ChasePatch.rig_damage — **ACCEPTED.** Standard patch mechanism.
- TEA: format_rig_context(None) → "" — **ACCEPTED.** Follows format_chase_context pattern.

**Lang-review checklist:** 11/13 pass. Check #3 (type annotation gaps at boundaries) FAILS — `ChaseState.rig: object` is a type annotation gap. Check #11 (input validation at boundaries) FAILS — `ChasePatch.rig_damage` accepts negative values.

**Devil's advocate:** "The `object` type was used to avoid circular imports." True, but 59-3 already established the solution: move models into chase.py, re-export from the overlay module. The dev did this correctly for CrewAction/CrewMember/CrewRoster — they should do the same for RigStats/RigType/RigDamageTier. This is a pattern violation, not a design choice.

**Handoff:** Back to Dev — fix the 2 HIGH issues, then return for re-review.

### Re-review R1 (rework)

**Verdict:** APPROVED
**Tests:** 82/82 GREEN
**Lint:** Clean (0 issues)

**Fixes verified:**
1. [HIGH] `ChaseState.rig: object | None` → `rig: RigStats | None = None`: RigStats, RigType, RigDamageTier moved into chase.py (lines 49-118), re-exported from chase_rig.py. Proper Pydantic type — validates, serializes, deserializes. ✓ FIXED
2. [HIGH] `ChasePatch.rig_damage` validator: `chase.py:241-245` — rejects negative values. ✓ FIXED

**Lang-review check #13 (fix-introduced regressions):** PASS. RigStats moved into chase.py is the exact 59-3 pattern. Validator follows drama_weight pattern. No new code paths, no broadened catches.

**Remaining non-blocking items (not required for merge):**
- Redundant _TIER_DESCRIPTIONS/_TIER_CONDITIONS dicts — consolidate in future story
- _TIER_ORDER duplicates enum order — use list(RigDamageTier)
- Gold-plated tests — harmless

**Handoff:** To SM for finish-story

## Design Deviations

### TEA (test design)
- **Separate `chase_rig.py` module:** Tests import from `sidequest.game.chase_rig`, not from `chase.py`. Rig mechanics are a self-contained system (stats, tiers, damage, callbacks, narrator context) that overlays onto chases. Follows `chase_crew.py` and `chase_modes.py` patterns.
- **Five rig types, not three:** Epic context specifies "interceptor, war rig, bike, hauler, frankenstein" as rig archetypes. Tests enforce all five with distinct mechanical profiles (interceptor=fast, war_rig=tough, bike=nimble, hauler=fuel-rich).
- **RigStats as Pydantic model, RigProfile as frozen dataclass:** RigStats is mutable game state (HP changes during chase), so it's a Pydantic BaseModel. RigProfile is static reference data (base stats per type), so it's frozen dataclass following ModeConfig/ChaseRenderingMode pattern.
- **DamageResult pattern:** `apply_rig_damage()` returns a `DamageResult` with new `RigStats` and list of `RigDamageCallback` objects, rather than mutating in place. Pure function pattern consistent with `apply_mode_transition`.
- **Character.rig_hp/rig_max_hp fields:** Tests expect Character to gain `rig_hp: int = 0` and `rig_max_hp: int = 0` fields. Road Warrior's `stat_display_fields` already lists these. This is a cross-module change.
- **ChaseState.rig field:** Tests expect ChaseState to gain `rig: RigStats | None = None`. This puts the rig on the chase state for narrator access.
- **ChasePatch.rig_damage field:** Tests expect `ChasePatch` to gain `rig_damage: int | None = None` so the agent can signal rig damage through the existing patch mechanism.
- **format_rig_context(None) returns empty:** Follows format_chase_context pattern — no rig = no block. Not an error.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->