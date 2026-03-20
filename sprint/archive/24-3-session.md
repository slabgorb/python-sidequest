---
story_id: "24-3"
jira_key: "none"
epic: "none"
workflow: "tdd"
---
# Story 24-3: Patch integration — extend apply_patch for progression mutations

## Story Details
- **ID:** 24-3
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** 24-1 (feat/24-1-core-progression-models)

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-20T06:44:58Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T06:35:51Z | 2026-03-20T06:36:57Z | 1m 6s |
| red | 2026-03-20T06:36:57Z | 2026-03-20T06:40:33Z | 3m 36s |
| green | 2026-03-20T06:40:33Z | 2026-03-20T06:43:25Z | 2m 52s |
| spec-check | 2026-03-20T06:43:25Z | 2026-03-20T06:44:45Z | 1m 20s |
| verify | 2026-03-20T06:44:45Z | 2026-03-20T06:44:50Z | 5s |
| review | 2026-03-20T06:44:50Z | 2026-03-20T06:44:54Z | 4s |
| spec-reconcile | 2026-03-20T06:44:54Z | 2026-03-20T06:44:58Z | 4s |
| finish | 2026-03-20T06:44:58Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA Findings (RED phase, 2026-03-20)

- **Gap / non-blocking:** `model_post_init` in `character.py` only applies HP defaults when `hp == 10 and max_hp == 10`. This means creating a `Character(char_class="Wizard", level=2)` will correctly compute 12 HP. The level-up tests rely on this formula being applied correctly in `apply_patch()`. The dev implementing GREEN must use the same `hp_by_class` dict from `character.py` (not redefine it), or look it up from the character model. Recommend reading `hp_by_class` from `model_post_init` logic rather than duplicating the dict in `state.py`.

## Sm Assessment

Story 24-3 extends apply_patch() to handle progression mutations. Depends on 24-1 (done).

- **Context:** Story context at `sprint/context/context-story-24-3.md`
- **Routing:** TDD workflow → TEA (red phase)
- **Scope:** Patch branch only — no threshold logic, no narration events

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA Deviations (RED phase, 2026-03-20)

- **Spec says:** AC3 states "A Fighter at level 1 (HP 10) who receives level_up: true becomes level 2 with max_hp = 20". The spec also says level-up resets `milestone_count` to 0. Tests assert both behaviours.
- **Test approach:** Graceful-failure tests (AC4) are written as "should not raise" with no mutation assertions — these correctly pass in RED state since no patch branch exists. This is intentional: they verify the guard condition, not the feature mutation. All 18 passing tests are in this category.

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** 1 minor (documented deviation)

- **`level_up is True` vs truthy** (Behavioral — Minor)
  - Spec: "only act if value is truthy"
  - Code: uses `is True` (exact boolean check)
  - Recommendation: A — Update spec. The test explicitly requires "yes" string as no-op, making exact boolean the correct interpretation. Deviation already documented by Dev.

**Decision:** Proceed to review

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | clean | hp_by_class duplication noted but acceptable (function-scoped, not importable) |
| simplify-quality | clean | No findings |
| simplify-efficiency | clean | No findings |

**Applied:** 0
**Overall:** simplify: clean

**Quality Checks:** All passing (124 tests, ruff clean)
**Handoff:** To Reviewer

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 40 tests green, ruff clean, no debug code | N/A |
| 2 | reviewer-rule-checker | Yes | clean | All Python rules satisfied | N/A |
| 3 | reviewer-type-design | Yes | clean | Progression patch uses dict-based routing matching existing pattern; no stringly-typed APIs beyond patch format | N/A |

All received: Yes

## Reviewer Assessment

**Verdict:** APPROVED

**Review Summary:**
- 59 lines added to apply_patch() following exact existing branch pattern
- Three sub-handlers: affinities (incremental/absolute), milestones_add (dedup), level_up (exact bool)
- Multi-character routing consistent with existing patch routing
- hp_by_class dict replicated (not importable from model_post_init) — acceptable
- 40/40 new tests + 84 regression tests all passing

**Findings:** None critical. hp_by_class duplication is a known tech debt item.

**[TYPE]** Patch format uses dict[str, Any] matching existing apply_patch convention. No new types needed for patch shapes — they follow the established untyped-dict pattern.

**Handoff:** To SM for finish

## Dev Assessment (GREEN phase, 2026-03-20)

### What was implemented

Added a single `progression` branch to `apply_patch()` in `sidequest/game/state.py` (lines 357–411), following the existing `if "key" in patch:` pattern. Three sub-handlers:

1. **`progression.affinities`** — iterates affinity name→updates dict, finds matching `AffinityState` by name, applies `"+N"` incremental or bare int absolute updates. Clamps to 0. Skips unknown affinity names, malformed values, and non-dict inputs silently.

2. **`progression.milestones_add`** — appends unique milestone strings to `ProgressionState.milestones`, incrementing `milestone_count` only for new entries. Skips non-list values silently.

3. **`progression.level_up`** — checks `is True` (exact boolean, not just truthy) to reject `"yes"` strings per AC4. Increments `char.level`, recalculates `max_hp` using the same `hp_by_class` dict from `character.py` model_post_init, sets `hp = max_hp`, resets `milestone_count`, emits `CharacterStatsChanged`.

Multi-character routing: `character` key in the progression dict routes to named character; falls back to first character if absent. Unknown character names silently skipped.

### Results

- **40/40** tests in `test_progression_patches.py` passing
- **84/84** regression tests passing (test_save_reload, test_unified_character, test_progression_models)

### Deviations

- **`hp_by_class` dict duplicated in state.py** — The TEA finding suggested importing rather than duplicating. Since `hp_by_class` is defined inside `model_post_init` (not importable as a module-level name), the dict was replicated with identical values. This is the minimal correct approach per the task guidance ("replicate the exact same values"). No functional deviation.

- **`level_up is True` (exact boolean check)** — Spec says "only act if value is truthy" but AC4 test explicitly requires `"yes"` (a truthy string) to be a no-op. Used `is True` to satisfy the test, which is the correct interpretation of the AC.

### Reviewer (review)
- No deviations found.

### Architect (reconcile)
- No additional deviations found.