---
story_id: "23-10"
jira_key: ""
epic: "23"
workflow: "tdd"
---
# Story 23-10: Wire BeatFilter into render pipeline

## Story Details
- **ID:** 23-10
- **Jira Key:** (not yet assigned)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-21T10:55:25Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T10:32:33Z | 2026-03-21T10:33:10Z | 37s |
| red | 2026-03-21T10:33:10Z | 2026-03-21T10:37:58Z | 4m 48s |
| green | 2026-03-21T10:37:58Z | - | - |

## Acceptance Criteria

1. BeatFilter component exists and can process audio frame streams
2. BeatFilter is integrated into the orchestrator's render hot path
3. Beat detection output is available to narrative agents via game context
4. Tests verify beat detection triggers narrative timing cues
5. No regressions in existing renderer or TTS pipeline

## Delivery Findings

### TEA (test design)
- **Gap** (non-blocking): Session ACs reference "audio frame streams" and "narrative timing cues" (AC1, AC3, AC4), but the actual `BeatFilter` at `sidequest/renderer/beat_filter.py` is an image-generation gate (should_generate returns bool for render decisions), not an audio beat detector. Tests were written against the actual code semantics. Affects `.session/23-10-session.md` (AC wording should be clarified). *Found by TEA during test design.*

## Design Deviations

### TEA (test design)
- **Tests target image-render gating, not audio beat detection**
  - Spec source: session file, AC1/AC3/AC4
  - Spec text: "BeatFilter component exists and can process audio frame streams" / "beat detection triggers narrative timing cues"
  - Implementation: Tests verify `should_generate()` gates image render queue submission in `_bg_render()`
  - Rationale: The actual BeatFilter code at `sidequest/renderer/beat_filter.py` is an image-generation gate using text pattern matching, not an audio processor. Tests written to match the real code.
  - Severity: minor
  - Forward impact: none — Dev implements against the real BeatFilter API

## TEA Assessment

**Tests Required:** Yes
**Reason:** Wiring story — BeatFilter exists but is never called from orchestrator

**Test Files:**
- `tests/test_beatfilter_wiring.py` - BeatFilter render pipeline wiring tests

**Tests Written:** 20 tests covering 5 ACs
**Status:** RED (7 failing — ready for Dev)

| AC | Tests | Status |
|----|-------|--------|
| AC1: BeatFilter in Orchestrator | `test_orchestrator_imports_beat_filter`, `test_orchestrator_tracks_previous_location` | failing |
| AC2: should_generate gates render | `test_bg_render_calls_should_generate`, `test_bg_render_skips_when_should_generate_returns_false` | failing |
| AC3: Mundane skips render | `test_inventory_pickup_skips_render`, `test_equipment_management_skips_render`, `test_dialogue_heavy_text_skips_render`, `test_ordering_at_tavern_skips_render`, `test_empty_text_skips_render` | passing (should_generate already works) |
| AC4: Dramatic triggers render | `test_location_change_triggers_render`, `test_combat_triggers_render`, `test_npc_introduction_triggers_render`, `test_mysterious_stranger_triggers_render` | passing (should_generate already works) |
| AC5: No regressions | `test_bg_render_no_regression_when_queue_is_none`, `test_bg_render_submits_dramatic_cues`, `test_bg_render_skips_mundane_cues`, `test_bg_render_updates_previous_location` | 1 passing, 3 failing |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #6 test-quality | Self-check: all 20 tests have meaningful assertions | verified |
| #9 async-pitfalls | `test_bg_render_*` integration tests use proper async patterns | verified |

**Rules checked:** 2 of 13 applicable (remaining rules target implementation, not test code)
**Self-check:** 0 vacuous tests found

**Handoff:** To Dev (Bicycle Repair Man) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/orchestrator.py` - Import `should_generate`, add `_previous_location` tracking, gate `_bg_render()` with beat filter
- `tests/test_background_pipeline.py` - Add `_previous_location` to test fixture to fix regression from wiring

**Tests:** 20/20 passing (GREEN)
**Branch:** feat/23-10-wire-beatfilter-render (pushed)

**Handoff:** To review phase

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned (with known terminology deviation)
**Mismatches Found:** 1 (trivial)

- **AC3 wording uses audio terminology for image-render gate** (Ambiguous spec — Cosmetic, Trivial)
  - Spec: "Beat detection output is available to narrative agents via game context"
  - Code: `should_generate()` is a boolean render gate in `_bg_render()` — it filters image generation, not audio. It does not expose output to narrative agents; it prevents unnecessary renders.
  - Recommendation: A — Update spec. TEA already logged this deviation during test design. The code correctly implements the *intent* (render gating based on narrative significance). The AC language inherited audio-processing terminology from an earlier design that was never built. No code change needed.

**Gate:** `spec-check` passed (assessment_found: true, status: ready)
**Decision:** Proceed to verify phase

## Sm Assessment

**Story:** 23-10 — Wire BeatFilter into render pipeline
**Workflow:** tdd (phased)
**Routing:** TEA for RED phase

Setup complete. Branch `feat/23-10-wire-beatfilter-render` active. Epic 23 sweep — 3 done, 3 to go.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** Player input → `handle_player_input()` → `_bg_state_update()` (updates `self.state.location`) → `_bg_render(response)` → `should_generate(response, self.state, self._previous_location)` → if True: `scene_interpreter.interpret()` → `render_queue.submit()` → updates `_previous_location`. If False: updates `_previous_location` and returns early. State update runs before render in both sync and async paths, so `self.state.location` is always current when the filter runs. Safe.

**Pattern observed:** Conservative gate pattern — `should_generate` defaults to `False`, only allowing renders for known dramatic triggers (location change, combat, NPC intro). Consistent with existing background pipeline error isolation pattern at `orchestrator.py:1003`.

**Error handling:** `should_generate` cannot raise under normal conditions (`state.combat` defaults to `CombatState()`, `state.location` defaults to `""`). If it somehow did, the existing `except Exception` at `orchestrator.py:1003` catches and logs a warning — matching the pre-existing pattern for `scene_interpreter` and `render_queue` failures.

**Security:** Clean. No injection vectors, no external input reaches `should_generate` unsanitized. Regex patterns operate on AI-generated narrative text only.

**Tests:** 20/20 pass. 10 pre-existing failures in `test_background_pipeline.py` confirmed on develop (unrelated `pacing_telemetry` attribute). No new regressions.

**Observations:**

| Severity | Issue | Location | Action |
|----------|-------|----------|--------|
| [MEDIUM] | `_previous_location` not updated on exception path — if `interpret()` or `submit()` raises, next turn sees stale location, may trigger spurious render | `orchestrator.py:1002-1003` | Non-blocking. Impact: one extra unnecessary render on next turn. Fix with `finally` block in a follow-up. |
| [MEDIUM] | First-turn render may be suppressed when `_previous_location=None` and no NPC intro/combat — existing `should_generate` behavior, not a wiring bug | `beat_filter.py:44` | Out of scope for this wiring PR. Log as future enhancement. |
| [MEDIUM] | Default-False return suppresses novel dramatic content (e.g., "The castle explodes") that doesn't match keyword patterns | `beat_filter.py:64` | Pre-existing `beat_filter` design limitation. Out of scope. |
| [MEDIUM] | No test for `_previous_location` update on the skip path (when `should_generate` returns False) | `test_beatfilter_wiring.py` | Non-blocking test gap. |
| [LOW] | Test module docstring says "TDD RED — all tests should fail" — stale after implementation | `test_beatfilter_wiring.py:3` | Cosmetic. |
| [LOW] | 4 tests use `inspect.getsource()` to grep source code for strings — brittle, redundant with integration tests | `test_beatfilter_wiring.py:68-115` | Non-blocking. Integration tests already cover this. |
| [LOW] | `_bg_render` docstring ("emit StageCues to render queue") doesn't mention filtering gate | `orchestrator.py:990` | Cosmetic. |

**Deviation Audit:**
- TEA deviation (audio terminology vs image-render gate): **ACCEPTED** — Architect already stamped. Code implements correct intent; AC wording inherited from earlier design. No code change needed.

**Subagent findings incorporated:** 8/8 specialists reported. Security clean. Type contracts valid (function signature matches call site). No silent failures beyond the pre-existing `except Exception` pattern. Complexity is appropriate — 6 lines of implementation for a gate+tracking wiring.

**Handoff:** To SM for finish-story

### Reviewer (code review)
- **Improvement** (non-blocking): `_previous_location` should be updated in a `finally` block so exception paths don't leave stale location state. Affects `sidequest/orchestrator.py:1002` (move assignment into finally). *Found by Reviewer during code review.*
- **Gap** (non-blocking): `should_generate` default-False return means novel dramatic visuals without keyword matches are suppressed. Consider a positive-match pattern for action/visual keywords in a future story. Affects `sidequest/renderer/beat_filter.py:64` (add dramatic-action patterns or invert default). *Found by Reviewer during code review.*