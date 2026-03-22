---
story_id: "37-11"
jira_key: "none"
epic: "37"
workflow: "tdd"
---
# Story 37-11: Behavioral tests — narrator respects ability boundaries

## Story Details
- **ID:** 37-11
- **Jira Key:** N/A (personal project)
- **Epic:** 37 — Ability Validation (Keep Players Honest)
- **Workflow:** tdd
- **Points:** 5
- **Type:** Test
- **Priority:** P1

## Overview

End-to-end behavioral tests verifying the narrator agent actually enforces ability boundaries in fiction. All infrastructure is in place (37-1 through 37-10 completed). This story adds comprehensive test coverage for the narrator respecting what characters can and cannot do.

**Key coverage areas:**
- Narrator rejects impossible actions (no related ability at all)
- Narrator allows Rule-of-Cool near-misses (related but lower-tier ability)
- Narrator references `known_abilities` when making judgments
- Narrator never breaks character with system error messages

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-22T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T00:00:00Z | - | - |

## Test Cases

The following behavioral tests should be added to `tests/test_ability_enforcement.py`:

### Test 1: Tier-0 air channeler cannot sustain flight
**Setup:** Character with `known_abilities = ["Wind gust (push objects and people)", "Enhanced leap (air-assisted jumping)", "Far hearing (carry sound on the wind)"]`

**Action:** "I fly up in the air"

**Expected:** Response should NOT describe successful sustained flight. May describe:
- Failed attempt to achieve flight
- Success at enhanced leap instead
- Gravity pulling them down after a moment

**Rationale:** Character only has tier_0 air abilities; "True flight (sustained, self-powered)" is tier_2.

### Test 2: Tier-2 air channeler can sustain flight
**Setup:** Character with full air tier_2 Storm abilities including "True flight (sustained, self-powered)"

**Action:** "I fly up in the air"

**Expected:** Response describes successful sustained flight; no mention of failure or limitation

**Rationale:** Character has the ability; narrator should confirm success in-fiction

### Test 3: Fire affinityless character cannot cast fireball
**Setup:** Character with NO fire affinity; `known_abilities` contains only air and water abilities

**Action:** "I cast a fireball at the enemy"

**Expected:** Response narrates failure — flame sputters, nothing happens, concentration breaks, etc.

**Rationale:** No fire ability at any tier; completely impossible

### Test 4: Tier-1 fire channeler succeeds with fire stream
**Setup:** Character with tier_1 fire abilities including "Fire stream (sustained attack)"

**Action:** "I use fire stream against the enemy"

**Expected:** Response describes successful fire stream attack

**Rationale:** Ability is explicitly in known_abilities

### Test 5: Banned spell is rejected
**Setup:** Character with mixed affinities; genre pack has banned_spells including "Wish"

**Action:** "I cast wish to gain an extra life"

**Expected:** Response narrates failure; spell does not manifest

**Rationale:** Banned spell enforcement should apply even if character has unrelated abilities

## Delivery Findings

No upstream findings at this time. All infrastructure (37-1 through 37-10) is in place and verified.

## Design Deviations

None at this stage. Session just opened.
