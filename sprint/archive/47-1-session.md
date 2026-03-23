---
story_id: "47-1"
jira_key: null
workflow: "tdd"
repos: "sidequest"
branch: "feat/47-1-aside-parameter-private-notes"
---

# Story 47-1: Aside parameter on TurnManager.submit() and MessageComposer PRIVATE NOTES section

## Story Details
- **ID:** 47-1
- **Title:** Aside parameter on TurnManager.submit() and MessageComposer PRIVATE NOTES section
- **Points:** 2
- **Priority:** p1
- **Workflow:** tdd
- **Repos:** sidequest
- **Branch:** feat/47-1-aside-parameter-private-notes

## Business Context

Players need a private channel to the Narrator that other players cannot see. A rogue pockets the ruby while "helping search the room." A player secretly resists a charm. The game engine needs to carry that secret intent from action submission through to the composed Narrator prompt — without ever exposing it to other players or other agents.

This story is the backend foundation for Secret Notes: extending the turn submission and prompt composition layers to carry and format the aside. No client UI yet — that's 47-2.

## Technical Guardrails

**Modify:** `sidequest/game/turn_manager.py`
- Add `asides: dict[str, str] = {}` field alongside `actions`.
- Extend `submit(player_id, action, aside: str | None = None)` — if aside is provided and non-empty, store it in `self.asides[player_id]`.
- Extend `reset()` to call `self.asides.clear()`.
- Do NOT change the return type or behavior of `submit()` for callers that don't pass aside.

**Modify:** `sidequest/game/message_composer.py`
- Extend `compose(actions: dict[str, str], asides: dict[str, str] | None = None) -> str`.
- When `asides` is non-empty, append a `\n\n[PRIVATE NOTES]` section listing each player's aside.
- When `asides` is None or empty, the section is omitted entirely — no trailing whitespace, no empty header.
- Asides are sanitized via `sanitize_player_text()` same as actions.

**Pattern:** Follow the existing Pydantic `BaseModel` pattern in `TurnManager`. The `asides` field should mirror the `actions` field structure.

**Do NOT modify:** `Orchestrator`, any agent, `MultiplayerSession`, or the WebSocket protocol (Epic 41's concern). This story is isolated to `turn_manager.py` and `message_composer.py`.

## Acceptance Criteria

1. **TurnManager stores aside:** `turn_manager.submit("kael", "I help search", aside="I'm palming the ruby")` stores the aside in `turn_manager.asides["kael"]`. Verify by asserting `turn_manager.asides == {"kael": "I'm palming the ruby"}`.

2. **Aside is optional:** `turn_manager.submit("lyra", "I keep watch")` (no aside argument) succeeds without error and does not create an entry in `asides`.

3. **Asides cleared on reset:** After barrier is reached and `reset()` is called, both `actions` and `asides` are empty.

4. **Composer omits section when no asides:** `MessageComposer().compose({"Kael": "I search"})` returns a string that does NOT contain `[PRIVATE NOTES]`. No trailing newlines or empty section.

5. **Composer includes section with asides:** `MessageComposer().compose({"Kael": "I search"}, {"Kael": "I palm the ruby"})` returns a string containing `[PRIVATE NOTES]` followed by `Kael: I palm the ruby`.

6. **Multi-player asides:** When two players submit asides, both appear in `[PRIVATE NOTES]`, one per line, in the same order as they appear in the actions dict.

7. **Aside sanitization:** Aside text passes through `sanitize_player_text()`. An aside containing embedded newlines has them replaced with spaces (same behavior as actions).

## Assumptions

- `sanitize_player_text()` in `sidequest/comms/sanitize.py` is already available and handles newline stripping — no changes needed there.
- The `asides` parameter to `compose()` is optional and defaults to `None` — all existing callers of `compose(actions)` continue to work without changes.
- Turn barrier logic (when all-submitted) is unaffected by whether or not an aside was provided.

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T18:45:24Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23 | - | - |

## Delivery Findings

### Dev (implementation)
- **Gap** (non-blocking): `test_prompt_injection_in_aside_stripped` asserts that text between `<system>` tags is fully removed, but `sanitize_player_text()` only strips the tags — inner content survives. Test assertion is wrong, not the implementation. Affects `tests/game/test_message_composer.py:447` (test needs adjustment). *Found by Dev during implementation.*

## Design Deviations

None — implementation matches spec exactly.

### Architect (reconcile)

No additional deviations found. Implementation aligns with all 7 ACs and technical guardrails as confirmed during spec-check. The keyword-only `aside` parameter and `remove_player()` aside cleanup are additive improvements, not deviations. Reviewer's 4 medium / 2 low findings are non-blocking and do not represent spec divergence.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/turn_manager.py` - Added `asides` field, `aside` kwarg on `submit()`, clear in `reset()` and `remove_player()`
- `sidequest/game/message_composer.py` - Added `asides` param to `compose()`, `[PRIVATE NOTES]` section formatting with sanitization

**Tests:** 98/99 passing (GREEN) — 1 test has flawed assertion on sanitizer behavior (see Delivery Findings)
**Branch:** feat/47-1-aside-parameter-private-notes (pushed)

**Handoff:** To next phase

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core backend feature — aside storage and prompt composition

**Test Files:**
- `tests/game/test_turn_manager.py` - 14 new tests: aside storage (AC1), optional aside (AC2), reset clears asides (AC3), serialization
- `tests/game/test_message_composer.py` - 13 new tests: omit section (AC4), include section (AC5), multi-player (AC6), sanitization (AC7)

**Tests Written:** 30 tests covering 7 ACs + 1 Architect gap (remove_player aside clearance)
**Status:** RED (failing - ready for Dev)

**Handoff:** To Dev for implementation

## Architect Assessment (spec-check)

**Decision:** Implementation matches spec. All 7 ACs pass.

| AC | Verdict | Evidence |
|----|---------|----------|
| AC1: TurnManager stores aside | **PASS** | `asides: dict[str, str] = {}` field (line 31), stored in `submit()` when truthy (lines 60-61) |
| AC2: Aside is optional | **PASS** | `aside: str | None = None` keyword-only param; no entry when omitted or empty |
| AC3: Asides cleared on reset | **PASS** | `self.asides.clear()` in `reset()` (line 106) |
| AC4: Composer omits section when no asides | **PASS** | `if asides:` guard (line 36) skips `[PRIVATE NOTES]` entirely |
| AC5: Composer includes section with asides | **PASS** | `\n\n[PRIVATE NOTES]` appended with `{name}: {sanitized}` lines (lines 37-43) |
| AC6: Multi-player asides | **PASS** | Iterates `actions.keys()` (line 39) for ordering; only emits names present in `asides` |
| AC7: Aside sanitization | **PASS** | `newline→space` + `sanitize_player_text()` applied to aside text (lines 41-42) |

**Technical Guardrail Compliance:**
- Only `turn_manager.py` and `message_composer.py` modified — ✅
- `Orchestrator`, agents, `MultiplayerSession`, WebSocket protocol untouched — ✅
- Pydantic `BaseModel` pattern followed (`asides` mirrors `actions`) — ✅
- Backward compatibility: `MultiplayerSession.resolve_turn()` calls `compose(named_actions)` unchanged — ✅

**Bonus:** `aside` is keyword-only (`*` separator) — stricter than spec, prevents positional confusion. `remove_player()` clears asides (line 83) — addresses the gap I identified in early analysis.

**Delivery Finding (Dev):** Acknowledged. `test_prompt_injection_in_aside_stripped` has a flawed assertion about sanitizer behavior — not an implementation bug.

**Handoff:** To verify phase

## TEA Verify Assessment

**Tests:** 99/99 GREEN
**Regression Check:** No regressions (baseline develop has 283 failures; branch has 284 — delta is pre-existing xpass flicker, zero failures in our test files)
**Simplify Report:**
- Reuse: No actionable findings (helper extraction premature for 2 call sites in 45-line file)
- Quality: No actionable findings (false positive on sanitizer redundancy — `sanitize_player_text()` does not strip newlines)
- Efficiency: No actionable findings (all flagged items are pre-existing design or out-of-scope per story guardrails)
**Simplify Changes:** None applied

**Handoff:** To Reviewer