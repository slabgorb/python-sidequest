---
story_id: "21-6"
jira_key: "none"
epic: "21"
workflow: "2party-tdd"
---
# Story 21-6: Deepening prompts — CharacterCreationDM follow-up questions

## Story Details
- **ID:** 21-6
- **Jira Key:** none
- **Workflow:** 2party-tdd
- **Stack Parent:** none

## Story Context

This story adds follow-up deepening questions to the character creation flow. After a player picks a choice or submits freeform text, if the scene has a `hook_prompt`, present it as a follow-up before advancing. The player's answer appends detail to the existing hook.

**Key Requirements:**
1. Add `AWAITING_FOLLOWUP` state to `CharacterCreationDM`
2. When a hook_prompt is present in the scene, capture it as a follow-up question
3. Player's answer appends detail to the existing hook (expand text, don't replace)
4. Maintain state machine consistency during followup transitions
5. Update character with deepened hook before advancing to next scene

**Acceptance Criteria:**
- CharacterCreationDM has AWAITING_FOLLOWUP state with proper transitions
- hook_prompt is presented after player input when scene.hook_prompt exists
- Player's followup answer updates the hook text (append, preserve original intent)
- State transitions are tested (normal flow, followup flow, error cases)
- Backward compatible — scenes without hook_prompt work as before

## Workflow Tracking
**Workflow:** 2party-tdd
**Phase:** review-fix-tea
**Phase Started:** 2026-03-20T04:50:35Z
**Round-Trip Count:** 1

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20 | 2026-03-20T04:10:57Z | 4h 10m |
| red | 2026-03-20T04:10:57Z | 2026-03-20T04:25:00Z | ~15m |
| green | 2026-03-20T04:25:00Z | 2026-03-20T04:38:00Z | ~13m |
| review | 2026-03-20T04:38:00Z | 2026-03-20T04:44:50Z | 6m 50s |
| red | 2026-03-20T04:44:50Z | 2026-03-20T04:46:40Z | 1m 50s |
| green | 2026-03-20T04:46:40Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

### TEA (test design)
- No upstream findings during test design.

### TEA (test rework)
- No upstream findings during test rework.

### Reviewer (code review)

- **Gap** (blocking): `_validate_state_for_action` does not guard against `AWAITING_FOLLOWUP` state. `apply_choice`/`apply_freeform` can be called while awaiting a followup, double-applying effects to the same scene. Affects `sidequest/game/character_builder.py` (add AWAITING_FOLLOWUP to the state check at line 85-89). *Found by Reviewer during code review.*
- **Gap** (blocking): `apply_followup` silently discards followup text when no hook matches `scene.id`. The for-loop completes without `break`, the text is lost, and the state machine advances as if everything succeeded. Affects `sidequest/game/character_builder.py` (add for/else or sentinel check around line 299-302). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `revert_last_scene` does not account for `AWAITING_FOLLOWUP` state — the scene index hasn't advanced but input was already recorded, so revert would pop the wrong data. Affects `sidequest/game/character_builder.py` (line 174-217). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `apply_choice` docstring says "advance to the next scene" but now conditionally enters `AWAITING_FOLLOWUP` instead. Affects `sidequest/game/character_builder.py` (line 220). *Found by Reviewer during code review.*

## Sm Assessment

Story 21-6 adds deepening follow-up prompts to character creation. When a scene has a `hook_prompt` field (added in 21-5), the CharacterCreationDM presents it as a follow-up question after the player's initial choice. The answer enriches the existing narrative hook rather than replacing it. This is the authoring side of the hook pipeline — 21-5 added the schema, now we add the behavior.

**Routing:** TEA (Igor) for RED phase — write failing tests for the AWAITING_FOLLOWUP state and followup flow.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

### TEA (test design)
- No deviations from spec.

### TEA (test rework)
- No deviations from spec.

### Reviewer (audit)

No design deviations were logged by TEA or Dev. No undocumented deviations found by Reviewer — the implementation matches the spec.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none — 5513 tests green, lint clean, zero smells | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 7 findings | confirmed 3, dismissed 3 (low confidence), deferred 1 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 3 findings | confirmed 2, dismissed 1 (low — intentional ValueError fallthrough) |
| 4 | reviewer-test-analyzer | Yes | findings | 9 findings | confirmed 4, dismissed 3 (low/medium — OR assertions acceptable for freeform text), deferred 2 |
| 5 | reviewer-comment-analyzer | Yes | findings | 3 findings | confirmed 2, dismissed 1 (medium — module docstring story reference is convention) |
| 6 | reviewer-type-design | Yes | findings | 5 findings | confirmed 3, dismissed 1 (low — hook_prompt/hook_type coupling is pre-existing), deferred 1 |
| 7 | reviewer-security | Yes | findings | 2 findings | dismissed 2 (medium/low — prompt injection is self-targeted, length bounded by Discord 2000 char limit) |
| 8 | reviewer-simplifier | Yes | findings | 5 findings | confirmed 1, dismissed 3 (low — test helper duplication is acceptable, TestRuleEnforcement is harmless), deferred 1 |
| 9 | reviewer-rule-checker | Yes | findings | 2 findings (Rule 4: logging) | dismissed 2 (consistent with existing file patterns — no logger in character_builder.py, unused logger in character_create.py is pre-existing) |

**All received:** Yes (9 returned, 5 with actionable findings)
**Total findings:** 5 confirmed, 12 dismissed (with rationale), 4 deferred

## Reviewer Assessment

**Verdict:** REJECTED

### Confirmed Findings

| Severity | Issue | Location | Fix Required | Source |
|----------|-------|----------|--------------|--------|
| [HIGH] | `_validate_state_for_action` does not reject `AWAITING_FOLLOWUP` — `apply_choice`/`apply_freeform` can be called during followup, double-applying effects and corrupting state | `character_builder.py:85-89` | Add `if self.state == BuilderState.AWAITING_FOLLOWUP: raise InvalidChoiceError(...)` | [EDGE] [TYPE] [TEST] |
| [HIGH] | `apply_followup` silently discards followup text when no hook matches `scene.id` — for-loop completes without `break`, text lost, state advances as if succeeded | `character_builder.py:299-302` | Add `for/else` raising `InvalidChoiceError` when no hook found | [SILENT] [EDGE] [TYPE] |
| [MEDIUM] | `revert_last_scene` doesn't handle `AWAITING_FOLLOWUP` — scene index hasn't advanced but input already recorded, revert pops wrong data | `character_builder.py:174-181` | Add AWAITING_FOLLOWUP handling or block revert from this state | [EDGE] |
| [MEDIUM] | Missing test coverage: no test for apply_followup when no hook exists, no test for revert from AWAITING_FOLLOWUP, no test for apply_choice during AWAITING_FOLLOWUP | `tests/test_deepening_prompts.py` | Add negative/edge case tests for these 3 scenarios | [TEST] |
| [LOW] | `apply_choice` docstring says "advance to the next scene" but now conditionally enters AWAITING_FOLLOWUP | `character_builder.py:220` | Update docstring | [DOC] |

### Rule Compliance

Rules checked against all changed code:
- **Rule 1 (silent exceptions):** Compliant — no bare excepts, InvalidChoiceError raised appropriately
- **Rule 2 (mutable defaults):** Compliant — None sentinel pattern used correctly
- **Rule 3 (type annotations):** Compliant — all public methods fully annotated
- **Rule 4 (logging):** Pre-existing gap — `character_builder.py` has no logger, `character_create.py` logger unused. Not introduced by this PR.
- **Rule 5 (path handling):** N/A — no path operations
- **Rule 6 (test quality):** Compliant — no vacuous assertions found by rule-checker (test-analyzer found weak OR assertions but these are acceptable for freeform text content)
- **Rule 7 (resource leaks):** N/A — no resources opened
- **Rule 8 (unsafe deserialization):** Compliant — Pydantic constructors only
- **Rule 9 (async/await):** Compliant — all coroutines properly awaited
- **Rule 10 (import hygiene):** Compliant — explicit imports, no cycles
- **Rule 11 (input validation):** Compliant — empty input rejected at boundary
- **Rule 12 (dependency hygiene):** N/A — no dependency changes
- **Rule 13 (fix regressions):** Compliant — backward compatibility preserved
- **SOUL.md player agency:** Compliant — followup questions are open-ended, player controls content
- **SOUL.md tabletop first:** Compliant — mirrors tabletop DM probing technique

### Data Flow Traced

Player input → `handle_response` → `_handle_followup` (strips, validates non-empty) → `builder.apply_followup` (state check, scene check, hook mutation via f-string concat) → `_advance_scene` → `_after_advance` (presents next scene or name prompt). The flow is safe — input is stripped at boundary, state guards prevent misuse, and hook.text mutation is internal data not rendered as HTML/SQL.

### Wiring Check

`handle_response` at `character_create.py:127` correctly routes `AWAITING_FOLLOWUP` state to `_handle_followup`. The `_after_advance` method at line 164 correctly presents the `hook_prompt` when entering followup state. Both paths are accessible from the Discord DM entry point.

### Error Handling

- Empty input: Handled at `character_create.py:177` — user gets feedback message
- Wrong state: Guarded at `character_builder.py:291` — raises `InvalidChoiceError`
- No scene: Guarded at `character_builder.py:295` — raises `InvalidChoiceError`
- **Gap:** No hook matching scene — SILENTLY SUCCEEDS (the HIGH finding above)

### Security Analysis

No tenant isolation concerns (single-player flow). Prompt injection risk is self-targeted only (player injects into their own session's LLM prompts). Input length bounded by Discord's 2000-char message limit. No SQL, no HTML rendering, no file paths from user input.

### Hard Questions

- **What if a scene has `hook_prompt` but no `hook_type` and uses freeform?** `apply_freeform` creates no hook when `hook_type is None` (line 265-276), then sets `AWAITING_FOLLOWUP`. The followup text is silently discarded. This IS the silent failure finding.
- **What if the user sends whitespace-only input?** Handled — `_handle_followup` strips and rejects empty strings.
- **Race conditions?** Not applicable — single-user sequential DM flow, no concurrent access.

### Devil's Advocate

This code looks clean on the surface — tests pass, lint is green, the happy path works beautifully. But what happens when a genre pack author creates a scene with `hook_prompt: "What did you leave behind?"` but forgets to set `hook_type: "origin"`? The player picks freeform input. `apply_freeform` sees `hook_type is None`, creates zero hooks. Then it sees `hook_prompt` is truthy, enters `AWAITING_FOLLOWUP`. The DM dutifully asks "What did you leave behind?" The player pours their heart out about their grandmother's lullaby. `apply_followup` runs, iterates over hooks, finds nothing matching this scene, the `break` never fires, and the player's beautiful answer vanishes into the void. The state machine happily advances. The player never knows their answer was thrown away.

This isn't a theoretical edge case — it's a realistic genre pack authoring mistake. The `hook_prompt` and `hook_type` fields were added in separate stories (21-5 added the schema), and there's no model validator enforcing that `hook_prompt` requires `hook_type` or vice versa. A `model_validator` on `CharCreationScene` could catch this at pack-load time, but that's a separate improvement.

The second issue is the missing state guard. The `CharacterCreationDM` protects against this by checking `builder.state` before routing, but the `CharacterBuilder` itself doesn't prevent `apply_choice` from being called during `AWAITING_FOLLOWUP`. Anyone using the builder directly (tests, a future CLI, a different frontend) can corrupt the state machine by calling `apply_choice` without answering the followup first. The builder is a reusable component — it must enforce its own invariants.

These aren't nitpicks. They're state machine integrity violations. The builder's contract says "followup deepens the hook" — but sometimes it silently doesn't, and nothing stops you from bypassing it entirely.

### Challenge: VERIFIEDs vs Subagent Findings

- [VERIFIED] Empty input handling — evidence: `character_create.py:177` strips and rejects. No subagent contradicts. Compliant with Rule 11.
- [VERIFIED] State serialization roundtrip — evidence: `character_builder.py:418` serializes state value, line 439 restores via `BuilderState(data["state"])`. No subagent contradicts.
- [VERIFIED] Backward compatibility — evidence: `character_builder.py:242-245` falls through to `_advance_scene()` when no `hook_prompt`. Tests confirm in `TestBackwardCompatibility`. No subagent contradicts.
- Challenged: [EDGE] flagged `_validate_state_for_action` gap at `character_builder.py:85`. I verified this independently — confirmed, AWAITING_FOLLOWUP is NOT blocked. Added as HIGH finding.
- Challenged: [SILENT] flagged for-loop no-match at `character_builder.py:299`. I verified — confirmed, no `else` clause, text silently dropped. Added as HIGH finding.

**Handoff:** Back to Igor (TEA) for failing tests on the two HIGH findings, then Dev for fixes.

## Reviewer Re-Review (Round-Trip 1)

**Verdict:** APPROVED

### Findings Resolution

| Original Finding | Severity | Status | Evidence |
|-----------------|----------|--------|----------|
| `_validate_state_for_action` missing AWAITING_FOLLOWUP guard | HIGH | RESOLVED | `character_builder.py:90-91` — guard added, raises `InvalidChoiceError`. Tests: `test_apply_choice_rejected_during_awaiting_followup`, `test_apply_freeform_rejected_during_awaiting_followup`, `test_state_not_corrupted_by_rejected_choice_during_followup` |
| `apply_followup` silent data loss when no hook matches | HIGH | RESOLVED | `character_builder.py:307-317` — `matched` sentinel + `raise InvalidChoiceError` when no hook found. Tests: `test_apply_followup_raises_when_no_hook_matches`, `test_followup_text_not_silently_lost` |
| `revert_last_scene` AWAITING_FOLLOWUP handling | MEDIUM | RESOLVED | `character_builder.py:186-194` — branches on AWAITING_FOLLOWUP without decrementing index, falls through to revert hooks/input. Tests: `test_revert_from_awaiting_followup_returns_to_in_progress`, `test_revert_from_awaiting_followup_undoes_hooks` |
| Missing test coverage for edge cases | MEDIUM | RESOLVED | 7 new tests added covering all three scenarios |
| `apply_choice` docstring stale | LOW | OPEN | Not fixed — acceptable, does not block approval |

### Re-Review Verification

- [VERIFIED] State guard: `character_builder.py:90-91` raises `InvalidChoiceError("Must answer the followup question first.")` when `state == AWAITING_FOLLOWUP`. Blocks both `apply_choice` and `apply_freeform` via shared `_validate_state_for_action`.
- [VERIFIED] Silent failure fixed: `character_builder.py:307` sets `matched = False`, line 311 sets `matched = True` on hit, line 314-317 raises when `not matched`. The for-loop can no longer silently discard text.
- [VERIFIED] Revert handling: `character_builder.py:186-194` correctly branches — AWAITING_FOLLOWUP sets state to IN_PROGRESS without decrementing index (since index hasn't advanced), then falls through to pop hooks and input tracking.
- [VERIFIED] Tests: 28/28 passing. 7 new tests specifically target the three reviewer findings with meaningful assertions (pytest.raises for errors, state checks, hook count checks).
- [VERIFIED] No regressions: All 21 original tests still pass. Fix did not break backward compatibility.

### Rule #13 (Fix-Introduced Regressions) Re-Scan

- `_validate_state_for_action` fix: Catches too broadly? No — only blocks AWAITING_FOLLOWUP, existing IDLE/COMPLETE guards unchanged.
- `apply_followup` sentinel: Could raise false positive? No — `matched` is only True when `hook.source_scene == scene.id` matches, which is the exact condition that means data was preserved.
- `revert_last_scene` branching: Could it break normal revert? No — the `else` branch preserves the original decrement-and-revert logic for all other states.

**Data flow traced:** Player input → `_handle_followup` → `apply_followup` → state guard ✓ → scene guard ✓ → hook-match-or-raise ✓ → advance. No silent failures remain on any path.
**Pattern observed:** Good defensive coding — sentinel flag with explicit error on no-match at `character_builder.py:307-317`.
**Error handling:** All error paths now raise explicitly. Empty input caught at DM layer. State violations caught at builder layer. Missing hooks caught at builder layer.

**Handoff:** To Captain Carrot (SM) for finish-story.

## TEA Assessment (Rework)

**Phase:** review-fix-tea (round-trip 1)
**Status:** RED (6 new failing tests, 22 existing tests pass)

**Test Files:**
- `tests/test_deepening_prompts.py` — 28 total tests (21 original + 7 rework)

**New Tests Written:** 7 tests covering reviewer findings

| Reviewer Finding | Tests | Status |
|-----------------|-------|--------|
| HIGH: _validate_state_for_action missing AWAITING_FOLLOWUP guard | 3 tests (apply_choice rejected, apply_freeform rejected, state not corrupted) | failing |
| HIGH: apply_followup silently discards text when no hook matches | 2 tests (raises when no hook, text actually appended) | 1 failing, 1 passing |
| MEDIUM: revert_last_scene during AWAITING_FOLLOWUP | 2 tests (returns to IN_PROGRESS, undoes hooks) | failing |

**Self-check:** 0 vacuous tests found in new tests

**Handoff:** To Dev (Ponder Stibbons) for fixes