---
story_id: "35-2"
jira_key: "no-jira"
epic: "Epic 35: Genre Pack Config Wiring"
workflow: "tdd"
---
# Story 35-2: Wire hp_formula into character stat generation

## Story Details
- **ID:** 35-2
- **Jira Key:** no-jira (personal project)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-22T03:19:16Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T23:14:35-04:00 | - | - |

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/character.py` - Added `_safe_eval_formula()` AST-based evaluator and updated `apply_genre_defaults()` to use `rules.hp_formula`

**Tests:** 25/25 passing (GREEN), 723 game tests total with zero regressions
**Branch:** feat/35-2-wire-hp-formula (pushed)

**Handoff:** To next phase (review)

## Delivery Findings

<!-- agent findings below -->
### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

### Dev (implementation)
- No deviations from spec.