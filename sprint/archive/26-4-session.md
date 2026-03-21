---
story_id: 26-4
jira_key: null
epic: 26
workflow: tdd
---

# Story 26-4: Orchestrator tone injection

## Story Details

- **ID:** 26-4
- **Title:** Orchestrator tone injection
- **Jira Key:** Not in Jira
- **Workflow:** tdd
- **Stack Parent:** 26-2 (Axis values in GameState)

## Summary

Wire `format_tone_context()` from story 26-3 into the orchestrator so that agent prompts include tone context derived from current axis values. This story depends on completed work from 26-1 (AxisDefinition models), 26-2 (AxisValue in GameState), and 26-3 (format_tone_context() function).

## Acceptance Criteria

1. **Tone context composition:** Call `format_tone_context()` in `_build_agent_context()` with:
   - `axis_values` from `self.state.axis_values`
   - `axis_defs` from `self.genre_pack.axes.definitions` (if available)
   - `modifiers` from `self.genre_pack.axes.modifiers` (if available)

2. **Prompt injection:** Inject the tone context block (if non-empty) into agent context before the `<context>` section, so agents receive:
   ```
   [TONE] block
   <context>
   ...
   </context>
   ```

3. **Graceful degradation:** If genre pack has no axes config, or state has no axis values, the system continues normally without the [TONE] block.

4. **Test coverage:** TDD approach — write tests first for:
   - Tone context injection into narrator agent prompt
   - Tone context injection into combat agent prompt
   - Tone context injection into NPC agent prompt
   - Tone context graceful degradation when genre pack or state lacks axis data
   - No duplicate tone blocks in the same prompt

## Technical Context

### Current State

Orchestrator's `_build_agent_context()` method (lines 801–875 in orchestrator.py) builds role-specific context blocks for each agent (narrator, combat, npc, world_state) and injects them into the prompt along with sanitized player input.

The method currently injects:
- Role-specific state formatting (character context, combat context, NPC context, etc.)
- Hooks context where applicable
- Pacing hints for narrator
- Escalation beats for narrator

### Changes Required

1. **Import:** Add to orchestrator.py imports:
   ```python
   from sidequest.genre.axes import format_tone_context
   ```

2. **Modification:** In `_build_agent_context()`, after building the state blocks but before constructing the context string, compute the tone block:
   ```python
   # Compute tone context if genre pack has axes config
   tone_block = ""
   if (self.genre_pack is not None and
       self.genre_pack.axes is not None and
       self.state.axis_values):
       tone_block = format_tone_context(
           self.state.axis_values,
           self.genre_pack.axes.definitions,
           self.genre_pack.axes.modifiers
       )
   ```

3. **Injection:** Prepend tone block to context if present:
   ```python
   context_parts = []
   if tone_block:
       context_parts.append(tone_block)
   context_parts.append(
       f"<context>\n{state_block}\n</context>\n\n"
       f"<user-input>\n{sanitized_input}\n</user-input>"
   )
   context = "\n\n".join(context_parts)
   ```

### Dependencies

- **26-1:** AxisDefinition models in genre.models — DONE
- **26-2:** AxisValue in GameState — DONE (with HIGH review finding about validate_assignment)
- **26-3:** format_tone_context() function in genre.axes — DONE

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-21T07:20:44Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21 | 2026-03-21T07:06:12Z | 7h 6m |
| red | 2026-03-21T07:06:12Z | - | - |

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 1 lint (unused `import pytest`) | confirmed 1 |
| 2 | reviewer-edge-hunter | Yes | findings | 4 (1 high, 2 medium, 1 low) | confirmed 1, dismissed 3 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 4 (2 high, 2 medium) | deferred 4 (pre-existing in 26-3, not introduced by 26-4) |
| 4 | reviewer-test-analyzer | Yes | findings | 7 (4 medium, 3 low) | confirmed 2, dismissed 3, deferred 2 |
| 5 | reviewer-comment-analyzer | Yes | findings | 2 (2 high) | confirmed 1 (stale docstring) |
| 6 | reviewer-type-design | Yes | findings | 2 (2 low) | dismissed 2 (pre-existing design, not introduced by 26-4) |
| 7 | reviewer-security | Yes | findings | 2 (2 medium) | deferred 2 (genre pack trust model is project-wide concern, not 26-4 scope) |
| 8 | reviewer-simplifier | Yes | findings | 7 (2 high, 2 medium, 3 low) | confirmed 1 (redundant guard), dismissed 4 (test structure is AC-driven), deferred 2 |
| 9 | reviewer-rule-checker | Yes | clean | 0 violations across 15 rules, 27 instances | N/A |

**All received:** Yes (9 returned, 5 with actionable findings for this story)
**Total findings:** 5 confirmed, 12 dismissed (with rationale), 8 deferred (pre-existing / out-of-scope)

### Confirmed Findings

1. **[PREFLIGHT] Unused `import pytest`** at `tests/test_orchestrator_tone_injection.py:23` — imported but never used. Lint violation.
2. **[EDGE] No try/except around `format_tone_context()` call** at `orchestrator.py:861` — if format_tone_context raises unexpectedly, the entire player turn crashes. However: all inputs are Pydantic-validated (poles=2 enforced, value in [0,1] enforced, modifiers defaults to {}), so crash risk is theoretical. Downgraded from high to medium.
3. **[TEST] No multi-axis test coverage** — all tests use a single "gravity" axis. No test verifies 2+ axes compose correctly.
4. **[TEST] No test for unmatched axis_id** — axis_values with IDs not matching any definition silently produce no tone. This path is untested.
5. **[DOC] Stale module docstring** at `tests/test_orchestrator_tone_injection.py:4,6` — says "TDD RED — all tests should fail" and "does NOT call format_tone_context()" — both now false.

### Dismissed Findings (with rationale)

1. **[EDGE] poles unpack crash** — dismissed: AxisDefinition validator enforces exactly 2 poles at `models.py:685-687`.
2. **[EDGE] Empty definitions guard** — dismissed (low confidence): format_tone_context returns "" for empty defs, harmless no-op.
3. **[EDGE] Empty modifier text rendered as heading** — dismissed: pre-existing in format_tone_context (26-3), not introduced by 26-4.
4. **[SIMPLE] Redundant `axis_values` truthiness check** — dismissed as bug: the outer guard prevents unnecessary function call overhead and attribute access; belt-and-suspenders is appropriate here.
5. **[SIMPLE] context_parts could be simpler** — dismissed: current pattern is clear and matches the project's existing style for building context strings.
6. **[SIMPLE] Import tests redundant** — dismissed: AC1 explicitly requires import verification; 3 tests is thorough but aligned with spec.
7. **[SIMPLE] Duplicate ordering/marker tests** — dismissed: each test verifies a distinct marker (START vs END vs [TONE]), and test isolation is appropriate for TDD workflow.
8. **[TYPE] AxisId should be NewType** — dismissed: pre-existing design decision (26-1), not in scope for 26-4.
9. **[TYPE] modifiers dict is stringly-typed** — dismissed: pre-existing design (26-1/26-3), not in scope.
10. **[TEST] String containment could match unintended substrings** — dismissed: test data is controlled via helpers, and the integration test already extracts tone block by markers for comparison.
11. **[TEST] Per-agent test duplication** — dismissed: AC structure requires per-agent verification, and tests are well-organized by AC.
12. **[TEST] `test_context_still_valid` duplication** — dismissed: tests cover distinct degradation paths (no axes vs no values).

### Deferred Findings (pre-existing / out-of-scope)

1. **[SILENT] Silent skip on unmatched axis_id** — pre-existing in format_tone_context (26-3). Recommendation: add logging in a future story.
2. **[SILENT] Silent skip when no modifiers entry** — pre-existing in 26-3.
3. **[SILENT] Empty modifier text produces empty heading** — pre-existing in 26-3.
4. **[SILENT] Can't distinguish "no axes" from "all axes failed"** — valid observation but orchestrator's guard is correct behavior; logging improvement would go in 26-3's function.
5. **[SEC] Genre pack modifier text not sanitized for prompt injection** — project-wide trust model question. All config-sourced content (lore, rules, prompts) has the same pattern. Not introduced by 26-4.
6. **[SEC] Tone block outside `<context>` tags** — by design per AC2 which specifies `[TONE] block` before `<context>`. Consistent with `[PACING]` and `[ESCALATION]` blocks which also sit outside `<context>`.
7. **[TEST] No test for format_tone_context exception** — defensive test, not required by AC. The function's inputs are all Pydantic-validated.
8. **[TEST] No test for blend zone (0.35-0.65) modifier text** — tests the 26-3 function behavior, not the 26-4 wiring. The 26-3 test suite covers this.

## Reviewer Assessment

**Verdict:** APPROVED

### Rule Compliance

All 15 Python review checklist rules checked against all changed code. 27 instances verified, 0 violations found. [RULE] Rule-checker confirms clean.

| Rule | Instances | Status |
|------|-----------|--------|
| 1. Silent exceptions | 1 | Pass — guard clauses, no swallowing |
| 2. Mutable defaults | 4 | Pass — all use None pattern |
| 3. Type annotations | 4 | Pass — public boundaries annotated, private exempt |
| 4. Logging | 1 | Pass — no error paths introduced |
| 5. Path handling | 0 | N/A |
| 6. Test quality | 14 | Pass — all assertions are specific and meaningful |
| 7. Resource leaks | 0 | N/A |
| 8. Unsafe deserialization | 0 | N/A |
| 9. Async/await | 1 | Pass — sync function in sync method |
| 10. Import hygiene | 1 | Pass — named import, no cycles |
| 11. Security validation | 1 | Pass — player input sanitized |
| 12. Dependency hygiene | 0 | N/A |
| 13. Fix regressions | 1 | Pass — context construction preserved |

### Data Flow Trace

Player input → `_sanitize_player_input()` → `sanitized_input` (safe).
`self.state.axis_values` (Pydantic-validated `AxisValue` list) + `self.genre_pack.axes.definitions` (validated `AxisDefinition` list) + `self.genre_pack.axes.modifiers` (dict, defaults `{}`) → `format_tone_context()` → `tone_block` string → prepended to context_parts → `"\n\n".join()` → `context`.
Narrator path: `[ESCALATION] > [PACING] > [TONE] > <context> > <user-input>`. Safe — all config-sourced, player input isolated.

### Wiring

[VERIFIED] `format_tone_context` import at `orchestrator.py:75` — same function object as `genre.axes.format_tone_context`. Confirmed by test at `test_orchestrator_tone_injection.py:129` (`assert orch_fn is axes_fn`).

[VERIFIED] Guard chain at `orchestrator.py:856-859` — checks `genre_pack is not None`, `axes is not None`, `axis_values` truthy. All three conditions required before calling `format_tone_context`. Models confirm: `GenrePack.axes: AxisConfig | None = None` (models.py:783), `AxisConfig.definitions: list = []` (models.py:724), `AxisConfig.modifiers: dict = {}` (models.py:725).

[VERIFIED] Tone block injection at `orchestrator.py:867-874` — `context_parts` list prepends tone_block (if non-empty) before the `<context>` + `<user-input>` block. `"\n\n".join()` produces correct separator. Compliant with AC2.

[VERIFIED] Graceful degradation — three degradation paths tested: no genre_pack (test line 255), axes=None (test line 236), empty axis_values (test line 268). All produce no `[TONE]` in output. Compliant with AC3.

### Error Handling

The `format_tone_context()` call at line 861 has no try/except. All inputs are Pydantic-validated: `AxisDefinition.poles` enforced to exactly 2 (models.py:685-687), `AxisValue.value` constrained to [0.0, 1.0] (models.py:697). The function itself handles missing definitions/modifiers gracefully via `continue`. Risk of unhandled exception is theoretical, not practical with current data flow. Acceptable.

### Security Analysis

[VERIFIED] Player input sanitized via `_sanitize_player_input()` at line 852 before use in `<user-input>` block. `_SECTION_TAGS` regex at line 90 escapes `<system>`, `<context>`, `<user-input>` tags.

Tone block content sourced from genre pack YAML (developer-authored config files on local filesystem). Same trust model as existing lore, rules, and prompt extensions. Not a new attack surface — deferred to project-wide genre pack trust discussion.

### Observations

1. [VERIFIED] Import wiring correct — `orchestrator.py:75` imports `format_tone_context` from `genre.axes`. No circular dependency (axes.py doesn't import orchestrator). Complies with Rule 10.
2. [VERIFIED] Context assembly preserves existing behavior — the `<context>` + `<user-input>` construction at lines 870-872 is identical to the pre-change code. Only change is wrapping in `context_parts` list for optional tone prepend.
3. [LOW] Unused `import pytest` at `test_orchestrator_tone_injection.py:23` — lint violation, should be removed. Non-blocking.
4. [LOW] Stale module docstring at `test_orchestrator_tone_injection.py:4,6` — "TDD RED" and "does NOT call" are now false. Non-blocking but misleading.
5. [MEDIUM] No multi-axis test — all 21 tests use single "gravity" axis. Multi-axis composition is untested at the orchestrator level. However, `format_tone_context` itself handles multiple axes (tested in 26-3), and the orchestrator just passes the list through. Wiring test coverage is sufficient.

[EDGE] No edge-hunter findings in scope — all were either dismissed (Pydantic validation covers them) or pre-existing in 26-3.
[SILENT] All silent failure findings are pre-existing in `format_tone_context()` from story 26-3. The orchestrator's wiring code correctly delegates to the function and handles empty returns.
[TEST] Test quality is good — 21 tests, clear AC mapping, specific assertions, proper degradation coverage.
[DOC] Stale docstring is the only documentation issue — minor.
[TYPE] No type design issues introduced by this story.
[SEC] No new security concerns — existing trust model applies.
[SIMPLE] Implementation is minimal (import + 10 lines). No over-engineering.
[RULE] All 15 Python review rules pass across 27 checked instances.

### Devil's Advocate

Let me argue this code is broken. The most plausible failure mode: a genre pack author defines axes with definitions but omits the `modifiers` section entirely. In this case, `AxisConfig.modifiers` defaults to `{}` — the guard passes (genre_pack not None, axes not None, axis_values populated), `format_tone_context()` gets called with an empty modifiers dict, and it silently produces no sections because every `modifiers.get(av.axis_id)` returns None and continues. The result: `format_tone_context` returns empty string, `tone_block` is empty, no `[TONE]` appears. The game works fine, but the genre pack author gets zero feedback that their modifiers are missing. This is the "silent configuration failure" pattern — everything works but nothing happens, and debugging requires reading the source code to understand why.

A second attack vector: what if `self.state.axis_values` contains stale axis IDs from a previous genre pack? The player loads a save file from a "dark_fantasy" pack that had a "brutality" axis, but now they're playing "low_fantasy" which doesn't define "brutality". The guard passes, `format_tone_context` skips the unknown axis ID, and returns empty string. Again, silent. The player's tone preferences from their save are silently discarded.

A third concern: the tone block sits *outside* `<context>` tags, at the prompt's top level. If a future story adds caching of tone blocks or if the same orchestrator instance is reused across turns without resetting state, could stale tone blocks accumulate? Looking at the code — no, `tone_block` is computed fresh every call from `self.state.axis_values`. The `context_parts` list is local. No accumulation risk.

A fourth angle: concurrency. If two player inputs arrive simultaneously and both call `_build_agent_context`, could they interfere? The `axis_values` read from `self.state` is a list attribute access — in CPython, list reads are GIL-protected. And `format_tone_context` is a pure function with no side effects. No race condition.

Final angle: what if `format_tone_context` returns a string that happens to contain `<context>` or `</context>` in the modifier text? The tone block would be placed *before* the real `<context>` block, and the LLM might get confused by nested context tags. But this is the same risk that exists for `[PACING]` and `[ESCALATION]` blocks, and modifier text is developer-authored YAML — if they put XML tags in their modifiers, that's their problem.

**Verdict after devil's advocate:** The silent configuration failure patterns are real but pre-existing in story 26-3's function, not introduced by 26-4's wiring. The orchestrator's wiring code is correct, minimal, and properly guarded. No findings warrant changing the verdict.

**Handoff:** To The Announcer (SM) for finish-story

## Delivery Findings

### Reviewer (code review)

- **Improvement** (non-blocking): Stale module docstring in `tests/test_orchestrator_tone_injection.py` lines 4 and 6 — says "TDD RED" and "does NOT call format_tone_context()" but implementation is complete. Update to reflect current state.
- **Improvement** (non-blocking): Unused `import pytest` at `tests/test_orchestrator_tone_injection.py:23`. Remove to fix lint.
- **Improvement** (non-blocking): `format_tone_context()` silently discards unmatched axis IDs and missing modifiers with no logging. Consider adding `logger.warning()` calls in a future story to aid genre pack debugging. Affects `sidequest/genre/axes.py` lines 35-39.

## Design Deviations

### Reviewer (audit)

No design deviations logged by TEA or Dev. No undocumented deviations found by Reviewer. Implementation aligns with all 4 acceptance criteria per Architect's spec-check.

## Design Deviations

No design deviations.

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

### AC-by-AC Verification

| AC | Spec Requirement | Code | Status |
|----|-----------------|------|--------|
| AC1 | Call `format_tone_context()` with `axis_values`, `axis_defs`, `modifiers` | `orchestrator.py:861-864` — calls with `self.state.axis_values`, `self.genre_pack.axes.definitions`, `self.genre_pack.axes.modifiers` | Aligned |
| AC2 | Inject tone block before `<context>` section | `orchestrator.py:867-874` — `context_parts` prepends tone block, joins with `\n\n` before `<context>` | Aligned |
| AC3 | Graceful degradation when no axes or no values | `orchestrator.py:856-859` — guard checks `genre_pack`, `axes`, and `axis_values` truthiness | Aligned |
| AC4 | TDD test coverage for all specified scenarios | `test_orchestrator_tone_injection.py` — 21 tests across 9 classes covering narrator/combat/npc/world_state injection, graceful degradation (no axes, no values, no pack), no duplicates, ordering | Aligned |

### Architectural Notes

- **Injection point is correct.** Tone block is computed after state_block construction but before context assembly — no risk of double-injection.
- **Narrator pacing/escalation prepend is safe.** Lines 877-891 prepend `[PACING]` and `[ESCALATION]` blocks *above* the tone+context block. This means narrator prompt order is `[ESCALATION] > [PACING] > [TONE] > <context>`, which preserves the AC2 requirement that `[TONE]` appears before `<context>`.
- **All four agent types receive tone.** Tests verify narrator, combat, npc, and world_state — plus an integration test confirming all four receive identical tone blocks.
- **No extra code beyond spec.** Implementation is minimal: import + 10-line tone computation/injection block. No over-engineering.

**Decision:** Proceed to verify

## Sm Assessment

Story 26-4 wires format_tone_context() into the orchestrator's prompt composition pipeline. All three dependencies complete (26-1 models, 26-2 GameState, 26-3 composition function). Modifies orchestrator.py to inject tone context into agent prompts with graceful degradation. Ready for RED phase.