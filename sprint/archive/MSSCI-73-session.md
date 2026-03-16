---
story_id: "7-3"
jira_key: "MSSCI-73"
epic: "MSSCI-7"
workflow: "tdd"
---
# Story 7-3: World state structured output — json-schema for reliable JSON patches

## Story Details
- **ID:** 7-3
- **Jira Key:** MSSCI-73
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 2

## Story Context
The world state agent currently outputs freeform text that the orchestrator attempts to parse as JSON. This is unreliable and error-prone. This story wires structured output (json-schema) to the world_state agent so it returns reliable JSON patches instead of unvalidated text.

### Key Files
- `sidequest/agents/world_state.py` — world state agent with system prompt
- `sidequest/game/state.py` — GameState with apply_patch method
- `sidequest/orchestrator.py` — Orchestrator._apply_state_update parses raw JSON from world_state agent

### Acceptance Criteria
- AC1: World state agent returns structured JSON patches (not freeform text)
- AC2: JSON schema validates the patch format before applying
- AC3: Invalid patches are rejected gracefully
- AC4: Orchestrator uses structured output for state updates

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-16T09:33:14Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T09:21:20Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/world_state.py` - Added WorldStatePatch Pydantic model with extra="forbid", validate_patch function, updated system prompt to reference structured schema
- `sidequest/orchestrator.py` - Imported validate_patch, updated _apply_state_update to validate before applying

**Tests:** 42/42 passing (GREEN)
**Branch:** feat/7-3-world-state-structured-output (pushed)

**Handoff:** To next phase (verify or review)

## Delivery Findings

<!-- Dev findings below -->

### Dev (implementation)
- No upstream findings during implementation.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story adds new structured output model and validation — needs comprehensive coverage.

**Test Files:**
- `tests/test_world_state_structured.py` — All structured output tests for story 7-3

**Tests Written:** 42 tests covering 4 ACs
- AC1 (WorldStatePatch model): 14 tests — model fields, serialization, JSON schema
- AC2 (validate_patch function): 10 tests — valid input, type rejection, raw JSON string
- AC3 (invalid patch rejection): 7 tests — malformed JSON, wrong types, non-dict input
- AC4 (orchestrator integration): 6 tests — validate before apply, import check, prompt update
- Round-trip integration: 5 tests — validate → apply → verify for location, HP, inventory, quests

**Status:** RED (39 failing, 3 passing — all failures are ImportError on unimplemented WorldStatePatch and validate_patch)

**Handoff:** To Dev (Ponder Stibbons) for implementation

**Implementation guidance for Dev:**
1. Create `WorldStatePatch` Pydantic model in `sidequest/agents/world_state.py` with all optional fields matching current `apply_patch` keys
2. Create `validate_patch(raw)` function that accepts dict or JSON string, returns `WorldStatePatch` (raises on invalid input)
3. Update `Orchestrator._apply_state_update` to import and use `validate_patch` before calling `state.apply_patch`
4. Use `model_config = ConfigDict(extra="forbid")` on WorldStatePatch to reject unknown keys

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 1 (unused import ValidationError) | confirmed 1 |
| 2 | reviewer-edge-hunter | Yes | findings | 7 | confirmed 2, dismissed 4 (out of scope for 2pt story), deferred 1 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 3 | confirmed 2 (both about bare except Exception: pass), dismissed 1 (validate_patch docstring concern is DOC domain) |
| 4 | reviewer-test-analyzer | Yes | findings | 16 | confirmed 3, dismissed 10 (tautological tests are standard TDD field-validation style), deferred 3 |
| 5 | reviewer-comment-analyzer | Yes | findings | 2 | confirmed 1 (TypeError not documented), dismissed 1 (docstring wording is acceptable) |
| 6 | reviewer-type-design | Yes | findings | 7 | confirmed 1 (unused import), dismissed 5 (stringly-typed concerns are future stories, not this 2pt story), deferred 1 (combat dict[str, Any]) |
| 7 | reviewer-security | Yes | findings | 6 | confirmed 0, dismissed 4 (prompt injection and downstream rendering are pre-existing, not introduced by this diff), deferred 2 (combat Any type, silent exception) |
| 8 | reviewer-simplifier | Yes | findings | 3 | confirmed 1 (unused import), dismissed 2 (isinstance check provides better error messages than raw Pydantic, validate_patch abstraction is warranted for dual input types) |

All received: Yes
Total findings: 6 confirmed, 21 dismissed (with rationale above), 4 deferred

### Confirmed Findings Detail

1. **[SIMPLE][PREFLIGHT] Unused import `ValidationError`** at `sidequest/agents/world_state.py:8` — Imported but never referenced. Lint confirms. LOW.

2. **[SILENT] Bare `except Exception: pass` widens error suppression** at `sidequest/orchestrator.py:292` — Changed from `except (json.JSONDecodeError, KeyError)` to `except Exception`. Now swallows ValidationError, TypeError, and any apply_patch bugs silently. No logging. MEDIUM — the original code was already fire-and-forget, but widening the catch is a regression in observability.

3. **[SILENT] No logging on validation failure** at `sidequest/orchestrator.py:292-293` — When the world state agent produces invalid output, the failure is invisible. Repeated failures would cause state desync with no diagnostic signal. MEDIUM.

4. **[DOC] `validate_patch` docstring omits TypeError** at `sidequest/agents/world_state.py:32-34` — Docstring says "Raises ValueError/ValidationError" but also raises TypeError on non-dict input. LOW.

5. **[TEST] Vacuous assertions in 3 tests** at `tests/test_world_state_structured.py:36,154,161` — `assert X is not None` tests pass trivially if the import/call succeeds. LOW — not blocking but worth noting.

6. **[TEST] Missing edge case: `hp_changes` with string values** — No test for `{"hp_changes": {"Thorin": "three"}}` which would test Pydantic strict int validation. LOW — deferred to future hardening.

### Dismissed Findings Rationale

- **Type design concerns** (stringly-typed npc_attitudes, quest_updates, etc.): These are valid observations but represent future hardening work, not issues introduced by this story. The model matches the existing `apply_patch` interface.
- **Security concerns** (prompt injection, XSS in narrative log): Pre-existing issues in orchestrator and state, not introduced or worsened by this diff.
- **Simplifier: isinstance(raw, dict) redundant**: Disagree — the explicit TypeError with message is better UX than Pydantic's generic error for non-dict input.
- **Test tautology**: Testing that Pydantic assigns fields correctly is standard practice in TDD for model validation stories.

## Design Deviations

### Reviewer (audit)
- TEA reported "No deviations from spec" — **confirmed**. Implementation matches all 4 ACs.
- Dev reported "No deviations from spec" — **confirmed**. WorldStatePatch fields align with existing apply_patch keys.
- **Undocumented:** `npc_attitudes` field exists in WorldStatePatch model but `GameState.apply_patch()` does not handle it. Validated patches with `npc_attitudes` will be silently dropped on apply. Severity: LOW — the system prompt example includes it, and it's a known gap in the pre-existing apply_patch method, not introduced by this story.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** Raw string from world_state agent → `_apply_state_update(raw)` → `validate_patch(raw)` → `json.loads` if string → `isinstance` check → `WorldStatePatch(**parsed)` with `extra="forbid"` → `.model_dump(exclude_none=True)` → `state.apply_patch(dict)`. Safe — Pydantic validates all field types, extra fields are rejected, and the orchestrator catches failures.

**Pattern observed:** Clean separation between validation (world_state.py) and application (state.py) at `orchestrator.py:290-291`. Validation gate is correctly placed before state mutation.

**Error handling:** Invalid patches are caught and silently ignored at `orchestrator.py:292-293`. This is acceptable for a game loop (better to skip a state update than crash), but the widened `except Exception` and lack of logging are noted as MEDIUM concerns for future improvement.

**Security analysis:** No new attack surfaces introduced. The `extra="forbid"` config correctly rejects unknown fields. The `dict[str, Any]` on `combat` is loose but matches the pre-existing `apply_patch` behavior.

**Hard questions:**
- Null inputs: `validate_patch(None)` → TypeError raised → caught by orchestrator. Safe.
- Empty string: `json.loads("")` → JSONDecodeError → ValueError → caught. Safe.
- Huge inputs: No size limits, but this is a single-player CLI game — not a concern.
- Race conditions: Single-threaded game loop — N/A.

**Subagent findings incorporated:**
- [EDGE] Bare `except Exception` at `orchestrator.py:292` silently swallows all error types including apply_patch bugs — MEDIUM, deferred as non-blocking improvement.
- [SILENT] No logging on validation failure at `orchestrator.py:292-293` — state desync invisible. MEDIUM, captured as delivery finding.
- [TEST] Vacuous assertions (`assert X is not None`) in 3 tests at `test_world_state_structured.py:36,154,161` — LOW, not blocking.
- [DOC] `validate_patch` docstring omits TypeError at `world_state.py:32-34` — LOW.
- [TYPE] Unused `ValidationError` import at `world_state.py:8` confirmed by lint — LOW.
- [SEC] No new attack surfaces introduced by this diff. Pre-existing prompt injection and `dict[str, Any]` combat type noted but out of scope for this story.
- [SIMPLE] `isinstance(raw, dict)` check is justified — provides clearer TypeError than Pydantic's generic error. `validate_patch` abstraction warranted for dual str/dict input.

**Handoff:** To SM (Captain Carrot) for finish-story

### Delivery Findings

### Reviewer (code review)
- **Improvement** (non-blocking): `except Exception: pass` in `orchestrator.py:292` should be narrowed to `except (ValueError, TypeError, ValidationError)` with at minimum a `logger.debug()` call. Silent broad exception handling masks bugs. Affects `sidequest/orchestrator.py` (narrow exception types, add logging). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Unused `ValidationError` import at `world_state.py:8` should be removed. Affects `sidequest/agents/world_state.py` (remove unused import). *Found by Reviewer during code review.*
- **Gap** (non-blocking): `npc_attitudes` field validated by WorldStatePatch but silently dropped by `GameState.apply_patch()`. Affects `sidequest/game/state.py` (add npc_attitudes handling in future story). *Found by Reviewer during code review.*