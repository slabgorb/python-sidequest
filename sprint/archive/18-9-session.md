---
story_id: "18-9"
jira_key: ""
epic: ""
workflow: "tdd"
---

# Story 18-9: Narrator transition prompt injection — film grammar in system prompt

## Story Details
- **ID:** 18-9
- **Title:** Narrator transition prompt injection — film grammar in system prompt
- **Points:** 2
- **Workflow:** tdd
- **Jira Key:** (N/A - personal project)
- **Repos:** sidequest
- **Branch:** feat/18-9-narrator-transition-injection
- **Context:** sprint/context/context-story-18-9.md

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T09:20:16Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| red   | 2026-03-23 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings yet.

### Reviewer (code review)
- **Improvement** (non-blocking): `transition_hints` accessed via `getattr` on `extra="allow"` model has no runtime type validation. If a genre pack YAML has `transition_hints: "string"` instead of a dict, it would throw `AttributeError` at prompt composition time. Affects `sidequest/prompt_composer.py:631` (consider `isinstance` guard or explicit Pydantic field in future). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Orchestrator at `sidequest/orchestrator.py:378` does not yet pass `scene_context` to `compose_system_prompt()`. Production wiring deferred to 18-5/18-6 by design, but worth tracking. *Found by Reviewer during code review.*

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No deviations yet.

### Reviewer (audit)
- No deviations logged by TEA/Dev. No undocumented deviations found by Reviewer — implementation matches spec exactly.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none — 49/49 tests pass, ruff clean, 61/61 existing composer tests pass | N/A |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned, 8 disabled)
**Total findings:** 0 confirmed, 0 dismissed, 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] `compute_transition_type()` is pure with correct priority chain — `sidequest/game/transition.py:39-66`: session_start → time_skip → tension delta → none. Deterministic, no side effects. Same-input-same-output confirmed by test. Complies with SOUL.md principle "Cost Scales with Drama" — cheap when no signal, richer when drama warrants.

2. [VERIFIED] Transition section placed in LATE zone between `active_character` and `output_format` — `sidequest/prompt_composer.py:625-640`: Correct zone for per-turn contextual state with high attention weight. The `if agent_name == "narrator"` guard at line 626 ensures no leakage to combat/npc/world_state agents. Confirmed by test `test_transition_section_narrator_only`.

3. [VERIFIED] Genre pack `extra="allow"` pattern is correct — `sidequest/genre/models.py:180`: `PromptExtensions` has `ConfigDict(extra="allow")`, so `transition_hints` dict from YAML survives loading without model changes. Access via `getattr(self._genre_pack.prompts, "transition_hints", None) or {}` at `prompt_composer.py:631` safely handles missing hints. Genre loader at `loader.py:39` maps `prompts.yaml` → `PromptExtensions`.

4. [VERIFIED] Backward compatibility preserved — `compose_system_prompt()` signature at `prompt_composer.py:434-439` adds `scene_context: SceneContext | None = None` as optional parameter. All existing callers (orchestrator.py:378, all 61 existing tests) omit it, defaulting to `None`, which skips transition injection entirely. Zero regressions confirmed.

5. [VERIFIED] All 5 genre packs have complete `transition_hints` — each pack has 6 entries (smash_cut, dissolve, match_cut, fade_to_black, cold_open, montage) with genre-voiced prose. Validated by parametrized tests across all slugs. Content quality is high — pulp_noir reads noir, neon_dystopia reads cyberpunk, etc.

6. [LOW] `FADE_TO_BLACK` and `MATCH_CUT` are defined in `TransitionType` enum but never returned by `compute_transition_type()` — `transition.py:19-20`. These are placeholder members for 18-5 expansion. Genre packs already have hints for them. Not a bug — documented as by-design for the foundation story.

7. [VERIFIED] `_TENSION_THRESHOLD = 0.4` boundary behavior — `transition.py:36,60,64`: `delta <= -0.4` → dissolve, `delta >= 0.4` → smash_cut. Exact threshold values are deterministic. Edge case: `0.0 or 0.0` evaluates to `0.0` (correct for current_tension fallback at line 58).

### Data Flow Traced
`SceneContext(previous_tension, current_tension, time_skip, is_session_start)` → `compute_transition_type()` → `TransitionType` enum → `prompt_composer._assemble_sections()` checks `agent_name == "narrator"` and `transition_type != NONE` → creates `PromptSection(name="transition_hint", zone=LATE)` with `[TRANSITION: {type}]\n{genre_hint}` content → registered in manifest, serialized into `<section>` XML.

Safe because: pure function with no external I/O, no user input in the data path, no string interpolation vulnerabilities (transition type comes from enum values only, genre hint comes from trusted YAML).

### Wiring
- UI→backend: `scene_context` parameter added to `compose_system_prompt()` but **not yet wired** in `orchestrator.py:378`. This is by design — 18-9 builds the mechanism, 18-5/18-6 wire production callers. The optional parameter ensures no breakage.
- Genre pack YAML → Pydantic model → prompt section: full path verified through `extra="allow"` + `getattr`.

### Error Handling
- `scene_context is None` → no transition section (safe fallback)
- `previous_tension is None` → returns `TransitionType.NONE` (safe fallback at line 55-56)
- `current_tension is None` → treated as 0.0 via `or 0.0` (correct)
- Missing genre pack → `genre_hint = ""` → section has only `[TRANSITION: type]` (graceful degradation)
- Missing hint key for transition type → `hints.get(type.value, "")` returns empty string → section omits genre text (graceful)

### Security Analysis
- No user input enters the transition pipeline — all inputs come from game state (trusted internal data)
- No injection risk — transition type is an enum member, genre hints are from packaged YAML
- No auth/tenant concerns — single-player game state
- [SEC] N/A — no security surface in this change
- [EDGE] N/A (disabled)
- [SILENT] N/A (disabled)
- [TEST] N/A (disabled)
- [DOC] N/A (disabled)
- [TYPE] N/A (disabled)
- [SIMPLE] N/A (disabled)
- [RULE] N/A (disabled)

### Rule Compliance

**Python review checklist (13 checks):**
1. Silent exceptions: No try/except in changed code. PASS.
2. Mutable defaults: No mutable defaults. `scene_context: SceneContext | None = None` is immutable. PASS.
3. Type annotations: `compute_transition_type(ctx: SceneContext) -> TransitionType` fully annotated. `compose_system_prompt` and `_assemble_sections` parameter and return types annotated. PASS.
4. Logging: No logging in changed code (pure function + section builder). No error paths to log. PASS.
5. Path handling: No path manipulation in changed code. Test file uses `pathlib.Path` with `encoding="utf-8"`. PASS.
6. Test quality: 49 tests with specific value assertions. No vacuous `assert True`. Parametrized tests cover all 5 genre slugs across 4 check types. PASS.
7. Resource leaks: Test file uses `with open(...)` for YAML reads. No raw `open()`. PASS.
8. Unsafe deserialization: Test uses `yaml.safe_load()`. No pickle/eval. PASS.
9. Async pitfalls: No async code in changes. PASS.
10. Import hygiene: No star imports. `from __future__ import annotations` present. `TYPE_CHECKING` used correctly in prompt_composer.py. PASS.
11. Input validation: No user input boundaries in changed code. PASS.
12. Dependency hygiene: No new dependencies added. PASS.
13. Fix-introduced regressions: N/A — no fix commits. PASS.

**SOUL.md compliance:**
- Agency: Transition hints guide narrator prose, not player actions. COMPLIANT.
- Genre Truth: Genre-specific hints respect each pack's tone. COMPLIANT.
- Cost Scales with Drama: Transition computed only when scene_context provided; `none` type skips section entirely. COMPLIANT.
- Cut the Dull Bits: `none` default means no unnecessary transition guidance for mundane scene changes. COMPLIANT.

### Devil's Advocate

Let me argue this code is broken.

**The `getattr` approach is a ticking time bomb.** `transition_hints` lives as an untyped extra field on `PromptExtensions`. Nothing prevents a genre pack author from writing `transition_hints: "just a string"` instead of a dict, or `transition_hints: [list, of, things]`. The `or {}` fallback at line 631 handles `None` but not a non-dict truthy value. If someone puts `transition_hints: "oops"`, then `hints.get(transition_type.value, "")` would throw `AttributeError` because strings don't have `.get()`. The tests construct `PromptExtensions(transition_hints={...})` directly and validate YAML structure separately, but there's no runtime schema validation on the loaded field type.

**Counter-argument:** This is mitigated by: (1) the YAML validation tests parametrized across all 5 packs that verify the field is a dict with correct keys, (2) genre packs are authored by the dev team not end users, (3) `extra="allow"` is the established pattern for extending genre pack models without schema churn. The risk is real but LOW severity — it would only manifest if someone manually corrupts a YAML file, and the test suite catches it.

**Unused enum members create false expectations.** `FADE_TO_BLACK` and `MATCH_CUT` exist in the enum and in all 5 genre packs' hints, but no code path ever produces them. A developer reading the enum might expect them to fire. Worse, a test asserts `result in {MONTAGE, FADE_TO_BLACK}` for time_skip, but the implementation ONLY returns `MONTAGE`. The test passes because `MONTAGE` is in the set, but it gives the false impression that `FADE_TO_BLACK` is a possible output. This is technically correct but semantically misleading.

**Counter-argument:** The story context explicitly says "18-5 will refine and expand the transition vocabulary; 18-9 establishes the mechanism with a minimal but functional set." The enum is intentionally designed for extension. The test's `in {A, B}` pattern is forward-compatible — when 18-5 adds richer selection logic, the tests still pass.

**No integration test for the YAML→model→prompt path.** The tests validate YAML structure (AC3) and prompt injection (AC2) separately, but no test loads a real genre pack through `GenrePackLoader` and verifies the transition hint appears in the prompt. If the loader silently drops extra fields (which it shouldn't with `extra="allow"`, but...), this gap would hide the bug.

**Counter-argument:** The `extra="allow"` contract is well-established in this codebase — multiple other extra fields already rely on it. Adding a loader integration test would be nice but is not required for a 2-point foundation story.

**None of these break the code today.** The devil's advocate found LOW-severity design observations, not bugs. The implementation is sound, minimal, and correctly scoped for a foundation story.

### Pattern Observed
Good pattern: Pure function `compute_transition_type()` with clear priority chain and dataclass input at `sidequest/game/transition.py:39`. Easy to test, easy to extend. This is exactly how SOUL.md's "Cost Scales with Drama" should work in code.

**Handoff:** To SM (Captain Carrot) for finish-story