---
story_id: "37-5"
jira_key: "none"
epic: "37"
workflow: "tdd"
---
# Story 37-5: WIRING: Inject known_abilities into combat agent context

## Story Details
- **ID:** 37-5
- **Jira Key:** none
- **Epic:** 37 — Ability Validation — Keep Players Honest
- **Workflow:** tdd
- **Stack Parent:** none

## Story Context

### What
The combat agent already has the instruction "Do not add abilities or mechanics to the player character that they do not already have" (combat.py:88-89) — but it receives no ability list to check.

### Where to change
- `sidequest/agents/combat.py:105-130` — `format_combat_context()`.
  Add ABILITIES section after inventory.
- Combat context should be MORE explicit than narrator: prefix with
  "The following abilities are the ONLY abilities this character can use:"

### Why stricter for combat
Combat has mechanical stakes (HP, death). Narrator can Rule-of-Cool a near-miss. Combat must be strict — using an ability you don't have should result in a failed action that costs your turn, not a creative success.

### Acceptance criteria
- `format_combat_context()` includes strict ability list
- Explicit "ONLY these abilities" framing in combat context
- Test: format combat context with/without abilities, verify output

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-22T10:22:48Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T06:15:00Z | 2026-03-22T10:13:04Z | 3h 58m |
| red | 2026-03-22T10:13:04Z | 2026-03-22T10:15:19Z | 2m 15s |
| green | 2026-03-22T10:15:19Z | 2026-03-22T10:16:55Z | 1m 36s |
| spec-check | 2026-03-22T10:16:55Z | 2026-03-22T10:17:36Z | 41s |
| verify | 2026-03-22T10:17:36Z | 2026-03-22T10:19:30Z | 1m 54s |
| review | 2026-03-22T10:19:30Z | 2026-03-22T10:22:15Z | 2m 45s |
| spec-reconcile | 2026-03-22T10:22:15Z | 2026-03-22T10:22:48Z | 33s |
| finish | 2026-03-22T10:22:48Z | - | - |

## Delivery Findings

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

## Sm Assessment

Story 37-5 is ready for RED phase. Context is clear — mirror 37-4's approach but with stricter "ONLY these abilities" framing for combat. Dependencies (37-1 through 37-4) all complete. No Jira key assigned — skipping claim. Branch `feat/37-5-combat-known-abilities` created from develop.

**Routing:** TDD phased workflow → TEA (Mr. Praline) for RED phase.

## Design Deviations

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Architect (reconcile)
- No additional deviations found.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story adds ability injection to combat context — needs test coverage for strict enforcement.

**Test Files:**
- `tests/test_combat_known_abilities.py` — 8 tests covering all 3 ACs

**Tests Written:** 8 tests covering 3 ACs
**Status:** RED (6 failing, 2 passing — ready for Dev)

| Test | AC | Status |
|------|-----|--------|
| `test_abilities_appear_in_combat_context` | AC1 | FAILING |
| `test_strict_only_framing` | AC2 | FAILING |
| `test_abilities_section_has_header` | AC1 | FAILING |
| `test_each_ability_on_own_line_or_bullet` | AC1 | FAILING |
| `test_no_abilities_no_abilities_section` | AC3 | passing |
| `test_combat_context_still_valid_without_abilities` | AC3 | passing |
| `test_combat_context_forbids_unlisted_abilities` | AC2 | FAILING |
| `test_single_ability_still_gets_strict_framing` | AC2 | FAILING |

### Rule Coverage

No lang-review rules file found for Python in this project. Tests enforce story ACs and SOUL.md agency rules (combat must not grant abilities the character doesn't have).

**Self-check:** 0 vacuous tests found. All 8 tests have meaningful assertions.

**Handoff:** To Bicycle Repair Man (Dev) for implementation

## Dependencies

**Related completed stories:**
- 37-1: Add known_abilities field to Character model ✓
- 37-2: Add abilities_by_tier to genre pack progression schema ✓
- 37-3: Populate known_abilities on character creation from genre pack ✓
- 37-4: WIRING: Inject known_abilities into narrator agent context ✓

This story mirrors 37-4 but for the combat agent with stricter enforcement.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/combat.py` — Added abilities block to `format_combat_context()` with strict "ONLY these abilities" enforcement framing

**Tests:** 8/8 passing (GREEN)
**Branch:** feat/37-5-combat-known-abilities (pushed)

**Handoff:** To next phase (verify)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All three ACs are cleanly covered:
- AC1: `format_combat_context()` now includes ability list with `### Abilities` section header
- AC2: Strict "ONLY" framing with explicit "MUST fail" language for unlisted abilities — stricter than narrator as spec requires
- AC3: 8 tests cover with-abilities (5), without-abilities (2), and single-ability edge case (1)

Implementation mirrors the narrator pattern (37-4) but adds the required enforcement escalation. No architectural concerns.

**Decision:** Proceed to verify

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed — 19/19 tests passing (8 new + 11 existing combat tests)

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 1 finding | Ability bullet formatting shared with narrator.py — extract helper suggested |
| simplify-quality | clean | No issues |
| simplify-efficiency | clean | No over-engineering detected |

**Applied:** 0 high-confidence fixes
**Flagged for Review:** 1 medium-confidence finding — reuse analyst suggests extracting shared ability formatting helper between combat.py and narrator.py. Dismissed: 3-line pattern with meaningfully different enforcement language does not warrant extraction. Premature abstraction for a trivial duplication.
**Noted:** 0 low-confidence observations
**Reverted:** 0

**Overall:** simplify: clean (1 finding dismissed as premature abstraction)

**Quality Checks:** All passing (19/19 tests, no regressions)
**Handoff:** To The Argument Professional for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 9-line diff, 19/19 tests passing, no lint issues | N/A |
| 2 | reviewer-type-design | Yes | clean | known_abilities is list[str] with Pydantic default_factory — type-safe | N/A |
| 3 | reviewer-test-analyzer | Yes | findings | Line 94 OR logic weak; bare numeric checks; missing special char edge cases | Noted non-blocking |
| 4 | reviewer-edge-hunter | Yes | findings | Newlines/empty strings in abilities; markdown injection; duplicates | Noted non-blocking (internal data) |
| 5 | reviewer-simplifier | Yes | findings | 3 redundant tests; line 94 OR should be AND | Dismissed (acceptable redundancy) |

All received: Yes

## Reviewer Assessment

**Decision:** APPROVE
**Subagents:** test-analyzer, edge-hunter, simplifier (3/3 completed)

### Production Code (combat.py)
Clean. 9 lines, minimal, correct. Mirrors narrator pattern with required enforcement escalation. All subagents confirm no issues.

### Type Design [TYPE]
`known_abilities: list[str]` with `Field(default_factory=list)` — Pydantic-enforced, never None. The combat formatting trusts this type contract correctly with `if character.known_abilities:` guard. No type issues.

### Test Quality Observations (non-blocking)
- Line 94: OR assertion is logically weaker than AND but functionally correct (both conditions true when abilities empty). Could be tighter.
- Some test overlap between strict_only_framing, forbids_unlisted, and single_ability tests. Acceptable redundancy.
- Bare numeric assertions ("20", "16") consistent with existing codebase patterns.

### Edge Cases Noted (non-blocking, deferred)
- Ability strings with embedded newlines or special characters could theoretically break formatting, but abilities are internal data from genre pack YAML — not a system boundary. Narrator.py has identical pattern with no sanitization. Consistent.

### Delivery Findings
- **Improvement** (non-blocking): If abilities ever become user-editable (e.g., custom ability naming), both combat.py and narrator.py ability formatting should sanitize inputs. Currently safe as internal data.

**Merge:** Ready