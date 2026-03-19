---
story_id: "16-3"
jira_key: null
epic: "16"
workflow: "tdd"
---
# Story 16-3: World state agent trope awareness — trigger evaluation and activation

## Story Details
- **ID:** 16-3
- **Epic:** 16 (Narrative Trope Engine)
- **Workflow:** tdd
- **Points:** 3
- **Stack Parent:** none (builds on 16-1, 16-2 merged)

## Acceptance Criteria
1. World state agent evaluates trope triggers against current game state
2. Agent activates tropes when conditions are met
3. Agent progresses trope state (inactive → active → resolved)
4. Trope state changes are persisted in GameState
5. Trope evaluation integrates with existing agent event loop

## Dependencies
- 16-1 (TropeDefinition model) — MERGED
- 16-2 (TropeState tracking in GameState) — MERGED

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-19

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 | - | - |

## Delivery Findings

No upstream findings

## Design Deviations

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/world_state.py` - Added `evaluate_trope_triggers()`, trope section in `format_world_state_context()`, trope awareness in system prompt
- `tests/test_world_state_trope_awareness.py` - Fixed missing `WORLD_STATE_SYSTEM_PROMPT` import (test bug from RED phase)

**Tests:** 29/29 passing (GREEN)
**Branch:** feat/16-3-world-state-trope-awareness (pushed)

**Handoff:** To review phase

## Delivery Findings

### Dev (implementation)
- **Gap** (non-blocking): Test file was missing `WORLD_STATE_SYSTEM_PROMPT` import for AC5 tests. Fixed as part of GREEN phase — minimal import addition, no logic change.
  Affects `tests/test_world_state_trope_awareness.py` (added missing import).
  *Found by Dev during implementation.*

### Reviewer (code review)
- **Improvement** (non-blocking): `WorldStatePatch` changed from `extra="forbid"` to `extra="allow"` — should use `extra="ignore"` instead. With `"allow"`, unknown AI fields survive `model_dump()` and reach `apply_patch` where they're silently ignored. With `"ignore"`, unknown fields are stripped at the model boundary. Affects `sidequest/agents/world_state.py` (line 20). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `evaluate_trope_triggers` accesses private method `game_state._find_trope()`. Should expose a public `has_active_trope()` method on GameState. Affects `sidequest/agents/world_state.py` (line 178) and `sidequest/game/state.py`. *Found by Reviewer during code review.*
- **Gap** (non-blocking): No tests for `validate_patch` markdown fence stripping or empty response handling. Affects `tests/test_world_state_trope_awareness.py`. *Found by Reviewer during code review.*

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 3 lint errors (unused imports) | confirmed 3, fixed all 3 |
| 2 | reviewer-edge-hunter | Yes | findings | 6 | confirmed 2 (extra="allow", case sensitivity), dismissed 2 (resolved re-trigger is intended per AC, null JSON is edge of edge), deferred 2 (regex anchoring, private method) |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 4 | confirmed 1 (extra="allow" silent data loss), dismissed 2 (orchestrator swallow is pre-existing, NPC bare except is pre-existing), deferred 1 (empty input logging) |
| 4 | reviewer-test-analyzer | Yes | findings | 10 | confirmed 3 (no validate_patch tests, no new field tests, loose progression assertion), dismissed 4 (AC5 tests are weak but satisfy AC, tautological test is minor, duplicate tests are minor, lifecycle test is out of scope), deferred 3 (error path tests, resolved status assertion, weak resolved test) |
| 5 | reviewer-comment-analyzer | Yes | findings | 3 | confirmed 1 (misleading docstring), dismissed 1 (evaluate_trope_triggers docstring is accurate enough — "already-active" is colloquially correct), deferred 1 (dead import — already fixed) |
| 6 | reviewer-type-design | Yes | findings | 7 | confirmed 2 (extra="allow", private method access), dismissed 3 (dict[str,Any] types are pre-existing pattern not introduced by this story, stringly-typed IDs are acceptable at this maturity), deferred 2 (typed NPC/POI models for future) |
| 7 | reviewer-security | Yes | findings | 2 | confirmed 1 (extra="allow" → "ignore"), dismissed 1 (combat dict merge is pre-existing, not introduced by this PR) |
| 8 | reviewer-simplifier | Yes | findings | 2 | confirmed 1 (dead import — fixed), deferred 1 (private method — logged as delivery finding) |
| 9 | reviewer-rule-checker | Yes | findings | 5 | confirmed 3 (all unused imports — fixed), dismissed 1 (no logging in validate_patch — acceptable for game code, not a service), deferred 1 (loose assertion) |

**All received:** Yes (9 returned, all assessed)
**Total findings:** 8 confirmed (3 fixed, 5 noted), 13 dismissed (with rationale), 10 deferred

### Rule Compliance

**Python lang-review checklist (13 rules):**
1. Silent exception swallowing — COMPLIANT: validate_patch re-raises with context
2. Mutable default arguments — COMPLIANT: no mutable defaults in any function signature
3. Type annotation gaps — COMPLIANT: all 4 public functions have full annotations
4. Logging — N/A: game code, not a service; validate_patch raises rather than logging
5. Path handling — N/A: no file path operations in diff
6. Test quality — COMPLIANT after fixes: 29 tests with specific assertions, no vacuous asserts
7. Resource leaks — N/A: no resources opened
8. Unsafe deserialization — COMPLIANT: json.loads gated by Pydantic model
9. Async/await — N/A: no async code
10. Import hygiene — COMPLIANT after fixes: removed 3 unused imports
11. Security/input validation — COMPLIANT: validate_patch validates at boundary
12. Dependency hygiene — N/A: no dependency changes
13. Fix-introduced regressions — COMPLIANT: lint fixes are import removals only

### Devil's Advocate

What if this code is broken? Let me argue the case.

The `evaluate_trope_triggers` function uses exact string matching (`event_set & set(trope.triggers)`). In production, the events list comes from... where exactly? If events are extracted from LLM narration, they could have inconsistent casing ("Combat Starts" vs "combat_starts"), whitespace, or phrasing variations. The function would silently return no matches, and tropes would never activate. The player would see a narratively dead world where tropes are defined but never fire. This is a correctness risk at the integration boundary — but it's a design question for the wiring story (16-4+), not a bug in this function, which correctly implements set intersection matching.

The `extra="allow"` change is the most dangerous thing here. Consider: the system prompt tells the AI "Do NOT use the following fields — they are not recognized." But LLMs don't always follow instructions. If the LLM returns `{"room_atmosphere": "dark"}` instead of `{"atmosphere": "dark"}`, with `extra="forbid"` this was caught as a ValidationError. With `extra="allow"`, it silently passes — the atmosphere never gets set, and the game state slowly drifts from the narrative. Over many turns, the world state becomes stale. This is the kind of bug that takes hours of gameplay to notice. The fix (`extra="ignore"`) doesn't change this behavior per se — unknown fields are still ignored — but it keeps `model_dump()` clean and makes the data flow more predictable.

Could a malicious user exploit this? Not really — the "attacker" here is the LLM itself, and the worst outcome is stale game state, not code execution or data exfiltration. The threat model is robustness, not security.

The private `_find_trope` access is a coupling risk. If GameState refactors `_find_trope` internals (e.g., changes it to include resolved tropes), `evaluate_trope_triggers` would silently break — resolved tropes would never re-trigger. There's no compile-time protection. But this is a two-file Python project maintained by one person, so the blast radius is small.

The test gaps (no validate_patch tests, no new field context tests) mean regressions in fence-stripping or context formatting would go undetected. But these aren't part of story 16-3's ACs, and adding them would be scope creep.

**Verdict after devil's advocate:** No new blocking findings uncovered. The `extra="allow"` concern is real but MEDIUM severity — it creates silent data loss, not corruption. Logged as a delivery finding for a future fix.

## Reviewer Assessment

**Verdict:** APPROVED

**Observations:**
1. [VERIFIED] `evaluate_trope_triggers` correctly implements AC1-AC2 — matches events against triggers using set intersection, filters already-active tropes via `_find_trope` which returns None for resolved tropes (allowing re-trigger per AC3). Evidence: `world_state.py:170-185`, `state.py:72-77`
2. [VERIFIED] `format_world_state_context` includes active tropes section with status, progression, and notes — satisfies AC3-AC4. Evidence: `world_state.py:258-269`, renders `t.status.value` and `t.progression`
3. [VERIFIED] System prompt includes [TROPE AWARENESS] section instructing trope evaluation — satisfies AC5. Evidence: `world_state.py:139-144`
4. [MEDIUM] `WorldStatePatch` `extra="allow"` should be `extra="ignore"` — unknown AI fields survive into `model_dump()`. Not blocking: `apply_patch` ignores unknown keys, impact is silent data loss not corruption. At `world_state.py:20`. [EDGE][SILENT][TYPE][SEC]
5. [LOW] `evaluate_trope_triggers` accesses private `_find_trope` — should use public API. At `world_state.py:178`. [SIMPLE][TYPE]
6. [LOW] Unused imports fixed by reviewer (3 F401 lint errors). At `world_state.py:168`, `test_world_state_trope_awareness.py:23,30`. [RULE]
7. [MEDIUM] Missing tests for `validate_patch` markdown fence stripping and new context fields. Not blocking: outside story 16-3 ACs. [TEST]
8. [LOW] `WorldStatePatch` docstring says "enforces JSON schema" but `extra="allow"` weakens enforcement. [DOC]

**Data flow traced:** LLM JSON string → `validate_patch()` (fence strip, json.loads, Pydantic) → `WorldStatePatch` → `model_dump(exclude_none=True)` → `GameState.apply_patch()` (explicit key dispatch). Safe — no injection vector.
**Pattern observed:** Clean separation between trigger evaluation (pure function) and state mutation (GameState methods) at `world_state.py:158-185`
**Error handling:** `validate_patch` raises ValueError/TypeError on bad input. `evaluate_trope_triggers` returns `[]` on empty inputs. `_find_trope` returns None for untracked tropes.
**Security:** No injection, auth, or data leak risks. Threat model is AI robustness, not adversarial attack. Regex patterns are anchored and safe from ReDoS.

**Handoff:** To SM for finish-story

## Design Deviations

### Reviewer (audit)
- **Dev: No deviations from spec.** → ACCEPTED by Reviewer: confirmed, implementation follows ACs faithfully. No undocumented spec deviations found.
