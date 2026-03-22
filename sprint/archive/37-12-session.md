---
story_id: "37-12"
jira_key: "none"
epic: "37"
workflow: "tdd"
---
# Story 37-12: Unit tests — ability resolution and progression wiring

## Story Details
- **ID:** 37-12
- **Title:** Unit tests — ability resolution and progression wiring
- **Jira Key:** none (personal project)
- **Workflow:** tdd
- **Epic:** 37 (Ability Validation — Keep Players Honest)
- **Points:** 3
- **Type:** test
- **Priority:** p1
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-22T15:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T15:00:00Z | - | - |

## Test Coverage Plan

This story adds fast unit tests for the mechanical parts of ability resolution and progression. All tests are pure unit tests with no LLM calls.

### Test Files to Create/Modify
1. `tests/test_ability_resolution.py` (new) — Core ability resolution tests
2. `tests/test_prompt_composer.py` (add cases) — banned_spells prompt injection tests

### Test Cases

**test_ability_resolution.py:**
1. `resolve_abilities()` returns tier_0 abilities for a new character
2. `resolve_abilities()` returns tier_0 + tier_1 abilities for tier_1 character
3. `update_abilities_on_tier_up()` adds only new tier's abilities (not duplicates)
4. Character with known_abilities serializes to JSON and deserializes correctly
5. Character without known_abilities (old save) loads with empty list (backwards compatibility)
6. Genre pack without progression data → empty abilities, no error
7. Ability resolution for multi-affinity character (e.g., air tier_1 + fire tier_0)
8. Edge case: character at tier_3 (max tier) still returns all accumulated abilities

**test_prompt_composer.py (additions):**
1. `banned_spells` appears in assembled prompt when present in genre pack
2. `banned_spells` section absent when genre pack has no bans
3. Empty banned_spells list produces no section

## Delivery Findings

No upstream findings at this time.

## Design Deviations

No deviations from spec at this time.
