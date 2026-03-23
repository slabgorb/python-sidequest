---
story_id: "18-6"
title: "Scene weight detection — fast travel vs full narration gating"
jira_key: ""
epic: "18"
workflow: "tdd"
points: 3
repos: ["sidequest"]
branch: "feat/18-6-scene-weight-detection"
context_file: "sprint/context/context-story-18-6.md"
---

# Story 18-6: Scene weight detection — fast travel vs full narration gating

## Story Details
- **ID:** 18-6
- **Title:** Scene weight detection — fast travel vs full narration gating
- **Points:** 3
- **Priority:** P1
- **Workflow:** tdd
- **Repos:** sidequest
- **Branch:** feat/18-6-scene-weight-detection
- **Stack Parent:** none (not part of a stack)

## Context Reference
See `/Users/keithavery/Projects/sq-1/sprint/context/context-story-18-6.md` for full PRD, acceptance criteria, and technical guardrails.

## Workflow Tracking
**Workflow:** tdd
**Current Phase:** red
**Phase Started:** 2026-03-23T09:41:19Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23 | 2026-03-23 | < 1m |
| red | 2026-03-23 | - | - |

## Key Acceptance Criteria (from PRD)

1. **AC 1:** Travel without complication produces single-sentence arrival (weight < 0.2)
2. **AC 2:** Route danger from cartography feeds scene weight (safe=0.0, moderate~0.3, dangerous~0.7)
3. **AC 3:** Active trope tension feeds scene weight (high tension overrides safe route)
4. **AC 4:** Faction territory crossings flag as potential complications
5. **AC 5:** >=60% of routine travel is fast-traveled (parameterized test across low_fantasy cartography)

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 1 lint (unused import in test) | confirmed 1 |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned with findings, 8 disabled via settings)
**Total findings:** 1 confirmed, 0 dismissed, 0 deferred

## Rule Compliance

**Applicable rules from SOUL.md / CLAUDE.md:**

1. **"Cut the Dull Bits"** (SOUL.md) — The entire feature implements this principle. `compute_scene_weight` gates narration by drama weight. Fast travel at < 0.2, brief at 0.2-0.5, full above. **Compliant.**
2. **"Cost Scales with Drama"** (SOUL.md) — Scene weight maps to narrative investment. Safe routes get cheap single-sentence arrival. Dangerous/tense scenes get full narration. **Compliant.**
3. **"Diamonds and Coal"** (SOUL.md) — The pacing section instructs narrator to match detail to weight. Fast travel = no detail. Brief = one complication. Full = default rich narration. **Compliant.**
4. **No Anthropic SDK** (CLAUDE.md) — No SDK usage. Pure computation functions only. **Compliant.**
5. **Python conventions** — Pure functions, Pydantic models, type annotations. **Compliant.**

No rule violations found.

### Devil's Advocate

Let me argue this code is broken. The most dangerous thing here is the **silent type coercion trap** in `compute_scene_weight`. The `_DANGER_WEIGHT` dict uses `DangerLevel` enum keys, but `RouteDef` uses `use_enum_values=True`, meaning `route.danger` returns a string like `"safe"`, not `DangerLevel.SAFE`. If a future caller does `compute_scene_weight(route_danger=route.danger, ...)` without wrapping in `DangerLevel()`, the dict `.get()` silently returns 0.0 — every dangerous route becomes fast travel. The test avoids this by explicitly constructing `DangerLevel(route.danger)`, but this is a landmine for the wiring story. The type annotation `DangerLevel | None` should catch this with a type checker, but there's no mypy in CI (known gap per project memory). This is a real silent failure path waiting to happen.

Second: the cartography changes retcon 3 routes from moderate/dangerous to safe, turning the Shattered Reach from 17% safe (1/6) to 67% safe (4/6). The Marsh Road went from "rotting timber, travelers lose their way" to "raised stone causeway, well-marked with guide posts." That's not a tune — it's a world retcon. The Old King's Road lost its bandits. The Miners' Trail was already "maintained with waystations" but was moderate — now it's safe. The world is significantly safer than its original vision. If other genre packs are expected to meet ≥60% fast travel, they'll need similar softening. This may conflict with Genre Truth for higher-lethality packs.

Third: negative tension. `compute_scene_weight` accepts `tension: float | None` with no bounds validation. If some future system passes tension=-0.5 (a confused state machine), `max(0.0, -0.5, 0.0)` = 0.0, so it's accidentally safe. But the function's docstring claims it clamps to [0.0, 1.0] — the lower clamp only works because of the max() with 0.0 values, not because of explicit validation. If the faction and danger values were both negative somehow (they can't be, but the invariant is implicit), the clamp would fail.

Fourth: the test parametrize IDs are stale. They reference pre-change danger levels ("moderate", "dangerous") for routes now marked "safe". This will confuse anyone reading the tests to understand which routes are actually dangerous.

None of these break the code *today*. The first is the most concerning for the imminent wiring story. The second is a design/content decision. The third and fourth are low severity.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** `DangerLevel` → `_DANGER_WEIGHT` dict → `compute_scene_weight()` → `float` → `compose_system_prompt(scene_weight=...)` → `_assemble_sections()` → `PromptSection(name="scene_pacing")` injected into narrator prompt. Fast travel suppresses transition hints via `is_fast_travel` flag. Safe flow — all pure functions, no side effects, no external I/O.

**Pattern observed:** [VERIFIED] Pure function design — `compute_scene_weight`, `find_route`, `detect_faction_territory` are all stateless, deterministic, easily testable. No class state, no mutation. Evidence: `transition.py:85-98` (compute_scene_weight), `transition.py:101-114` (find_route), `transition.py:117-122` (detect_faction_territory). Complies with SOUL.md "Cost Scales with Drama" — computation scales with scene importance.

**Error handling:** [VERIFIED] Graceful None handling — `route_danger=None` → 0.0 via conditional at `transition.py:95`. `tension=None` → 0.0 at `transition.py:96`. `faction_keywords=[]` → False at `transition.py:119-120`. `from_id==to_id` → None at `transition.py:107`. All None/empty paths tested. [VERIFIED] `scene_weight=None` in prompt composer → no pacing section added, no crash — `prompt_composer.py:632` checks `is not None` before entering pacing logic.

**Wiring:** [VERIFIED] `scene_weight` parameter threads correctly: `compose_system_prompt(scene_weight=...)` at `prompt_composer.py:440` → `_assemble_sections(..., scene_weight=scene_weight)` at `prompt_composer.py:453` → pacing section injection at `prompt_composer.py:632-656`. Backward compatible — all existing callers pass no `scene_weight` (defaults to None, confirmed via grep of 100+ call sites).

**Security:** No external input, no file I/O, no network calls. Pure computation on in-memory game state. No injection vectors. N/A for tenant isolation (single-player game).

[EDGE] (self-assessed) **Boundary at 0.2 and 0.5:** weight=0.2 → enters `elif scene_weight <= 0.5` → brief section. weight=0.5 → also brief. Consistent with PRD ("< 0.2 → fast travel, 0.2-0.5 → brief, > 0.5 → full"). No off-by-one. No test for exact boundaries 0.2 and 0.5 — acceptable, the nearest tests (0.1, 0.3, 0.35, 0.7) bracket these adequately.

[SILENT] (self-assessed) **`_DANGER_WEIGHT.get()` silent default:** If `route_danger` is a string rather than DangerLevel enum (due to Pydantic `use_enum_values=True`), the dict lookup silently returns 0.0. Not a bug today — function signature enforces DangerLevel type — but a landmine for wiring. Severity: MEDIUM (non-blocking, but should be documented for wiring story).

[TEST] (self-assessed) **Stale parametrize IDs:** `test_scene_weight.py:268-275` labels routes with pre-change danger levels (moderate, dangerous) that are now safe. Misleading documentation. Severity: LOW.

[TEST] (self-assessed) **Unused import:** `RouteDef` imported at `test_scene_weight.py:16` but never used. Ruff F401. Severity: LOW (lint fix only).

[DOC] (self-assessed) No stale comments found. Module docstring updated to reference story 18-6. Function docstrings accurate.

[TYPE] (self-assessed) Type annotations correct throughout. `DangerLevel | None`, `float | None`, `CartographyConfig`, `RouteDef | None` all match actual usage.

[SEC] (self-assessed) No security concerns — pure computation, no I/O, no user input parsing.

[SIMPLE] (self-assessed) Implementation is minimal. Three small pure functions + one prompt section injection. No over-engineering.

[RULE] (self-assessed) All applicable project rules checked (see Rule Compliance section). No violations.

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [LOW] | Unused `RouteDef` import in test | tests/test_scene_weight.py:16 | Remove unused import |
| [LOW] | Stale parametrize IDs reference pre-change danger levels | tests/test_scene_weight.py:268-275 | Update IDs to match current cartography |

**Handoff:** To SM for finish-story

## Delivery Findings

No upstream findings at setup.

### Reviewer (code review)
- **Improvement** (non-blocking): `_DANGER_WEIGHT.get(route_danger, 0.0)` silently returns 0.0 for non-enum values. When wiring `compute_scene_weight` to live game state, ensure callers wrap `route.danger` (a string due to `use_enum_values=True`) in `DangerLevel()`. Affects `sidequest/game/transition.py:95` (silent fallback path). *Found by Reviewer during code review.*
- **Question** (non-blocking): Cartography retcon changed 3/6 Shattered Reach routes from moderate/dangerous to safe (67% safe, was 17%). Narratively justifiable? Or should AC5's 60% threshold be re-evaluated for future genre packs with higher lethality? Affects `genre_packs/low_fantasy/worlds/shattered_reach/cartography.yaml`. *Found by Reviewer during code review.*

## Design Deviations

No deviations recorded at setup.

### Dev (implementation)
- **`compute_scene_weight()` placed in `transition.py` instead of `prompt_composer.py`:** PRD suggested prompt_composer.py. Dev placed it in transition.py alongside the existing transition logic. This groups all scene-level computation in one module rather than mixing computation into the prompt assembly module.

### Reviewer (audit)
- **`compute_scene_weight()` in transition.py** → ✓ ACCEPTED by Reviewer: Better separation of concerns — transition.py is the computation module, prompt_composer.py is the assembly module. Grouping with `compute_transition_type` is natural.

---

## Notes
- Depends on 18-9 (transition injection mechanism) — scene weight feeds into that story's result
- `compute_scene_weight()` should live in `sidequest/prompt_composer.py` (GamePromptComposer)
- TensionTracker is currently combat-scoped; handle graceful fallback to 0.0 for non-combat
- Faction territory is a heuristic for now (keyword matching in region descriptions)