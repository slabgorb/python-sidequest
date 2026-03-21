---
story_id: "26-3"
jira_key: null
epic: "26"
epic_title: "Genre Alignment Axes"
workflow: "tdd"
---
# Story 26-3: Tone context composition

## Story Details
- **ID:** 26-3
- **Epic:** 26 (Genre Alignment Axes)
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p1
- **Stack Parent:** 26-1 (completed) + 26-2 (completed)

## Story Overview

Axis values (floats 0.0–1.0) must be translated into natural language modifiers that instruct the four game agents (Narrator, Combat, NPC, WorldState) how to adjust their tone for the session. `format_tone_context()` composes a `[TONE]` prompt section from axis values and axis definitions using threshold interpolation: values below 0.35 yield one pole's text, values above 0.65 yield the other pole's text, and values in between blend both. This is the core logic that bridges session configuration to prompt injection.

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-21T07:01:27Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21 | 2026-03-21T06:49:28Z | 6h 49m |
| red | 2026-03-21T06:49:28Z | - | - |

## Acceptance Criteria

**AC1:** When an axis value < 0.35, format_tone_context returns the first pole's modifier text (no mention of the second pole).

**AC2:** When an axis value > 0.65, format_tone_context returns the second pole's modifier text (no mention of the first pole).

**AC3:** When an axis value is 0.35–0.65 (inclusive), format_tone_context includes both poles' modifier texts with a transition phrase like "Balance between X and Y" or "Blend of X and Y".

**AC4:** With all 4 axes configured and in middle range (full blending), total [TONE] block output is < 400 tokens. Verify via token counter after interpolation tests pass.

**AC5:** Empty or None axis_values returns empty string (""). Empty axis_defs with non-empty axis_values returns empty string.

**AC6:** Function matches `format_trope_context()` pattern: HTML comment markers (<!-- START/END -->), section header, multi-line subsections per axis, pure function with no side effects.

## Technical Requirements

**New file:** `sidequest/genre/axes.py`

**Function signature:** Follow `format_trope_context()` exactly.
- Existing: `format_trope_context(game_state: GameState, trope_defs: list[TropeDefinition]) -> str`
- New: `format_tone_context(axis_values: list[AxisValue], axis_defs: list[AxisDefinition]) -> str`

**Threshold interpolation logic:**
- Value < 0.35 → first pole modifier text only
- Value > 0.65 → second pole modifier text only
- Value 0.35–0.65 → both poles with "Balance between X and Y" framing

**Output format:**
- Opens with `<!-- START: tone -->\n[TONE]`
- Each axis produces a subsection (axis name, current value description, modifier text)
- Closes with `<!-- END: tone -->`
- Empty string if no axes or empty axis_values list

**Token budget constraint:** Total output must stay under 400 tokens for 4 axes. Modifier text is already 50-100 words per axis per pole; interpolation framing adds ~20 words per middle-range axis.

**Pure function requirements:**
- No side effects (no GameState mutation, no I/O)
- Deterministic output for same input
- No LLM calls — threshold logic only
- No external state dependencies

## Scope

**In scope:**
- `format_tone_context(axis_values, axis_defs) -> str` function definition
- Threshold interpolation logic (< 0.35, > 0.65, middle blend)
- `[TONE]` block formatting with HTML comment markers and structured axis subsections
- Unit tests for threshold boundaries and token output
- Edge cases: empty axis lists, single axis, all axes in blend range

**Out of scope:**
- GameState integration (story 26-2) — completed
- Orchestrator prompt injection call to `format_tone_context()` (story 26-4)
- Per-turn `[TONE UPDATE]` injection (story 26-4/26-5)
- `/tone` command (story 26-6)
- Axis definition data model and loader (story 26-1) — completed
- AxisValue model changes to GameState (story 26-2) — completed

## Dependencies

**Completed:**
- 26-1: AxisDefinition/AxisModifier/AxisPreset data models
- 26-2: AxisValue in GameState

**Blocking:**
- None

## Design Findings

No upstream findings yet. Will update as TEA phase discovers patterns.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

None yet. Will log as implementation deviates from spec.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 4 | confirmed 1, dismissed 2, deferred 1 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 3 | confirmed 1, dismissed 2 |
| 4 | reviewer-test-analyzer | Yes | findings | 7 | confirmed 3, dismissed 3, deferred 1 |
| 5 | reviewer-comment-analyzer | Yes | findings | 4 | confirmed 3, dismissed 1 |
| 6 | reviewer-type-design | Yes | findings | 4 | confirmed 0, dismissed 4 |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | findings | 4 | confirmed 1, dismissed 3 |
| 9 | reviewer-rule-checker | Yes | clean | 0 violations across 15 rules, 34 instances | N/A |

**All received:** Yes (9 returned, 5 with findings)
**Total findings:** 9 confirmed, 14 dismissed (with rationale), 2 deferred

### Finding Decisions

**Confirmed:**
1. [SILENT] Empty pole keys in modifiers produce degraded output — axes.py:43. `axis_mods.get(pole_a, "")` silently defaults to empty string, producing `"### Gravity\n"` or `"Balance between grim and lighthearted:  "`. **Mitigated** by AxisConfig._validate_axes() (models.py:739-751) which validates pole keys match at load time. Only reachable by bypassing AxisConfig. **Severity: MEDIUM** (won't fire in production path, but function doesn't defend its own contract).
2. [TEST] No test for empty modifiers dict — test_tone_context.py. The `modifiers={}` path (all axes skipped → empty return) is untested. **Severity: LOW**.
3. [TEST] No test for mismatched pole keys in modifiers — test_tone_context.py. Ties to finding #1 — the degraded output path has no test coverage. **Severity: MEDIUM**.
4. [DOC] Stale "TDD RED" docstring — test_tone_context.py:4. Implementation exists. **Severity: LOW**.
5. [DOC] AC numbering mismatch in test docstrings — test_tone_context.py:8-12. Tests call AC4 "multiple axes" but story AC4 is "token budget." **Severity: MEDIUM**.
6. [DOC] `modifiers` param undocumented in function docstring — axes.py:20. Third parameter has no description of expected shape. **Severity: LOW**.
7. [TEST] Unused `import pytest` — test_tone_context.py:16. No pytest marks, fixtures, or raises used. **Severity: LOW**.
8. [SIMPLE] Duplicate tests: test_zero_value (0.0) is functionally identical to test_low_value (0.1), and test_max_value (1.0) identical to test_high_value (0.9). **Severity: LOW**.
9. [EDGE] Empty modifier text produces section with no content — axes.py:43-50. When both poles resolve to "", the function appends `"### Gravity\n"`. Corroborates finding #1. **Severity: MEDIUM** (same mitigation).

**Dismissed:**
1. [EDGE] Boundary inclusivity (0.35/0.65 go to blend) — AC3 explicitly says "0.35–0.65 (inclusive)". Tests confirm at boundaries. Working as specified.
2. [SILENT] Missing axis_id in defs silently skipped — Pure function, defensive design. AxisConfig validates consistency at load time. Silent skip is appropriate; logging would violate pure function contract.
3. [SILENT] Missing modifiers for defined axis silently skipped — Same rationale as above. AxisConfig validation prevents this in production.
4. [TEST] AC1/AC2 tests should use parametrize — Style preference, not quality issue. Explicit tests are readable.
5. [TEST] Out-of-range values untested — Pydantic AxisValue validates `Field(ge=0.0, le=1.0)` at construction. Cannot reach function with invalid values.
6. [TYPE] modifiers is stringly-typed dict instead of AxisConfig — Intentional decomposition for testability. Tests would need to construct full AxisConfig objects. Pure functions with primitive inputs are easier to test.
7. [TYPE] Thresholds should be a dataclass — Over-engineering for two constants in a 58-line module.
8. [TYPE] Three separate args instead of AxisConfig — Same rationale as #6. Pure function testability.
9. [TYPE] axis_id should be NewType — Over-engineering. No type checker in use would catch this.
10. [SIMPLE] _make_modifiers wrapper adds no value — Test readability helper, reduces line noise.
11. [SIMPLE] Marker tests could be collapsed — Test isolation is fine; each tests one structural property.
12. [DOC] Return value undocumented — The function docstring describes threshold behavior; return shape is clear from type annotation `-> str` and markers are documented in AC6.
13. [SIMPLE] Token budget test uses arbitrary 1.3x multiplier — Acknowledged as imprecise but serves as a smoke test. No real tokenizer available in test deps.
14. [TEST] Output ordering untested — Implementation iterates axis_values in order, which is Python list semantics. Implicit contract, not worth asserting.

**Deferred:**
1. [EDGE] Duplicate axis_id in axis_values — Low-priority edge case. No caller currently produces duplicates. Can address if needed.
2. [TEST] No test for duplicate axis_id — Deferred with finding above.

### Rule Compliance

**Python lang-review checklist (13 rules):**

| # | Rule | Instances | Status |
|---|------|-----------|--------|
| 1 | Silent exception swallowing | 0 | N/A — no try/except in diff |
| 2 | Mutable default arguments | 3 functions | PASS — no mutable defaults |
| 3 | Type annotation gaps | format_tone_context() | PASS — all params and return annotated |
| 4 | Logging coverage | 1 function | PASS — pure function, no error paths needing logging |
| 5 | Path handling | 0 | N/A — no path operations |
| 6 | Test quality | 20 tests | PASS — all have substantive assertions |
| 7 | Resource leaks | 0 | N/A — no resources opened |
| 8 | Unsafe deserialization | 0 | N/A — no deserialization |
| 9 | Async/await pitfalls | 0 | N/A — no async code |
| 10 | Import hygiene | 4 imports | PASS — explicit named imports, no star imports |
| 11 | Input validation | 1 boundary | PASS — Pydantic models validate at construction |
| 12 | Dependency hygiene | 0 | N/A — no dep changes |
| 13 | Fix-introduced regressions | 0 | N/A — new feature |

**SOUL.md rules:**
- Pure function: PASS — no side effects, deterministic, no LLM calls, no I/O
- format_trope_context pattern: PASS — HTML comment markers, [TONE] header, ### subsections

### Data Flow Trace

Input: `axis_values` (list of AxisValue with axis_id + float value) + `axis_defs` (list of AxisDefinition with id, name, poles) + `modifiers` (dict mapping axis_id → pole_name → text)

Flow: axis_values iterated → each axis_id looked up in defs_by_id → looked up in modifiers → pole names extracted from defn.poles → modifier text retrieved by pole name → threshold comparison selects text_a, text_b, or blend → section appended → sections joined → wrapped in markers

Output: `"<!-- START: tone -->\n[TONE]\n\n### {name}\n{modifier_text}\n\n...\n<!-- END: tone -->"` or `""`.

Safe because: all inputs are typed Pydantic models with validation. No mutation of inputs. String interpolation only with controlled data. Output is consumed by LLM prompt composer (story 26-4, not yet wired).

### Wiring Check

- `format_tone_context()` is a standalone pure function in `sidequest/genre/axes.py`. Not yet wired to orchestrator — that's story 26-4 (out of scope). No UI/backend connection to check.
- Imports: `AxisDefinition` and `AxisValue` from `sidequest.genre.models` — verified these exist at models.py:670 and models.py:691.

### Error Handling

- Empty inputs → empty string (axes.py:28). VERIFIED at tests lines 204-210.
- Unmatched axis_id → skipped via `continue` (axes.py:35-36). VERIFIED at test line 213.
- All sections empty after iteration → empty string (axes.py:53). Implicit in unmatched test.

### Security Analysis

[SEC] Clean — no security concerns. Pure function, no I/O, no shell, no deserialization. Output goes to LLM prompts from developer-controlled genre pack YAML. No tenant isolation concerns (CLI game).

### Hard Questions

- **Empty modifier text?** `axis_mods.get(pole_a, "")` returns "" if pole key missing. Produces degraded output. Mitigated by AxisConfig validation at load time. Finding #1/#9. MEDIUM.
- **Huge input?** 100 axes would produce long output exceeding token budget. No guard, but AC4 only requires budget for 4 axes. Acceptable.
- **Float precision?** 0.35 and 0.65 are exactly representable in IEEE 754. No precision issue.
- **Race conditions?** Pure function, no shared state. N/A.
- **Null inputs?** Python type system handles this — `None` would fail `not axis_values` check and return "".

### Devil's Advocate

Let me argue this code is broken.

The function's contract is a lie. It claims to compose tone context from axis values and definitions, but it silently swallows data. Pass it four axes where one has a typo in the modifiers dict — you get three sections, no error, no warning. The caller has no way to know that the "gravity" axis was silently dropped because someone typed "grim" as "grm" in the modifiers. The output looks valid. The prompt goes to the LLM. The LLM generates a session with no gravity guidance. Nobody notices until a player complains the tone is wrong.

"But AxisConfig validates at load time!" — yes, if you use AxisConfig. The function signature doesn't require it. It takes a raw `dict[str, dict[str, str]]`. Anyone can call it with arbitrary dicts that never passed validation. The test suite itself does exactly this — every test constructs raw dicts, proving the bypass path is the *intended* usage pattern.

The token budget test is a mirage. It uses `word_count * 1.3` as a token estimate with no empirical basis. Change the modifier text to include punctuation-heavy content (em-dashes, semicolons, quoted strings) and the actual token count diverges from the estimate. The test passes with its own fixture data but proves nothing about real genre pack content, where modifier text could be 200 words per pole.

The AC numbering mismatch between tests and story is a ticking time bomb. When AC4 fails in CI, the developer will look at story AC4 ("token budget"), but the failing test is about multi-axis composition. They'll waste time looking at the wrong thing.

The duplicate axis_id path is unguarded. If GameState has a bug that produces two AxisValue entries for the same axis (e.g., a save/load round-trip issue), the [TONE] block contains two identical sections. The LLM sees duplicate instructions, which at best wastes tokens and at worst creates contradictory guidance if values differ.

**Devil's Advocate assessment:** None of these arguments uncover a blocking issue. The silent-swallowing concern is mitigated by AxisConfig validation in the production path. The token test is imprecise but serves as a smoke test. The AC numbering is confusing but not broken. The duplicate-axis path is hypothetical. Code is not broken — but it has rough edges that merit polish.

### Challenge: VERIFIEDs vs Subagent Findings

- **Error handling VERIFIED (empty inputs)** — No subagent contradicted. Edge-hunter confirmed boundaries are tested. Compatible.
- **Pure function VERIFIED** — Rule-checker confirmed (rule 14), type-design confirmed. No contradiction.
- **Import hygiene VERIFIED** — Rule-checker passed (rule 10). However, `import pytest` is unused. This is not a rule violation (ruff didn't flag it, and unused test imports are common), but I note it as LOW finding #7.

## Design Deviations

None yet. Will log as implementation deviates from spec.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Reviewer (audit)
- **Function signature has 3 parameters, spec says 2:** Spec (Technical Requirements) says `format_tone_context(axis_values: list[AxisValue], axis_defs: list[AxisDefinition]) -> str`. Implementation adds a third parameter `modifiers: dict[str, dict[str, str]]`. This is necessary because axis modifier text is stored separately from AxisDefinition (in AxisConfig.modifiers), unlike TropeDefinition which carries its own narrative hints. Not documented by TEA/Dev. Severity: L — reasonable deviation, necessary for data model. → ✓ ACCEPTED by Reviewer: modifier text lives on AxisConfig, not AxisDefinition; third param is structurally necessary.
- **AC numbering reordered in tests:** Test file numbers AC4 as "multiple axes composed" and AC6 as "token budget", but story spec has AC4 = token budget and AC6 = pattern matching. Not documented by TEA/Dev. Severity: L — confusing but non-functional.

## Delivery Findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Reviewer (code review)
- **Improvement** (non-blocking): Stale "TDD RED" comment in test docstring should be updated post-implementation.
  Affects `tests/test_tone_context.py` (remove "TDD RED — all tests should fail until implementation exists" line).
  *Found by Reviewer during code review.*
- **Improvement** (non-blocking): AC numbering in test docstring doesn't match story spec numbering.
  Affects `tests/test_tone_context.py` (renumber AC references or add mapping note).
  *Found by Reviewer during code review.*
- **Gap** (non-blocking): No test coverage for empty/mismatched modifiers dict producing degraded output.
  Affects `tests/test_tone_context.py` (add tests for `modifiers={}` and mismatched pole keys).
  *Found by Reviewer during code review.*

## Reviewer Assessment

**Verdict:** APPROVED

**Summary:** An argument is a connected series of statements intended to establish a proposition — and this PR establishes its proposition convincingly. The implementation is a clean, correct, 58-line pure function with 20 passing tests across all 6 acceptance criteria. No Critical or High severity issues found.

**Findings summary:**
| Severity | Count | Details |
|----------|-------|---------|
| [MEDIUM] | 3 | Empty pole keys → degraded output (mitigated by AxisConfig validation), missing test for mismatched modifiers, AC numbering mismatch in test docstrings |
| [LOW] | 6 | Stale TDD RED comment, undocumented modifiers param, unused pytest import, duplicate 0.0/1.0 tests, empty modifiers dict untested, return value undocumented |

[EDGE] Empty modifier text path — mitigated by AxisConfig._validate_axes() at models.py:739-751. Confirmed medium, not blocking.
[SILENT] Silent continues for missing data — appropriate for pure function. Dismissed: AxisConfig validates upstream.
[TEST] Missing edge case tests (empty modifiers, mismatched poles) — confirmed medium. Non-blocking; defensive tests can be added later.
[DOC] Stale TDD RED comment and AC numbering mismatch — confirmed. Cosmetic.
[TYPE] Stringly-typed modifiers dict — dismissed. Intentional decomposition for testability.
[SEC] Clean — pure function, no security surface.
[SIMPLE] Minor test duplication — low severity, readable as-is.
[RULE] All 15 rules passed, 34 instances checked, 0 violations.

**Data flow traced:** axis_values → defs_by_id lookup → modifiers lookup → threshold comparison → section text → joined body → wrapped in markers → output string. Safe: typed Pydantic inputs, no mutation, controlled string interpolation.
**Pattern observed:** Follows format_trope_context() output pattern correctly — HTML comment markers, section header, ### subsections. axes.py:56-57.
**Error handling:** Empty inputs return "" (axes.py:28), unmatched axis_ids skipped (axes.py:35-36). Pure function, no exceptions to handle.

**Handoff:** To The Announcer (SM) for finish-story

## Sm Assessment

Story 26-3 composes tone context from axis values for prompt injection. Pure function, strongly testable — threshold interpolation at 0.35/0.65 boundaries with token budget constraint. Builds on completed 26-1 and 26-2. Ready for RED phase.