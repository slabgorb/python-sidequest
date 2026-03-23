---
story_id: "18-5"
jira_key: ""
epic: "18"
workflow: "tdd"
---

# Story 18-5: Narrator cinematography — scene transitions as film grammar

## Story Details
- **ID:** 18-5
- **Title:** Narrator cinematography — scene transitions as film grammar (smash cut, dissolve, montage)
- **Points:** 5
- **Workflow:** tdd
- **Repos:** sidequest
- **Branch:** feat/18-5-narrator-cinematography
- **Stack Parent:** none
- **Context:** sprint/context/context-story-18-5.md

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T10:02:35Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| red | 2026-03-23T00:00:00Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement

No upstream findings yet.

### Reviewer (code review)
- No upstream findings during code review.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No deviations yet.

### Reviewer (audit)
- **Sensory echo listed in both "In Scope" and "Out of Scope":** Story context line 59 lists sensory echo in the expanded selection matrix scope, but line 68 explicitly defers it. Code correctly treats it as out of scope. ✓ ACCEPTED by Reviewer: spec self-contradiction, implementation chose the correct interpretation (defer complex NLP).
- **match_cut never returned by `compute_transition_type()`:** Enum has `MATCH_CUT` but no selection path produces it. ✓ ACCEPTED by Reviewer: consistent with spec — match cut detection deferred to refinement (context-story-18-5.md line 69).

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none — 145 tests pass, ruff clean | N/A |
| 2 | reviewer-edge-hunter | Yes | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Yes | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Yes | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Yes | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Yes | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Yes | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Yes | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned with results, 8 disabled via settings)
**Total findings:** 0 confirmed, 0 dismissed, 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED

### Rule Compliance

**Python review checklist (13 checks) — applied to changed files:**

1. **Silent exception swallowing:** No try/except in `transition.py` or prompt_composer changes. ✓
2. **Mutable default arguments:** `last_scene_summary: str | None = None` — immutable default. ✓
3. **Type annotation gaps:** `compute_transition_type(ctx: SceneContext) -> TransitionType` fully annotated. `time_skip` property annotated `-> bool`. ✓
4. **Logging:** No logging in changed code (pure functions). N/A.
5. **Path handling:** Genre pack YAML reads in tests use `open(prompts_path, encoding="utf-8")` — encoding specified. ✓
6. **Test quality:** 100 new transition tests with specific value assertions (no vacuous `assert True`). Parametrized tests across all 5 genre slugs cover distinct paths. ✓
7. **Resource leaks:** Test YAML reads use `with open(...)` context managers. ✓
8. **Unsafe deserialization:** Uses `yaml.safe_load()` — confirmed at test_transition.py imports. ✓
9. **Async/await:** No async code in changes. N/A.
10. **Import hygiene:** No star imports. Clean imports from `sidequest.game.transition`. ✓
11. **Security/input validation:** Pure functions with typed parameters, no user input boundaries. N/A.
12. **Dependency hygiene:** No dependency changes. N/A.
13. **Fix-introduced regressions:** N/A (clean first pass).

### Observations

1. [VERIFIED] `compute_transition_type()` priority chain is correct — `transition.py:63-83`. Cold_open (line 63) > fade_to_black (line 66, `>= 24.0`) > montage (line 69, `> 0`) > dissolve (line 77, `<= -0.4`) > smash_cut (line 80, `>= 0.4`) > none (line 83). Each early return prevents overlap. Complies with docstring priority order.

2. [VERIFIED] Breaking change `time_skip: bool` → `time_skip_hours: float | None` is fully migrated — `grep 'time_skip=' *.py` returns zero matches for the old keyword. Backward-compat property at `transition.py:39-42` preserves `ctx.time_skip` as a boolean for any callers outside the diff. Only one test uses it (`test_transition.py:232`).

3. [VERIFIED] `last_scene_summary` injection guarded by truthiness — `prompt_composer.py:668`. Empty string and `None` both evaluate to falsy, so no empty "The previous scene: " line appears. Test at `TestLastSceneSummaryInPrompt::test_no_summary_line_when_none` covers the None case.

4. [VERIFIED] All 5 genre packs have all 6 transition hint keys (`smash_cut`, `dissolve`, `match_cut`, `fade_to_black`, `cold_open`, `montage`). Verified programmatically. Each pack's hints satisfy AC content requirements: smash_cut has "mid-action" + "no bridging", cold_open has "middle of something", montage has "compress", fade_to_black has finality markers.

5. [VERIFIED] `fade_to_black` is now reachable — `transition.py:66-67`, triggered when `time_skip_hours >= 24.0`. Previously dead code because the old boolean `time_skip` couldn't distinguish duration. Tests `TestFadeToBlackSelection` (4 cases including boundary at exactly 24h) confirm.

6. [LOW] `time_skip_hours` accepts negative values silently — `transition.py:66,69`. A value like `-5.0` passes both checks as False and falls through to tension logic. This is benign (treated as "no skip") but could be worth a validation note in the docstring. Not blocking.

7. [VERIFIED] `current_tension=None` coercion — `transition.py:75`: `(ctx.current_tension or 0.0)` coerces `None` to `0.0`. This is pre-existing behavior from 18-9, not introduced by this story.

8. [EDGE] Edge case `time_skip_hours=0.0` — returns NONE (not montage). Test `test_zero_hours_is_not_a_time_skip` at test_transition.py:574 explicitly covers this. Correct behavior.

9. [TEST] Test coverage is comprehensive — 100 transition tests (was 49) + 45 scene weight tests. Parametrized across all genre packs. Boundary tests at 23.9h and 24.0h. Session diversity test simulates 10 scenes and asserts >= 3 unique types.

10. [DOC] Genre pack hints are genre-appropriate, not generic — low_fantasy uses "steel rings, a door slams", neon_dystopia uses "glitch cut, the feed tears", pulp_noir uses "bourbon glass hits the desk". Each maintains voice while meeting AC directives.

**Data flow traced:** `SceneContext` → `compute_transition_type()` → `TransitionType` → `prompt_composer.py:661-676` builds content string `[TRANSITION: type]\nThe previous scene: {summary}\n{genre_hint}` → appended as `PromptSection(name="transition_hint", zone=LATE)`. Safe — no user input in the path.

**Pattern observed:** Pure function with early returns at `transition.py:52-83` — clean priority chain, each condition short-circuits. Good pattern.

**Error handling:** Pure functions with no I/O. Null inputs handled: `previous_tension=None` → returns NONE at line 72. `current_tension=None` → coerced to 0.0 at line 75. `time_skip_hours=None` → skips time-skip checks at lines 66,69.

**Wiring:** `SceneContext` is constructed only in tests currently — the orchestrator does not yet construct it. This is expected: the injection mechanism (18-9) and selection logic (18-5) are built first, wiring to production callers is a future story. The `compose_system_prompt(scene_context=None)` default means existing callers are unaffected.

**Security:** No auth, no user input, no tenant data. Pure computation on typed dataclass fields.

**Tenant isolation audit:** N/A — game logic module, no multi-tenant data handling.

### Devil's Advocate

What if this code is broken? Let me argue against approval.

The most dangerous aspect is the **breaking change** to `SceneContext`. The field `time_skip: bool` was replaced with `time_skip_hours: float | None`. If ANY code outside this repository constructs a `SceneContext` with the old keyword — say, the SQ2 sister repo or a future integration — it will get a `TypeError` at runtime. The backward-compat `time_skip` property only helps *readers* of the property, not *writers* who pass `time_skip=True` to the constructor. We verified `grep 'time_skip=' *.py` returns zero matches, but that only covers `.py` files in THIS repo. If SQ2 or any notebook constructs `SceneContext`, it would break silently on next run.

However: SceneContext is only imported in `prompt_composer.py` and test files. The orchestrator doesn't construct it yet. SQ2 runs the same repo code (per memory). And the dataclass has no `__init__` override — Python dataclasses enforce keyword names strictly, so a mismatched caller would get an immediate `TypeError`, not a silent bug. This is actually the BEST kind of breaking change — loud failure, not subtle corruption.

What about `time_skip_hours` as `float('nan')`? NaN comparisons are always False, so `nan >= 24.0` and `nan > 0` both fail, falling through to tension logic. The transition would be tension-based rather than time-based. This is wrong but benign — and NaN appearing here would indicate a bug upstream, not in this code.

What about extremely large `last_scene_summary` strings? If the summarizer generates a 10KB summary, it gets injected verbatim into the prompt, potentially consuming context budget. But this is a prompt engineering concern for the orchestrator/summarizer, not a bug in the injection mechanism. The prompt_composer doesn't and shouldn't truncate — that's the summarizer's job.

Could the genre pack YAML hints be exploited? They're static YAML in the repo, not user-supplied. No injection risk.

Could `time_skip_hours` at exactly `_FADE_THRESHOLD_HOURS` (24.0) be wrong? The test explicitly covers `24.0 → fade_to_black`, and the `>=` operator is the right choice — exactly 24 hours feels more like a chapter break than a montage. The 23.9h boundary test confirms montage just below.

**Conclusion from Devil's Advocate:** No new issues found. The breaking change is loud (TypeError), not silent. Edge cases are covered or benign.

[EDGE] Covered by own analysis — edge cases verified in review.
[SILENT] No silent failures found — pure functions with no error swallowing.
[TEST] Test quality verified — no vacuous assertions, comprehensive parametrization.
[DOC] Genre hints are genre-appropriate with AC-mandated content.
[TYPE] Type design is clean — `float | None` is the right type for optional hours.
[SEC] No security concerns — pure computation, no I/O, no user input.
[SIMPLE] Implementation is minimal — 20 lines of new logic in `transition.py`, 2 lines in `prompt_composer.py`.
[RULE] Python review checklist: 13/13 checks pass or N/A.

**Handoff:** To Captain Carrot (SM) for finish-story.

## Notes

### TDD Approach

This story implements the full cinematic transition vocabulary for scene changes. The TDD workflow will:

1. **Red Phase** — Write failing tests for each transition type and selection logic
2. **Green Phase** — Implement `compute_transition_type()` expansion and prompt injection
3. **Refactor Phase** — Polish genre pack examples and integrate with scene weight

### Key Dependencies

- **18-9** (transition injection mechanism) must be merged
- **18-6** (scene weight detection) must be merged
- Builds on existing `TransitionType` enum and `PromptSection` registration

### AC Focus

Priority acceptance criteria:
- AC 1: At least 3 different transition types per session
- AC 2: Smash cuts start mid-action with no bridging narration
- AC 3: Montages compress multi-day stretches into 2-3 sentences
- AC 4: Cold opens start sessions in medias res
- AC 5: No neutral transitions — every transition communicates meaning