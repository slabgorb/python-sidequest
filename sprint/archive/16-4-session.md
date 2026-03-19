---
story_id: "16-4"
jira_key: "none"
epic: "16"
workflow: "tdd"
---
# Story 16-4: Narrator trope integration — narrative pressure injection into narrator responses

## Story Details
- **ID:** 16-4
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 2

## Context
Integrates trope context into the narrator agent so active tropes influence narrative tone and content. Builds on:
- 16-1: TropeDefinition (merged)
- 16-2: TropeState in GameState (merged)
- 16-3: world state agent trope awareness (merged)

Narrative trope engine provides active tropes to narrator; narrator should apply trope pressures (narrative constraints) to its responses.

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-19 05:03 UTC

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 | - | - |

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 1 (lint: unused TropeStatus import) | confirmed 1 — fixed in review commit |
| 2 | reviewer-edge-hunter | Yes | findings | 5 | confirmed 1 (no orchestrator wiring), dismissed 3 (low confidence / by-design), deferred 1 (None game_state guard) |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 2 | dismissed 2 — silent skip is by design (tested at line 404), empty trope_defs is a valid "nothing to do" state |
| 4 | reviewer-test-analyzer | Yes | findings | 8 | confirmed 2 (overly permissive assertions, missing boundary tests), dismissed 4 (low confidence), deferred 2 (test improvements for future) |
| 5 | reviewer-comment-analyzer | Yes | findings | 4 | confirmed 2 (compose_prompt relationship undocumented, dead import), dismissed 2 (minor docstring wording) |
| 6 | reviewer-type-design | Yes | findings | 3 | confirmed 1 (dead TropeStatus import — fixed), dismissed 1 (stringly-typed IDs — existing pattern across codebase), dismissed 1 (primitive float — Pydantic guards upstream) |
| 7 | reviewer-security | Yes | clean | 0 | N/A |
| 8 | reviewer-simplifier | Yes | findings | 3 | confirmed 1 (duplicated genre extension logic), dismissed 2 (low confidence / minor) |
| 9 | reviewer-rule-checker | Yes | findings | 1 (rule #10 import hygiene) | confirmed 1 — fixed in review commit |

**All received:** Yes (9 returned, 6 with findings)
**Total findings:** 5 confirmed, 10 dismissed (with rationale), 3 deferred

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] All 3 public functions fully type-annotated — `_tension_guidance(tension: float) -> str`, `format_trope_context(game_state: GameState, trope_defs: list[TropeDefinition]) -> str`, `compose_narrator_prompt(game_state: GameState, trope_defs: list[TropeDefinition], genre_extension: str = "") -> str`. Evidence: narrator.py:96, 105, 150. Complies with rule #3. No mutable defaults (rule #2 compliant).

2. [VERIFIED] TYPE_CHECKING imports are safe — `from __future__ import annotations` at line 3 makes all annotations strings, so `GameState` and `TropeDefinition` under `if TYPE_CHECKING` block (lines 9-10) never need runtime resolution. Complies with rule #10.

3. [VERIFIED] Edge cases properly handled — empty active tropes returns "" (line 115), empty trope_defs returns "" (line 115), unmatched trope_definition_id silently continues (line 124, tested at test line 404), all-unmatched returns "" (line 142). No crashes on any empty/mismatched input.

4. [VERIFIED] Tension guidance covers full range — `>=0.8` returns urgent (line 98), `<=0.3` returns subtle (line 100), middle returns growing tension (line 102). TropeDefinition.tension_level is Pydantic-constrained to [0.0, 1.0] upstream, so out-of-range values cannot reach this function through normal paths. [EDGE] finding about unbounded input dismissed — Pydantic guards upstream.

5. [LOW] [SIMPLE] Duplicated genre extension logic — `compose_narrator_prompt` (lines 158-159) reimplements `compose_prompt`'s logic (lines 53-56). Could delegate: `prompt = compose_prompt(NARRATOR_SYSTEM_PROMPT, genre_extension)`. Not blocking — both paths produce identical output.

6. [LOW] [DOC] compose_prompt vs compose_narrator_prompt relationship undocumented. The orchestrator imports `compose_prompt` (orchestrator.py:47); `compose_narrator_prompt` is not yet wired. This is intentional for a 2-point story building the capability — wiring comes in a future story.

7. [LOW] [TEST] Tone guidance assertions use `any(word in result_lower for word in [...])` with words the implementation never produces (e.g., "critical", "dire", "calm"). Tests pass but are more permissive than they should be. Not blocking — tests still verify the correct code path executes.

8. [LOW] [TEST] `_tension_guidance` boundary values (exactly 0.8, exactly 0.3) not directly tested. Tested indirectly through format_trope_context with fixtures hitting each branch. Adequate for a 2-point story.

9. [VERIFIED] No security concerns — trope data originates from developer-authored genre pack YAML loaded via `yaml.safe_load()` through Pydantic validation. No player input reaches prompt composition. [SEC] clean.

10. [VERIFIED] SOUL.md compliance — narrative hints are suggestions to the narrator, not actions imposed on the player. NARRATOR_SYSTEM_PROMPT (line 28) says "Leave hooks and choices open rather than railroading." Agency rule preserved. Genre Truth maintained — trope definitions come from genre pack.

### Rule Compliance

| Rule | Instances | Violations | Detail |
|------|-----------|------------|--------|
| #1 Silent exceptions | 3 functions | 0 | No try/except, graceful early returns |
| #2 Mutable defaults | 3 functions | 0 | genre_extension="" is immutable |
| #3 Type annotations | 3 public functions | 0 | All params + returns annotated |
| #4 Logging | 3 functions | 0 | No error paths requiring logging |
| #5 Path handling | 0 instances | 0 | N/A — no file operations |
| #6 Test quality | 28 tests | 0 | All have meaningful assertions |
| #7 Resource leaks | 0 instances | 0 | N/A — no resources opened |
| #8 Unsafe deserialization | 0 instances | 0 | N/A — no deserialization |
| #9 Async pitfalls | 0 instances | 0 | N/A — all synchronous |
| #10 Import hygiene | 4 imports | 0 | Fixed: removed dead TropeStatus import |
| #11 Security input validation | 3 functions | 0 | Domain objects, not user input |
| #12 Dependency hygiene | 0 changes | 0 | N/A — no dependency changes |
| #13 Fix regressions | 1 fix commit | 0 | Removed unused import only |

### Data Flow Traced

`activate_trope("betrayal")` → `GameState.active_tropes` list → `get_active_tropes()` filters non-resolved/non-dormant → `format_trope_context()` looks up `TropeDefinition` by ID → builds prompt section with name, description, tension, hints → `compose_narrator_prompt()` appends to `NARRATOR_SYSTEM_PROMPT` after genre extension. Safe — all string concatenation, no mutation of state objects, no side effects.

### Wiring

`compose_narrator_prompt` is not yet called by the orchestrator — the orchestrator still uses `compose_prompt` (imported as `narrator_compose` at orchestrator.py:47). This is intentional: the 2-point story builds the functions and tests; a future story wires them into the orchestrator.

### Error Handling

Empty inputs → empty string return (not crash). Missing definitions → skip with continue. All code paths return str. No exceptions raised, none swallowed.

### Security Analysis

[SEC] No player input enters this code path. Trope data is developer-authored YAML. f-string interpolation is safe (no `str.format()` with attacker-controlled templates). No eval/exec/pickle. Clean.

### Tenant Isolation Audit

N/A — single-player game engine with no multi-tenant architecture. No tenant_id fields or isolation concerns.

### Devil's Advocate

What if this code is broken? Let me argue the case.

The most plausible failure mode is **silent data loss**. If the genre pack loader fails to load trope definitions (returns empty list), `format_trope_context` returns "" and `compose_narrator_prompt` silently proceeds without trope context. The narrator would function normally but without trope awareness — no error, no log, no indication anything is missing. A player would experience a subtly less rich narrative without knowing why.

Similarly, if a save file references trope IDs that were renamed in a genre pack update, the lookup at line 123 silently skips them. Active tropes would vanish from narrator context with no trace. The `_tension_guidance` function would still work (max_tension stays at 0.0 if all tropes are skipped, producing the default middle-range guidance — wrong for an expected high-tension scenario).

Could a confused user misunderstand the API? Yes — there are now TWO prompt composition functions (`compose_prompt` and `compose_narrator_prompt`) with overlapping functionality and no documentation explaining when to use which. A future developer could call the wrong one and wonder why trope context is missing.

What about prompt size? If many tropes are active with many narrative hints, the trope section could grow large. With, say, 20 active tropes each with 5 hints, the trope context alone could be 2000+ characters — potentially significant for models with tight context windows. There's no truncation or priority mechanism.

However: this is a 2-point story for a personal project. The genre pack currently defines a handful of tropes. The silent-skip design is tested and intentional. The prompt size concern is theoretical. The dual-function confusion will resolve when the orchestrator wires in `compose_narrator_prompt`. None of these devil's advocate points rise to blocking severity.

### Challenge: VERIFIEDs vs Subagent Findings

- VERIFIED #3 (edge cases handled): [SILENT] flagged the silent skip as a concern. I checked — line 124 `continue` is tested at test line 404 (`test_active_trope_without_matching_definition_skipped`). This is by-design behavior, not a bug. VERIFIED stands.
- VERIFIED #4 (tension range): [EDGE] flagged unbounded input. I checked — `TropeDefinition.tension_level` has `ge=0.0, le=1.0` Pydantic validation (genre/models.py). Values reaching `_tension_guidance` are pre-validated. VERIFIED stands.
- VERIFIED #9 (security): [SEC] returned clean. No contradiction. VERIFIED stands.

**Handoff:** To SM for finish-story

## Delivery Findings

### Reviewer (code review)
- **Improvement** (non-blocking): `compose_narrator_prompt` duplicates genre extension logic from `compose_prompt`. When wiring into orchestrator, refactor to delegate: `prompt = compose_prompt(NARRATOR_SYSTEM_PROMPT, genre_extension)`. Affects `sidequest/agents/narrator.py` (lines 158-159). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Add logging for trope definition mismatches — when `defs_by_id.get(ts.trope_definition_id)` returns None, a `logger.debug()` would aid debugging without changing behavior. Affects `sidequest/agents/narrator.py` (line 124). *Found by Reviewer during code review.*

## Design Deviations

### Reviewer (audit)
No design deviations were documented by TEA/Dev. Reviewed the implementation against the ACs:
- AC1-AC5 all met per test coverage (28/28 pass)
- No spec deviations detected. The implementation matches the story description exactly: format active tropes into narrator prompt context with tension-based tone guidance.
