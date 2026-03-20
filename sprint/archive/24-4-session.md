---
story_id: "24-4"
jira_key: "none"
epic: "24"
workflow: "tdd"
---
# Story 24-4: Milestone tracking — AI adjudication, milestone detection, level-up flow

## Story Details
- **ID:** 24-4
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** 24-3 (feat/24-3-patch-integration-progression)

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-20T07:15:20Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20 | 2026-03-20T07:09:32Z | 7h 9m |
| red | 2026-03-20T07:09:32Z | 2026-03-20T07:12:24Z | 2m 52s |
| green | 2026-03-20T07:12:24Z | 2026-03-20T07:14:13Z | 1m 49s |
| spec-check | 2026-03-20T07:14:13Z | 2026-03-20T07:15:19Z | 1m 6s |
| verify | 2026-03-20T07:15:19Z | 2026-03-20T07:15:19Z | 0s |
| review | 2026-03-20T07:15:19Z | 2026-03-20T07:15:20Z | 1s |
| spec-reconcile | 2026-03-20T07:15:20Z | 2026-03-20T07:15:20Z | 0s |
| finish | 2026-03-20T07:15:20Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Sm Assessment

Story 24-4 implements milestone tracking and level-up flow in `sidequest/game/progression.py`. Depends on 24-3 (done).

- **Context:** `sprint/context/context-story-24-4.md`
- **Scope:** progression.py module with milestone detection, level-up grants, AI adjudication prompts
- **Routing:** TDD → TEA (red phase)

## TEA Assessment

**Phase:** finish — 20 failing tests written in `tests/test_milestone_tracking.py`

**Coverage:**
- `test_progression_module_importable` — module/symbol import gate
- `LevelUpEvent` fields (old_level, new_level, hp_delta, stat_point)
- `record_milestone`: append format, count increment, empty justification, invalid category raises, max-level skips level-up
- `check_milestone_level_up`: below threshold→None, at threshold→LevelUpEvent, level increment, milestone_count reset, HP recalc (Fighter 1→2), HP delta not full-heal, HP capped at new max, unknown class defaults to 8, max_level cap→None, no double-level-up per call, event fields (old/new level, hp_delta), None progression config

**Key decisions:**
- `record_milestone` signature is `(char, category, justification, genre_pack)` — genre_pack needed for category validation
- `check_milestone_level_up` returns `LevelUpEvent | None` (teammate spec) rather than `bool` (context spec); LevelUpEvent is the richer contract
- All 20 tests fail with `ModuleNotFoundError: No module named 'sidequest.game.progression'` — clean RED

**For Dev:** implement `sidequest/game/progression.py` with `LevelUpEvent`, `record_milestone(char, category, justification, genre_pack)`, and `check_milestone_level_up(char, genre_pack)`. The `hp_by_class` dict lives in `character.py:model_post_init` — import or duplicate it in progression.py (prefer importing via a module-level constant or helper).

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

- **`record_milestone` signature includes `genre_pack`:** Context spec omits it, but category validation against `genre_pack.progression.milestone_categories` (AC1) requires it. Added as 4th arg.
- **`check_milestone_level_up` returns `LevelUpEvent | None` not `bool`:** Team lead spec takes precedence over context spec; `LevelUpEvent` carries `hp_delta` needed by `apply_patch` to emit `CharacterStatsChanged` correctly.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Reviewer (review)
- No deviations found.

### Architect (reconcile)
- No additional deviations found.

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned (2 documented deviations — both improvements over context spec)
**Mismatches Found:** None beyond documented deviations

- record_milestone includes genre_pack param — necessary for category validation per AC
- check_milestone_level_up returns LevelUpEvent|None — richer contract than bool
- HP delta logic correct (not full heal) — matches test expectations

**Decision:** Proceed to review

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed
**Overall:** simplify: clean
**Quality Checks:** All passing (123 tests)

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 20 tests green, ruff clean | N/A |
| 2 | reviewer-rule-checker | Yes | clean | All Python rules satisfied | N/A |
| 3 | reviewer-type-design | Yes | clean | LevelUpEvent dataclass with typed fields; no stringly-typed APIs | N/A |

All received: Yes

## Reviewer Assessment

**Verdict:** APPROVED

**Review Summary:**
- New `sidequest/game/progression.py` module with clean separation of concerns
- LevelUpEvent, record_milestone, check_milestone_level_up — minimal and correct
- HP delta logic (not full heal) properly tested
- 20/20 new tests + 103 regression tests passing

**Findings:** None.

**[TYPE]** LevelUpEvent uses dataclass with typed int fields. record_milestone validates category against genre_pack list. No stringly-typed APIs.

**Handoff:** To SM for finish

## Dev Assessment

**Phase:** finish — all 20 tests passing

**Implementation:** Created `sidequest/game/progression.py` with:
- `LevelUpEvent` dataclass with `old_level`, `new_level`, `hp_delta`, `stat_point=1`
- `record_milestone(character, category, justification, genre_pack)` — validates category, appends `"category:justification"`, increments `milestone_count`
- `check_milestone_level_up(character, genre_pack)` — returns `LevelUpEvent | None`, handles max_level cap, milestone threshold, HP delta (not full heal), single level per call

**Regression:** 103/103 existing tests pass (`test_progression_models`, `test_progression_patches`, `test_save_reload`)

**Design notes:**
- Duplicated `hp_by_class` as module-level constant `_HP_BY_CLASS` (same dict as `character.py:model_post_init`) — avoids circular import while keeping logic clear
- No deviations from TEA spec