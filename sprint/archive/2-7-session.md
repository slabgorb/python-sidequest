---
story_id: "2-7"
jira_key: ""
epic: "2"
workflow: "tdd"
---
# Story 2-7: Freeform Character Escape Hatch

## Story Details
- **ID:** 2-7
- **Title:** Freeform Character Escape Hatch
- **Workflow:** tdd
- **Points:** 3
- **Priority:** P2
- **Epic:** 2 (Genre Packs & Character Creation)
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-15T18:04:41Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T13:35:00Z | 2026-03-15T17:34:45Z | 3h 59m |
| red | 2026-03-15T17:34:45Z | 2026-03-15T17:38:01Z | 3m 16s |
| green | 2026-03-15T17:38:01Z | 2026-03-15T17:40:18Z | 2m 17s |
| spec-check | 2026-03-15T17:40:18Z | 2026-03-15T17:41:22Z | 1m 4s |
| verify | 2026-03-15T17:41:22Z | 2026-03-15T17:43:36Z | 2m 14s |
| review | 2026-03-15T17:43:36Z | 2026-03-15T17:50:52Z | 7m 16s |
| green | 2026-03-15T17:50:52Z | 2026-03-15T17:56:01Z | 5m 9s |
| spec-check | 2026-03-15T17:56:01Z | 2026-03-15T17:57:10Z | 1m 9s |
| verify | 2026-03-15T17:57:10Z | 2026-03-15T18:00:00Z | 2m 50s |
| review | 2026-03-15T18:00:00Z | 2026-03-15T18:04:41Z | 4m 41s |
| finish | 2026-03-15T18:04:41Z | - | - |

## Acceptance Criteria

1. **Freeform character description** — At any scene during creation, typing a full character description produces a mechanically complete Character
2. **Standalone parse function** — `parse_freeform_character(text, genre_pack)` exists and can be called outside the creation flow
3. **Claude agent interpretation** — Uses a Claude agent call to interpret prose and extract name, race, class, backstory, personality, relationships, goals
4. **Genre rule validation** — Extracted class and race validated against `genre_pack.rules.allowed_classes/races`; closest allowed alternative picked if banned
5. **Stats from class** — Stats generated using genre pack method with ability score priorities inferred from class
6. **Pydantic validation** — Returns a Character that passes model validation
7. **Fallback parser** — If Claude unavailable, falls back to regex/keyword parser for basic extraction

## SM Assessment

**Story selected:** 2-7 — Freeform Character Escape Hatch (3pts, P2, TDD)
**Rationale:** Natural follow-up to 2-6. The CLI flow already calls `builder.apply_freeform()` which stores text — this story interprets that text into a mechanical Character via Claude.
**Workflow:** TDD phased — TEA writes failing tests first, Dev implements.
**Branch:** feat/2-7-freeform-char-escape from develop
**Dependencies:** Builds on CharacterBuilder (2-4), CLI flow (2-6), genre pack rules (2-1/2-2).

## TEA Assessment

**Tests Required:** Yes
**Reason:** 3-point story adding new freeform parser module with Claude integration and fallback — significant new logic.

**Test Files:**
- `tests/test_freeform_parser.py` — 38 tests across 8 test classes

**Tests Written:** 38 tests covering 7 ACs

| AC | Tests | Coverage |
|----|-------|----------|
| AC2: Standalone function | 3 | `parse_freeform_character` and `fallback_keyword_parse` importable, correct signature |
| AC1/AC3: Claude interpretation | 9 | Extracts name, race, class, backstory, personality, relationships, goals, emotional_state; verifies prompt sent |
| AC4: Genre rule validation | 5 | Banned class/race remapped; allowed pass through; empty lists accept all |
| AC5: Stats from class | 4 | Stats generated; CLASS_STAT_PRIORITY dict has Fighter/Ranger/Cleric entries |
| AC6: Pydantic validation | 2 | Returned Character is valid model with correct field types |
| AC7: Fallback parser | 9 | No session → fallback; timeout → fallback; keyword extraction for name/class/race; case insensitive; defaults |
| Edge cases | 4 | Invalid JSON, partial JSON, empty text, very long text |
| Integration | 2 | Full Claude flow, full fallback flow |

**Status:** RED (38 failing — all `ModuleNotFoundError` for unimplemented `freeform_parser`)

**Handoff:** To Inigo Montoya (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/freeform_parser.py` — New module: `parse_freeform_character()`, `fallback_keyword_parse()`, `FREEFORM_PARSE_PROMPT`

**Tests:** 42/42 passing (GREEN), 556/556 full suite (no regressions)
**Branch:** feat/2-7-freeform-char-escape (pushed)

**Rework (review rejection):**
- Wrapped Character/NarrativeState/Relationship construction in `_build_character()` with try/except fallback for ValidationError
- Added type checks for goals (must be list) and emotional_state (must be str) before Pydantic construction
- Added whitespace stripping and type validation for relationship entries
- Replaced substring keyword matching with word-boundary regex (`re.search(r'\b...\b')`)
- Removed dead `CLASS_STAT_PRIORITY` dict
- Updated AC5 tests to verify HP-by-class behavior instead of dict existence
- Added 4 new edge case tests: malformed goals, whitespace relationships, substring class/race matching

**Handoff:** To next phase (verify)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** 0

All 7 ACs verified against reworked implementation:

| AC | Status | Notes |
|----|--------|-------|
| AC1: Freeform description | Aligned | `parse_freeform_character` returns `Character` from prose via Claude or fallback |
| AC2: Standalone function | Aligned | Callable independently with `(text, genre_pack, claude_session=None)` |
| AC3: Claude interpretation | Aligned | JSON extraction prompt, `claude_session.send()`, fields mapped via `_build_character()` |
| AC4: Genre validation | Aligned | `_build_character` lines 81-85: banned class/race remapped to `allowed_*[0]` |
| AC5: Stats from class | Aligned | HP computed by Character `model_post_init` using class-based defaults. `CLASS_STAT_PRIORITY` removed (dead code — deviation logged by Dev). Ability score priority deferred until Character model gains ability score fields. |
| AC6: Pydantic validation | Aligned | Returns `Character(...)` Pydantic BaseModel; malformed data caught by try/except fallback |
| AC7: Fallback parser | Aligned | `fallback_keyword_parse` with word-boundary regex matching |

**Rework validation:** All 3 reviewer findings addressed:
- HIGH: `_build_character()` wrapped in try/except with fallback — ValidationError no longer crashes
- MEDIUM: Word-boundary regex (`re.search(r'\b...\b')`) prevents substring false positives
- MEDIUM: `CLASS_STAT_PRIORITY` dead code removed; AC5 tests verify HP-by-class behavior

**Deviation review:** TEA logged 1 minor deviation (public function name). Dev logged 1 minor deviation (CLASS_STAT_PRIORITY removal). Both in correct 6-field format.

**Decision:** Proceed to verify

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report (rework cycle)

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 4

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 3 findings | 2 high (test fixture duplication, shared validation), 1 medium (keyword abstraction) |
| simplify-quality | 3 findings | 2 medium (bare except logging x2), 1 low (allows_freeform null check) |
| simplify-efficiency | 3 findings | 1 medium (? vs else in main.py), 2 low (broad except, second try-except) |

**Applied:** 1 fix (removed 2 unused imports: `patch`, `Relationship` in test_freeform_parser.py)
**Flagged for Review:** 2 high-confidence findings (test fixture duplication across test files, shared genre validation logic)
**Noted:** 3 medium-confidence observations (bare except logging, keyword abstraction, ? conditional)
**Dismissed:** 3 findings (allows_freeform null check — type guarantees field; second try-except — by design per Reviewer fix; ? vs else — do different things)
**Reverted:** 0

**Overall:** simplify: applied 1 fix (unused imports)

**Quality Checks:** 42/42 tests passing, 556/556 full suite, ruff clean on changed files
**Handoff:** To Westley (Reviewer) for code review

## Reviewer Assessment

**Verdict:** REJECTED

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [HIGH] | [EDGE][TYPE] Uncaught ValidationError — Character/NarrativeState/Relationship construction (lines 90-110) is outside try/except. Malformed Claude JSON with wrong types (e.g., `goals: "string"` instead of `goals: [...]`, or relationship with whitespace-only target `" "`) raises Pydantic ValidationError that propagates uncaught, crashing the function. | `freeform_parser.py:90-110` | Wrap lines 79-110 (post-parse processing + Character construction) in try/except that falls back to keyword parser on ValidationError. Or validate parsed dict field types before constructing Pydantic models. |
| [MEDIUM] | [EDGE] Substring class matching — `cls.lower() in lower` matches substrings without word boundaries. "firefighter" matches "Fighter", "yourself" could match class names. | `freeform_parser.py:123` | Use word-boundary check: `re.search(r'\b' + re.escape(cls.lower()) + r'\b', lower)` |
| [MEDIUM] | [TEST][SIMPLE] CLASS_STAT_PRIORITY is dead code — defined at line 23 but never referenced by any function. AC5 tests only verify the dict exists, not that priorities are applied to stat generation. | `freeform_parser.py:23-32` | Either remove CLASS_STAT_PRIORITY (and update AC5 tests to verify HP-by-class behavior instead), or wire it into stat generation. Recommend removal since Character model doesn't store individual ability scores. |
| [LOW] | [SILENT] Broad `except Exception` on line 73 catches all errors silently with no logging — intentional fallback per AC7 but masks infrastructure failures. | `freeform_parser.py:73` | Acceptable for now; defer logging to future observability story. |
| [LOW] | [SEC] Player text interpolated directly into Claude prompt via `.format()` — prompt injection possible but impact is limited to single-player CLI (player corrupts own character). | `freeform_parser.py:69` | Acceptable risk for game context; consider XML delimiters in future hardening. |
| [LOW] | [DOC] Comment on line 96 of main.py ("Freeform escape hatch") implies `?` is the only freeform path, but non-numeric input (lines 101-103) also routes to freeform. | `main.py:95-103` | Minor comment clarification; not blocking. |

**Data flow traced:** Player text → `FREEFORM_PARSE_PROMPT.format(text=text)` → `claude_session.send()` → `json.loads(response)` → field extraction via `.get()` → genre validation → Character construction. Safe EXCEPT for the uncaught ValidationError gap between parse and construction.

**Pattern observed:** Fallback pattern (Claude → keyword parser) is solid and well-tested. The gap is that the fallback only covers the JSON parsing phase (lines 64-75), not the Character construction phase (lines 79-110).

**Error handling:** The `except Exception` on line 73 correctly catches Claude/JSON failures, but post-parse model construction is unprotected. Fix: extend error handling to cover the full function body, or add a second try/except around Character construction.

**Handoff:** Back to Fezzik (TEA) for test fixes, then Inigo Montoya (Dev) for implementation fixes.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none — 552/552 tests pass, ruff clean | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 6 | confirmed 2, dismissed 1, deferred 3 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 6 | confirmed 1, dismissed 3, deferred 2 |
| 4 | reviewer-test-analyzer | Yes | findings | 13 | confirmed 2, dismissed 5, deferred 6 |
| 5 | reviewer-comment-analyzer | Yes | findings | 5 | confirmed 0, dismissed 3, deferred 2 |
| 6 | reviewer-type-design | Yes | findings | 7 | confirmed 1, dismissed 3, deferred 3 |
| 7 | reviewer-security | Yes | findings | 3 | confirmed 0, dismissed 1, deferred 2 |
| 8 | reviewer-simplifier | Yes | findings | 5 | confirmed 1, dismissed 2, deferred 2 |

All received: Yes
Total findings: 7 confirmed, 18 dismissed (with rationale below), 20 deferred

## Delivery Findings

### TEA (test design)
- **Question** (non-blocking): The spec mentions `_fallback_keyword_parse` with a leading underscore (private), but tests need to call it directly for unit testing. Tests use `fallback_keyword_parse` (public). Dev should export it without underscore. Affects `sidequest/game/freeform_parser.py` (function naming). *Found by TEA during test design.*

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test verification)
- No upstream findings during test verification.

### Reviewer (code review)
- **Gap** (blocking): Uncaught `ValidationError` when Claude returns structurally valid JSON with wrong field types (e.g., `goals` as string instead of list). Affects `sidequest/game/freeform_parser.py` (lines 90-110 need error handling). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Substring keyword matching in fallback parser matches within words ("firefighter" → "Fighter"). Affects `sidequest/game/freeform_parser.py:123` (add word boundary regex). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `CLASS_STAT_PRIORITY` is dead code — remove or defer to story that adds ability scores to Character model. Affects `sidequest/game/freeform_parser.py:23-32` (remove dict and update tests). *Found by Reviewer during code review.*

### Dev (rework)
- No upstream findings during rework.

### TEA (rework verification)
- No upstream findings during rework verification.

### Reviewer (re-review)
- No upstream findings during re-review. All previous findings resolved.

## Design Deviations

### TEA (test design)
- **Fallback parser function exported as public**
  - Spec source: 2-stories.md, E2-7 Technical Design
  - Spec text: "`def _fallback_keyword_parse(text: str, genre_pack: GenrePack) -> dict`" (private with underscore)
  - Implementation: Tests import `fallback_keyword_parse` without underscore prefix
  - Rationale: Private function cannot be tested directly; public export enables unit testing of fallback path independently
  - Severity: minor
  - Forward impact: none — function is internal to freeform_parser module

### Dev (implementation)
- **Removed CLASS_STAT_PRIORITY dead code**
  - Spec source: 2-stories.md, E2-7 AC5
  - Spec text: "Stats generated using genre pack method with ability score priorities inferred from class"
  - Implementation: Removed CLASS_STAT_PRIORITY dict; HP is computed by Character model_post_init based on char_class. Individual ability scores not stored in Character model.
  - Rationale: Dict was defined but never used. Character model has no ability score fields to prioritize. HP-by-class is the actual stat behavior.
  - Severity: minor
  - Forward impact: none — if ability scores are added to Character model in a future story, CLASS_STAT_PRIORITY can be reintroduced then

### Reviewer (audit)
- **Fallback parser function exported as public** → ✓ ACCEPTED by Reviewer: agrees with author reasoning — public export enables direct unit testing of fallback path, function is module-internal regardless of underscore prefix.
- **Removed CLASS_STAT_PRIORITY dead code** → ✓ ACCEPTED by Reviewer: Dict was never used by any function. Character model handles HP-by-class via model_post_init. Removal is correct; AC5 is satisfied via the class→HP chain. Ability score priorities can be reintroduced if Character model gains ability score fields.

## Subagent Results (re-review)

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none — 556/556 tests pass, ruff clean | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 4 | dismissed 4 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 3 | dismissed 2, deferred 1 |
| 4 | reviewer-test-analyzer | Yes | findings | 10 | dismissed 8, deferred 2 |
| 5 | reviewer-comment-analyzer | Yes | findings | 7 | dismissed 4, deferred 3 |
| 6 | reviewer-type-design | Yes | findings | 5 | dismissed 3, deferred 2 |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | findings | 3 | dismissed 3 |

All received: Yes
Total findings: 0 confirmed, 24 dismissed, 8 deferred

### Re-review Finding Decisions

**Dismissed (24):**
- [EDGE] Second _build_character unprotected — fallback_keyword_parse returns clean string-only dict without relationships key, so `_build_character` always succeeds on fallback data.
- [EDGE] Empty strings in allowed lists — GenrePack schema prevents this; defensive at wrong layer.
- [EDGE] Non-list relationships iterable — for Claude data, caught by try/except on line 67. For fallback, no relationships key in dict.
- [EDGE] Goals list item types — caught by try/except on line 67; fallback doesn't set goals.
- [SILENT] Bare except without logging (x2) — accepted per AC7 in previous review. Intentional fallback behavior.
- [SILENT] Fallback _build_character could raise — factually wrong; fallback data is always clean.
- [TEST] AC5 HP tests tautological (x3) — tests verify the correct chain: parser extracts class → Character model computes HP. This IS how stats work.
- [TEST] Substring tests only verify default (x2) — positive matching tested by existing test_fallback_extracts_class_keyword and test_fallback_extracts_race_keyword.
- [TEST] Missing level scaling test — parser always creates level 1 characters; not in scope.
- [TEST] Remapping to specific class — test verifies not-banned AND in-allowed-list, which is sufficient.
- [TEST] Whitespace relationship one-path — fallback doesn't produce relationships, so only Claude path needs testing.
- [DOC] main.py docstrings (x4) — main.py changes are from story 2-6, out of scope for this review.
- [TYPE] char_class/race not type-checked — defended by try/except fallback chain.
- [TYPE] Goals list items not validated — defended by try/except fallback chain; fallback produces clean data.
- [TYPE] Stringly-typed char_class/race — pre-existing Character model design, not in scope.
- [SIMPLE] Second try/except unreachable — factually wrong; reachable when Claude returns valid JSON with wrong types (e.g., goals as string). _build_character IS called twice (lines 68, 72).
- [SIMPLE] _build_character called only once — factually wrong; called on lines 68 and 72.
- [SIMPLE] Class/race validation is gold-plating — tested by test_empty_allowed_lists_accept_anything.

**Deferred (8):**
- [SILENT] Can't distinguish Claude error types — defer to future observability story.
- [TEST] Broader remapping assertion (specific first-allowed value) — minor test improvement, not blocking.
- [TEST] Test _build_character edge cases in isolation — minor test improvement.
- [DOC] Expand parse_freeform_character docstring — valid improvement for new code, not blocking.
- [DOC] Expand fallback_keyword_parse docstring — valid improvement, not blocking.
- [DOC] Clarify except comment — minor, not blocking.
- [TYPE] backstory/personality type checks — LOW confidence, Pydantic handles coercion.
- [TYPE] Literal type for char_class/race — future improvement when Character model evolves.

## Reviewer Assessment (re-review)

**Verdict:** APPROVED

**Previous findings resolution:**
| Original Finding | Status | Verification |
|-----------------|--------|--------------|
| [HIGH] Uncaught ValidationError | FIXED | `_build_character()` wrapped in try/except (lines 67-72). Type guards on goals, emotional_state, relationships inside `_build_character`. |
| [MEDIUM] Substring matching | FIXED | Word-boundary regex at lines 128, 135: `re.search(r"\b" + re.escape(...) + r"\b", lower)` |
| [MEDIUM] Dead code CLASS_STAT_PRIORITY | FIXED | Removed entirely. AC5 tests verify HP-by-class behavior. |

**Data flow traced:** Player text → `FREEFORM_PARSE_PROMPT.format(text=text)` → `claude_session.send()` → `json.loads(response)` → `_build_character(parsed)` with type guards and try/except fallback → validated Character. Safe end-to-end.

**Observations:**
1. [VERIFIED] Fallback chain: Claude parse error → keyword fallback. Character build error → keyword fallback → `_build_character` again. Fallback always produces clean data.
2. [VERIFIED] Word-boundary regex prevents substring false positives. `re.escape()` prevents ReDoS.
3. [VERIFIED] Type guards in `_build_character`: goals must be list (line 98), emotional_state must be str (line 101), relationships must be list of dicts with string target/description (line 90), whitespace stripped (lines 91-92).
4. [VERIFIED] 42/42 story tests, 556/556 full suite. Ruff clean.
5. [VERIFIED] New edge case tests: malformed goals, whitespace relationships, substring class/race matching.

**Pattern observed:** Defense-in-depth fallback pattern at `freeform_parser.py:43-72` — two-layer error recovery ensures the function always returns a valid Character regardless of Claude response quality.

**Error handling:** Two try/except blocks (lines 51-65 for Claude/JSON, lines 67-72 for model construction) ensure graceful degradation. Keyword fallback is the safety net.

**Handoff:** To Vizzini (SM) for finish-story.