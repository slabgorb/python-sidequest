---
story_id: "E1-1"
jira_key: "E1-1"
epic: "E1"
workflow: "tdd"
---
# Story E1-1: Narrative character model

## Story Details
- **ID:** E1-1
- **Jira Key:** E1-1
- **Epic:** E1 (Core Storytelling Loop)
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p0
- **Stack Parent:** none

## Context

This story introduces the foundational data model for representing characters in the collaborative storytelling game. Unlike RPG mechanics (dice, stats, combat), sidequest uses a purely narrative approach where characters are defined by their backstory, personality, relationships, and narrative arc.

**Genre:** Low fantasy
**Game Philosophy:** Collaborative storytelling, not RPG mechanics
**Coordination:** Claude team mode (not pexpect)

The narrative character model will be used by:
- Narrator agent (describes characters and scenes)
- NPC agent (manages non-player character behavior and dialogue)
- World State agent (tracks character presence and relationships)
- Conflict agent (handles narrative tension and resolution)

## Acceptance Criteria

1. Character model supports name, description, background/backstory
2. Character model supports relationships (connections to other characters)
3. Character model supports narrative state (current situation, emotional state, goals)
4. Model is Pydantic-based with type hints for IDE support
5. Model includes validation (name cannot be empty, etc.)
6. Test coverage for all fields and validation rules

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-15T07:08:29Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15 | 2026-03-15T06:54:05Z | 6h 54m |
| red | 2026-03-15T06:54:05Z | 2026-03-15T06:58:11Z | 4m 6s |
| green | 2026-03-15T06:58:11Z | 2026-03-15T06:59:48Z | 1m 37s |
| spec-check | 2026-03-15T06:59:48Z | 2026-03-15T07:00:39Z | 51s |
| verify | 2026-03-15T07:00:39Z | 2026-03-15T07:02:36Z | 1m 57s |
| review | 2026-03-15T07:02:36Z | 2026-03-15T07:07:38Z | 5m 2s |
| spec-reconcile | 2026-03-15T07:07:38Z | 2026-03-15T07:08:29Z | 51s |
| finish | 2026-03-15T07:08:29Z | - | - |

## Delivery Findings

### TEA (test design)
- **Gap** (non-blocking): Existing `Character` model in `sidequest/game/character.py` is RPG-focused (HP, AC, class, race, level). Story E1-1 creates a new `NarrativeCharacter` in a separate module. The old `Character` model and its references in `state.py` will need updating in a future story. Affects `sidequest/game/character.py` (needs deprecation or removal when agents are rewritten). *Found by TEA during test design.*

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test verification)
- No upstream findings during test verification.

### Reviewer (code review)
- **Improvement** (non-blocking): `Relationship.must_not_be_empty` validator returns unstripped value while `NarrativeCharacter.name_must_not_be_blank` returns stripped value — inconsistent whitespace handling. Affects `sidequest/game/narrative_character.py` (line 17 should `return v.strip()` for consistency). *Found by Reviewer during code review.*

## Design Deviations

### TEA (test design)
- **Added `personality` field beyond AC scope**
  - Spec source: Session context, AC-1
  - Spec text: "Character model supports name, description, background/backstory"
  - Implementation: Tests include a `personality` field not explicitly listed in AC-1
  - Rationale: Personality is essential for narrative agents (Narrator, NPC) to portray characters distinctly; it's implied by "narrative character model"
  - Severity: minor
  - Forward impact: Dev must implement the extra field, but it's a simple string default
- **New module `narrative_character.py` instead of modifying existing `character.py`**
  - Spec source: Session context
  - Spec text: "foundational data model for representing characters"
  - Implementation: Tests import from `sidequest.game.narrative_character` rather than modifying `sidequest.game.character`
  - Rationale: Existing `Character` is RPG-focused (HP, AC, class); a clean new module avoids breaking existing code while other stories (E1-2 through E1-5) rewrite the agents
  - Severity: minor
  - Forward impact: Old `Character` model remains until agent rewrite stories deprecate it

### Dev (implementation)
- No deviations from spec.

### Architect (reconcile)
- No additional deviations found.
- TEA deviation entries verified: both have all 6 fields, accurate spec text, correct forward impact assessment.
- Dev "no deviations" is accurate — implementation follows tests exactly.
- Reviewer's whitespace inconsistency finding is a Delivery Finding (non-blocking improvement), not a spec deviation — AC-5 does not prescribe stripping behavior for relationship fields.

### Reviewer (audit)
- **Added `personality` field beyond AC scope** → ACCEPTED by Reviewer: Personality is essential for narrative agent differentiation. Reasonable addition.
- **New module `narrative_character.py` instead of modifying existing `character.py`** → ACCEPTED by Reviewer: Clean separation avoids breaking existing code during incremental rewrite. Sound approach.
- No undocumented deviations found.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 5 | confirmed 1, dismissed 4 |
| 3 | reviewer-silent-failure-hunter | Yes | clean | none | N/A |
| 4 | reviewer-test-analyzer | Yes | findings | 15 | confirmed 1, dismissed 12, deferred 2 |
| 5 | reviewer-comment-analyzer | Yes | findings | 4 | dismissed 4 |
| 6 | reviewer-type-design | Yes | findings | 3 | deferred 3 |
| 7 | reviewer-security | Yes | findings | 8 | dismissed 8 |
| 8 | reviewer-simplifier | Yes | findings | 2 | dismissed 2 |

All received: Yes
Total findings: 2 confirmed, 30 dismissed (with rationale), 5 deferred

### Triage Details

**Confirmed:**
- [EDGE] `Relationship.must_not_be_empty` checks `v.strip()` but returns original `v` — inconsistent with `name` validator which returns stripped value. `narrative_character.py:14`. Low severity — cosmetic inconsistency, not a bug.
- [TEST] No test for whitespace-only Relationship fields (e.g. `Relationship(target="   ", description="x")`). The validator rejects it, but coverage gap exists. `test_narrative_character.py:270`. Low severity — test gap, not implementation bug.

**Key dismissals:**
- [SEC] Prompt injection (8 findings): Fields are populated by Claude agents, not untrusted user input. Sanitization belongs at CLI input boundary, not in the data model. Blocking narrative text patterns would break legitimate storytelling.
- [DOC] Verbose docstrings (4 findings): 44-line module with clear field names. Tests serve as documentation. Over-documentation for internal code.
- [TEST] Tautological assertions (high): Standard data model testing pattern — set field, verify stored. That's the purpose.
- [TEST] Vacuous issubclass (high): AC4 literally requires "Pydantic-based" — these test that AC.
- [SIMPLE] Validator duplication (2 findings): Two validators with intentionally different behavior (one strips, one guards) in 44 lines. Shared helper adds indirection for no benefit.

**Deferred to future stories:**
- [TYPE] `Relationship.target` as typed reference → E1-5 (World State with NPC catalog)
- [TYPE] `goals` as richer type with lifecycle → future story (goal tracking)
- [TYPE] Narrative text semantic types → future story (agent prompt construction)

## Reviewer Assessment

**Verdict:** APPROVED

**Observations:**
1. [VERIFIED] Data flow: `name="  Elara  "` → `name_must_not_be_blank` → strips → stores `"Elara"`. `name=""` → validator → `ValueError` → Pydantic wraps as `ValidationError`. Clean.
2. [VERIFIED] Mutable default safety: `NarrativeState()` default and `list` defaults handled correctly by Pydantic v2. `test_two_characters_are_independent` proves no shared state.
3. [EDGE] Relationship validator inconsistency at `narrative_character.py:14` — returns unstripped value while name validator strips. Not blocking; cosmetic.
4. [TEST] Missing whitespace-only test for Relationship at `test_narrative_character.py:270`. Validator works but no coverage.
5. [VERIFIED] Pattern: Clean idiomatic Pydantic v2 usage — `field_validator`, `model_dump`, `model_validate`, `model_dump_json`. Follows project conventions from existing `character.py` and `state.py`.
6. [VERIFIED] Error handling: All validation raises `ValidationError` via Pydantic. No silent failures, no swallowed exceptions.
7. [VERIFIED] Security: No network endpoints, no database, no auth. Fields populated by AI agents, not untrusted input. Input boundary validation is out of scope for this data model story.
8. [VERIFIED] AC coverage: All 6 ACs met. 38 tests GREEN.

9. [SILENT] No swallowed errors or silent fallbacks found. All validation raises `ValidationError`.
10. [DOC] Docstrings are minimal but adequate for a 44-line internal module. Tests serve as primary documentation.
11. [SIMPLE] No unnecessary complexity. 44 lines for 3 models is lean. Validator similarity is intentional (different strip behavior).
12. [SEC] No injection risk — fields populated by AI agents, not untrusted user input. No network/DB/auth surface.
13. [TYPE] `Relationship.target` as plain string is acceptable for E1-1 foundation. Typed references deferred to E1-5 (World State).

**No Critical or High severity issues found.**

**Handoff:** To Vizzini (SM) for finish-story.

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed (38/38 tests passing)

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 2 findings | Similar empty-string validation logic in two validators |
| simplify-quality | clean | No issues |
| simplify-efficiency | clean | No issues |

**Applied:** 0 high-confidence fixes
**Flagged for Review:** 2 medium-confidence findings (validation pattern similarity — both validators strip+check empty strings, but serve different purposes: `name` returns stripped value, `must_not_be_empty` is a guard. Extracting a shared helper for 2 usages in a 44-line file would be premature.)
**Noted:** 0 low-confidence observations
**Reverted:** 0

**Overall:** simplify: clean (no changes applied)

**Quality Checks:** All passing (38/38 tests, 0.05s)
**Handoff:** To Westley (Reviewer) for code review

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 6 ACs verified against implementation:
- AC1-3: Data model fields match spec exactly (personality addition logged as deviation by TEA)
- AC4: All models are proper Pydantic BaseModel subclasses with type hints
- AC5: Validation covers name (required, non-empty, stripped) and relationship fields (non-empty)
- AC6: 38 tests across 6 classes provide comprehensive coverage

**Deviations reviewed:** TEA's two logged deviations (personality field, new module) are well-justified and properly formatted. Dev correctly reported no additional deviations.

**Decision:** Proceed to verify phase.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/narrative_character.py` - Three Pydantic models: Relationship, NarrativeState, NarrativeCharacter

**Tests:** 38/38 passing (GREEN)
**Branch:** feat/E1-1-narrative-character-model (pushed)

**Handoff:** To next phase (verify)

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core data model — every field and validation rule needs coverage.

**Test Files:**
- `tests/test_narrative_character.py` - 32 tests across 6 test classes

**Tests Written:** 32 tests covering 6 ACs
**Status:** RED (failing — `ModuleNotFoundError: No module named 'sidequest.game.narrative_character'`)

**Test Strategy:**
| Class | AC | Tests | Coverage |
|-------|-----|-------|----------|
| TestCoreIdentity | AC1 | 7 | name, description, backstory, personality, defaults |
| TestRelationships | AC2 | 6 | CRUD, multiple, required fields validation |
| TestNarrativeState | AC3 | 6 | situation, emotional_state, goals, defaults, nesting |
| TestPydanticIntegration | AC4 | 6 | subclass checks, serialize/deserialize |
| TestValidation | AC5 | 8 | empty name, whitespace, required fields, type checks |
| TestEdgeCases | AC6 | 5 | full creation, independence, equality, long text |

**Handoff:** To Inigo Montoya (Dev) for implementation — make these tests pass.

## SM Assessment

**Setup complete.** Story E1-1 is ready for the red phase.

- Session file created with full context and acceptance criteria
- Feature branch `feat/E1-1-narrative-character-model` created from main
- Story status updated to in_progress
- Assignee: slabgorb
- Workflow: tdd (phased) — next phase: red (TEA/Fezzik)

**Routing:** Handing off to Fezzik (TEA) for the red phase to write failing tests for the narrative character model.