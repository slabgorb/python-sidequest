---
story_id: "26-2"
jira_key: ""
epic: "Epic 26"
workflow: "tdd"
---

# Story 26-2: Axis values in GameState

## Story Details

- **ID:** 26-2
- **Epic:** 26 — Genre Alignment Axes
- **Workflow:** tdd
- **Stack Parent:** 26-1 (complete) — AxisDefinition, AxisPreset, and AxisConfig models now available in sidequest/genre/models.py
- **Points:** 2

## Business Context

Axis values define the tone/style configuration for a session. They must be:

1. **Persistent across saves.** Axis values are session-level state, like quest log entries and NPC dispositions. A session saved with `comedy=0.2` and reloaded must restore those exact values.

2. **Adjustable at runtime.** The `/tone` command (26-6) modifies axis values mid-session. These changes flow into the game state and propagate to agents in the next turn via `[TONE UPDATE]` blocks.

3. **Initialized from defaults.** At session start, GameState receives axis definitions from the loaded GenrePack and populates `axis_values` with each axis's `default` value (e.g., `comedy=0.7` from `low_fantasy/axes.yaml`).

Without axis values in GameState, there is nowhere to store the operator's tone choices, and no mechanism to apply them to prompts or persist them across session boundaries.

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-21T06:46:54Z
**Round-Trip Count:** 1

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T00:00:00Z | 2026-03-21T06:27:01Z | 6h 27m |
| red | 2026-03-21T06:27:01Z | - | - |

## Scope Boundaries

### In Scope

- Add `axis_values: list[AxisValue]` field to `GameState` class (default empty list).
- Initialize `axis_values` from genre pack defaults when a session is created (this wiring happens in the orchestrator, but the field must exist on GameState first).
- Support `apply_patch({"axis_values": [...]})` updates for mid-session changes.
- Verify save/load round-trip preserves axis values as JSON.

### Out of Scope

- Prompt composition with axis values (story 26-3).
- Wiring axis values into orchestrator prompts (story 26-4).
- Reference implementation (axes.yaml for low_fantasy, story 26-5).
- The `/tone` command that triggers mid-session apply_patch calls (story 26-6).

## Acceptance Criteria

### AC-1: GameState initialized with GenrePack defaults

**Given** a session starts with a loaded `GenrePack` that defines axes (e.g., `low_fantasy` with 3 axes: comedy, gravity, outlook)

**When** the session initializes (orchestrator calls `GameState()` and populates axis_values)

**Then** `GameState.axis_values` is a list of AxisValue instances, one per axis in the genre pack, with values matching the axis definitions' `default` fields
- E.g., `[AxisValue(axis_id="comedy", value=0.7), AxisValue(axis_id="gravity", value=0.5), AxisValue(axis_id="outlook", value=0.5)]`

**Test pattern:** Create a mock GenrePack with axis definitions, construct GameState with axis_values initialized from those defaults, assert the list matches.

---

### AC-2: apply_patch() with axis_values → partial update

**Given** GameState has existing axis_values: `[{axis_id: "comedy", value: 0.2}, {axis_id: "gravity", value: 0.8}, {axis_id: "outlook", value: 0.5}]`

**When** `apply_patch()` is called with: `{"axis_values": [{axis_id: "comedy", value: 0.9}]}`

**Then** GameState.axis_values is updated to: `[{axis_id: "comedy", value: 0.9}, {axis_id: "gravity", value: 0.8}, {axis_id: "outlook", value: 0.5}]`
- Only the `comedy` axis changes; `gravity` and `outlook` remain unchanged.

**Test pattern:** Initialize GameState with three axes, call apply_patch with one axis update, assert the list is merged correctly by axis_id.

---

### AC-3: Save and reload → axis values round-trip correctly

**Given** GameState with `axis_values = [AxisValue(axis_id="comedy", value=0.3), AxisValue(axis_id="gravity", value=0.6)]`

**When** the state is saved to JSON via `GameState.save(path)` and reloaded via `GameState.load(path)`

**Then** the reloaded GameState has identical axis_values with the same axis_ids and values
- JSON serialization must preserve list structure, axis_id strings, and float values.

**Test pattern:** Create GameState with axis_values, save to temp file, load it back, assert axis_values are equal (value-wise and structurally).

---

## Implementation Notes

- The `axis_values` field should have a default factory to avoid mutable default arguments: `axis_values: list[AxisValue] = Field(default_factory=list)`.
- Update the `apply_patch()` method by adding a block similar to the combat or character_updates handlers — check for `"axis_values"` in the patch dict, and if present, merge the provided list with the current list by axis_id.
- No special reactive message is required at patch time (unlike `CharacterStatsChanged`), but if the orchestrator will emit `[TONE UPDATE]` per-turn, it can detect the change via a comparison of axis_values before and after the patch.
- The orchestrator (story 26-4) will be responsible for initializing `axis_values` at session start from genre pack defaults. This story just ensures the field exists and apply_patch handles updates.

## Key Files

- **`sidequest/game/state.py`** — Add `axis_values` field to GameState class and update `apply_patch()` method.
- **`tests/test_game_state.py`** — Write tests for the three acceptance criteria above.

## Delivery Findings

No upstream findings.

### Reviewer (code review)

- **Gap** (blocking): AxisValue model lacks `ConfigDict(validate_assignment=True)`, so `apply_patch()` bypasses `Field(ge=0.0, le=1.0)` bounds on assignment. Affects `sidequest/genre/models.py` (add `model_config = ConfigDict(validate_assignment=True)` to AxisValue). *Found by Reviewer during code review.*
- **Gap** (non-blocking): Dead test helper `_make_genre_pack_with_axes()` defined but never called; causes unused imports. Affects `tests/game/test_state_axis_values.py` (remove helper and unused imports, or write integration test using it). *Found by Reviewer during code review.*

## Design Deviations

No design deviations.

### Reviewer (audit)

No design deviations were logged by TEA/Dev. No undocumented deviations detected — implementation matches spec for all three ACs.

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All three ACs verified against implementation:

- **AC-1 (initialization from defaults):** `axis_values: list[AxisValue] = Field(default_factory=list)` added to GameState (state.py:77). AxisValue model (models.py:691-695) has `axis_id: str` and `value: float` with 0.0–1.0 bounds. Tests construct values from AxisDefinition defaults and pass to GameState — matches spec. Per implementation notes, orchestrator wiring is 26-4 scope; this story correctly provides the field only.

- **AC-2 (apply_patch partial merge):** Merge logic at state.py:362-369 builds an `incoming` dict keyed by axis_id, then updates only matching existing values. Correctly ignores unknown axis_ids (patches should only adjust axes already initialized). Tests cover single-axis update, multi-axis update, empty list noop, and missing key noop — all match spec exactly.

- **AC-3 (save/load round-trip):** Pydantic serialization handles AxisValue naturally via `model_dump_json`/`model_validate_json`. Tests verify save/load with populated values, empty values, and JSON string content — matches spec.

**Decision:** Proceed to verify

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | Tests 10/10 green, lint clean (9 pre-existing ruff issues unrelated) | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 5 findings | confirmed 3, dismissed 1, deferred 1 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 4 findings | confirmed 2, dismissed 2 (pre-existing) |
| 4 | reviewer-test-analyzer | Yes | findings | 8 findings | confirmed 3, dismissed 3, deferred 2 |
| 5 | reviewer-comment-analyzer | Yes | findings | 1 finding | confirmed 1 |
| 6 | reviewer-type-design | Yes | findings | 4 findings | confirmed 2, dismissed 1, deferred 1 |
| 7 | reviewer-security | Yes | findings | 3 findings | confirmed 1, dismissed 1, deferred 1 |
| 8 | reviewer-simplifier | Yes | findings | 1 finding | dismissed 1 |
| 9 | reviewer-rule-checker | Yes | findings | 2 findings | confirmed 2 |

**All received:** Yes (9 returned, 8 with findings)
**Total findings:** 6 confirmed, 5 dismissed (with rationale), 3 deferred

### Confirmed Findings

1. **[TYPE][SEC][EDGE][SILENT][RULE] validate_assignment gap on AxisValue** — `models.py:691`: AxisValue lacks `ConfigDict(validate_assignment=True)`. Assignment at `state.py:369` (`existing.value = incoming[...]`) bypasses `Field(ge=0.0, le=1.0)`. Empirically verified: `apply_patch({'axis_values': [{'axis_id': 'comedy', 'value': 5.0}]})` silently stores 5.0. Flagged by edge-hunter, silent-failure, type-design, security, rule-checker. **Severity: HIGH.**

2. **[TEST][RULE] Dead test helper** — `test_state_axis_values.py:76`: `_make_genre_pack_with_axes()` defined but never called. Makes imports of GenrePack, Lore, PackMeta, etc. partially unused. Flagged by test-analyzer, rule-checker. **Severity: LOW.**

3. **[TEST] Missing test for out-of-range patch values** — No test verifies behavior when `apply_patch` receives value outside 0.0-1.0. Flagged by test-analyzer. **Severity: MEDIUM.**

4. **[TEST] Missing test for unknown axis_id in patch** — No test documents the silent-ignore behavior for axis_ids not in current state. Flagged by test-analyzer. **Severity: LOW.**

5. **[DOC] Misleading "merge" comment** — `state.py:362`: Comment says "merge by axis_id" but code only updates existing entries, never appends new ones. Flagged by comment-analyzer. **Severity: LOW.**

6. **[TEST] Weak JSON string assertions** — `test_state_axis_values.py:228`: `test_axis_values_in_json_output` uses string-contains checks instead of parsing JSON structure. Flagged by test-analyzer. **Severity: LOW.**

### Dismissed Findings

1. **[EDGE] Empty axis_id string** — edge-hunter flagged axis_id lacks min_length=1. Dismissed: axis_ids come from AxisDefinition which is loaded from genre pack YAML, not user input. Adding min_length is over-engineering for this story scope.
2. **[EDGE] Duplicate axis_ids in patch** — edge-hunter flagged last-write-wins behavior. Dismissed: dict comprehension is standard Python behavior, duplicates from LLM output are harmless (last value is correct).
3. **[SILENT] Pre-existing NPC except pass** — state.py:402. Dismissed: pre-existing code, not introduced by this PR.
4. **[SILENT] Pre-existing progression except pass** — state.py:523. Dismissed: pre-existing code, not introduced by this PR.
5. **[SIMPLE] dict[str, float] alternative** — simplifier suggested dict instead of list[AxisValue]. Dismissed: list[AxisValue] is consistent with the genre model pattern (AxisDefinition, AxisPreset). Pydantic model provides validation on construction and clear serialization. The merge logic is 7 lines — not complex enough to warrant a representation change.

### Deferred Findings

1. **[EDGE][SEC] Raw dict access without guards** — state.py:364-365: `av["axis_id"]` and `av["value"]` will KeyError on malformed entries. Deferred: consistent with existing apply_patch patterns (some handlers use .get, some don't). Should be addressed holistically across apply_patch, not just this block.
2. **[TYPE] axis_id stringly-typed** — type-design suggested shared AxisId newtype. Deferred: premature for a 2-point story. Consider when axis system matures.
3. **[TEST] Tautological isinstance test** — test_state_axis_values.py:113. Deferred: harmless, tests Pydantic typing contract. Not worth blocking for.

### Rule Compliance

**Python lang-review checklist (13 rules) against diff:**

| Rule | Instances | Compliant? |
|------|-----------|------------|
| 1. Silent exception swallowing | 0 new | Yes — no try/except in diff |
| 2. Mutable default arguments | 1 (axis_values field) | Yes — uses `Field(default_factory=list)` at state.py:77 |
| 3. Type annotations at boundaries | 5 (test helpers + class fields) | Yes — all annotated |
| 4. Logging coverage | 0 new error paths | N/A |
| 5. Path handling | 0 new | N/A |
| 6. Test quality | 10 tests | Mostly compliant — see confirmed findings #3, #4, #6 |
| 7. Resource leaks | 0 new | N/A |
| 8. Unsafe deserialization | 0 new | N/A |
| 9. Async/await | 0 new | N/A |
| 10. Import hygiene | 2 import changes | Yes — explicit named imports |
| 11. Security input validation | 1 (apply_patch axis block) | **VIOLATION** — assignment bypasses bounds validation |
| 12. Dependency hygiene | 0 changes | N/A |
| 13. Fix-introduced regressions | N/A (no fix commits) | N/A |

**Additional rules:**
- validate_assignment on AxisValue: **VIOLATION** — confirmed finding #1
- Dead code in tests: **VIOLATION** — confirmed finding #2

### Devil's Advocate

Let me argue this code is broken.

The AxisValue model declares `value: float = Field(ge=0.0, le=1.0)` — an explicit contract that values must be in the unit interval. Every consumer downstream (story 26-3 prompt composition, story 26-6 /tone command) will reasonably assume this invariant holds. But it doesn't. The apply_patch path — the *primary* mutation path — bypasses it entirely.

How does this break? The world_state LLM agent generates patch dicts from free-text JSON. LLMs are notoriously unreliable with numeric ranges. A response like `{"axis_values": [{"axis_id": "comedy", "value": 1.5}]}` is entirely plausible — the LLM "rounds up" or confuses percentage (150%) with unit interval. This value silently stores 1.5 into comedy, which then flows into prompt composition where "comedy=1.5" means... what? The prompt template expects 0.0-1.0. At best, downstream interpolation is wrong. At worst, it triggers unexpected behavior in tone blending.

The save/load cycle *would* catch it (construction validates), but between patch and next save, the in-memory state is corrupted. If the game crashes before saving, the corruption is ephemeral. If it saves, the corrupt value is caught on *next load* — which raises a ValidationError and **prevents the session from loading**. That's worse than a silent bad value: it's data loss.

What about a malicious or confused user sending axis values through a future /tone command? The /tone command (story 26-6) will call apply_patch. If the value parsing doesn't clamp, the user can set comedy=999 and break prompt composition.

The fix is one line: `model_config = ConfigDict(validate_assignment=True)` on AxisValue. The cost of not fixing it is a latent data corruption bug that will surface exactly when it's hardest to debug — mid-game, with a player watching.

This devil's advocate confirms finding #1 as a legitimate HIGH severity issue.

### Challenge: VERIFIEDs vs Subagent Findings

- **VERIFIED: Field uses default_factory** — state.py:77 uses `Field(default_factory=list)`. Rule 2 compliant. No subagent contradicts.
- **VERIFIED: Import hygiene** — explicit named imports only. Rule 10 compliant. No subagent contradicts.
- **VERIFIED: Save/load round-trip** — Pydantic model_dump_json/model_validate_json handles AxisValue. AC-3 tests pass. No subagent contradicts. Note: model_validate_json validates on construction, so a corrupt in-memory value *would* be caught on load — but that's a crash, not graceful handling.

No VERIFIED contradicts any subagent finding.

## Reviewer Assessment

### Round 1 — REJECTED

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [HIGH] | AxisValue lacks `validate_assignment=True` — `apply_patch` bypasses `Field(ge=0.0, le=1.0)` bounds on assignment. Empirically proven: value=5.0 accepted silently. | `sidequest/genre/models.py:691` | Add `model_config = ConfigDict(validate_assignment=True)` to AxisValue class |
| [MEDIUM] | No test for out-of-range patch values — the HIGH bug above has no test coverage | `tests/game/test_state_axis_values.py` | Add test: `apply_patch` with value=5.0 should raise `ValidationError` (after fix) |
| [LOW] | Dead helper `_make_genre_pack_with_axes()` and partially unused imports | `tests/game/test_state_axis_values.py:76` | Remove helper and unused imports, or write test using it |
| [LOW] | Comment says "merge" but code only updates existing values | `sidequest/game/state.py:362` | Clarify comment: "Update existing axis values by axis_id" |

### Round 2 — APPROVED

**Verdict:** APPROVED

**Fixes verified:**
- [HIGH] FIXED — `model_config = ConfigDict(validate_assignment=True)` added to AxisValue at models.py:694. Empirically verified: `apply_patch` with value=5.0 now raises `ValidationError`. Assignment to `AxisValue.value` now enforces bounds.
- [MEDIUM] FIXED — Two new tests added: `test_patch_rejects_out_of_bounds_value` (value=5.0) and `test_patch_rejects_negative_value` (value=-0.5). Both verify `ValidationError` is raised AND that the original value is preserved after rejection. Good defensive testing.

**Remaining LOW findings (non-blocking):**
- Dead helper `_make_genre_pack_with_axes()` at test_state_axis_values.py:76 — still present, can be cleaned up in a future story
- Comment "merge by axis_id" at state.py:362 — slightly misleading but understandable in context

**Data flow traced:** LLM JSON → `apply_patch(dict)` → dict comprehension → `existing.value = value` (now validates via Pydantic) → GameState → save → JSON. Safe end-to-end.
**Pattern observed:** Implementation follows existing `apply_patch` structure cleanly at state.py:362-369.
**Error handling:** Bounds enforced by Pydantic `validate_assignment`. Malformed entries (missing keys) would raise `KeyError` — consistent with existing apply_patch patterns. Deferred.
**Tests:** 12/12 pass. All 3 ACs covered plus 2 bounds enforcement tests.

[EDGE] validate_assignment bypass — FIXED (models.py:694)
[SILENT] silent out-of-range acceptance — FIXED (validate_assignment now rejects)
[TEST] bounds enforcement tests — FIXED (2 new tests)
[DOC] misleading "merge" comment — non-blocking, deferred
[TYPE] AxisValue validate_assignment — FIXED
[SEC] LLM patch value bypass — FIXED
[SIMPLE] no unnecessary complexity — implementation is appropriately minimal
[RULE] rule 11 compliance — FIXED (assignment now validates bounds)

**Handoff:** To The Announcer (SM) for finish-story

## Sm Assessment

Story 26-2 builds on the completed 26-1 foundation. Small scope (2pts) — add AxisValue model, axis_values field to GameState, patch support, and save/load round-trip. Three clear ACs. Existing apply_patch() pattern provides template. Ready for RED phase.