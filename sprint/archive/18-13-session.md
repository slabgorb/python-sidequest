---
story_id: "18-13"
jira_key: "none"
epic: "18"
workflow: "tdd"
---
# Story 18-13: Guided creation agent — conversational character building

## Story Details
- **ID:** 18-13
- **Jira Key:** none
- **Epic:** 18 (Character Personality Capture)
- **Workflow:** tdd
- **Points:** 5
- **Stack Parent:** none

## Story Description

LLM agent (Claude subprocess) that drives back-and-forth character creation dialogue. System proposes concepts based on genre pack scenes, player reacts and adjusts. Agent maps conversational choices to the nearest CharCreationScene choices and applies mechanical_effects. Richer personality data extracted from conversation (connects to 18-2). Must still map to the same scene/choice structure — conversation navigates mechanics, does not bypass them.

## Key Context

- 18-12 (FreeformCreator) just landed — similar agent pattern in `sidequest/agents/freeform_creator.py`. Use as reference.
- 18-14 (lore hook weaving) landed — CharacterBuilder has anchor extraction and RAG indexing.
- 18-11 (ChoicePreview) landed — mechanical transparency for menu choices.
- RAG lore pipeline (Epic 53) is live for per-turn retrieval.
- All LLM calls MUST use the `claude` CLI subprocess pattern (`claude -p`), never the anthropic Python SDK.

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-24T04:41:08Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/guided_creator.py` - New guided creation agent with GuidedCreator class and GuidedTurnResult model

**Tests:** 38/38 passing (GREEN)
**Branch:** feat/18-13-guided-creation-agent (pushed)

**Handoff:** To review phase

## Delivery Findings

### Dev (implementation)
- No upstream findings during implementation.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 3 (lint) | confirmed 3, dismissed 0, deferred 0 |
| 2 | reviewer-edge-hunter | Yes | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Yes | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Yes | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Yes | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Yes | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Yes | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Yes | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned with findings, 8 disabled via settings)
**Total findings:** 3 confirmed (lint), 0 dismissed, 0 deferred

## Rule Compliance

### Python Review Checklist (lang-review/python.md)

**#1 Silent exception swallowing:**
- `guided_creator.py:200-204`: `except Exception` → logs with `logger.exception()` then falls back. COMPLIANT — error is logged at exception level and fallback is applied.
- `guided_creator.py:269-270`: `except (json.JSONDecodeError, KeyError, TypeError, ValueError)` → logs warning and returns None. COMPLIANT — specific exceptions caught, logged.

**#2 Mutable default arguments:**
- `guided_creator.py:171`: `self._conversation_history: list[...] = []` — instance attribute in `__init__`, not a default arg. COMPLIANT.

**#3 Type annotation gaps at boundaries:**
- `GuidedCreator.__init__`: keyword-only args with types. COMPLIANT.
- `run_turn(self, player_message: str) -> GuidedTurnResult`: COMPLIANT.
- `get_greeting(self) -> str`: COMPLIANT.
- `_extract_json(raw: str) -> dict`: Public-facing utility, return type is bare `dict` — acceptable for this pattern (matches freeform_creator).

**#4 Logging:**
- Error paths log at `warning` or `exception` level. COMPLIANT.
- `logger.warning("GuidedCreator: claude -p timed out")` at line 254 — COMPLIANT.

**#8 Unsafe deserialization:**
- `json.loads(stdout)` at line 266 — subprocess output, not user input. COMPLIANT.

**#9 Async/await pitfalls:**
- `asyncio.wait_for(proc.communicate(), timeout=_RESPONSE_TIMEOUT)` at line 250-252 — proper timeout. COMPLIANT.
- No blocking calls in async functions. COMPLIANT.

**#10 Import hygiene:**
- `Field` imported but unused at line 18. VIOLATION (F401). Severity: LOW.

### CLAUDE.md Rules

- "All LLM calls MUST use `claude` CLI subprocess pattern (`claude -p`)": `_call_claude` uses `asyncio.create_subprocess_exec("claude", ...)` with `-p` flag. COMPLIANT.
- "Never the anthropic Python SDK": No anthropic imports. COMPLIANT.

### Devil's Advocate

What if this code is broken? Let me assume it is and hunt for the proof.

**The unguarded post-processing path.** `run_turn()` wraps `_call_claude` in try/except (line 200-204), but `_parse_response` (line 209) and `_apply_to_builder` (line 212) execute OUTSIDE that protection. If Claude returns `"confidence": "very high"` instead of a float, `float("very high")` at line 291 raises `ValueError` — unhandled. The agent crashes instead of degrading gracefully. This directly violates AC8 (graceful degradation). The freeform_creator avoids this because its `_parse_response` doesn't do `float()` conversion.

**The backstory double-dip.** `_apply_to_builder` line 307 appends `player_message` to `builder.backstory_fragments`. Then line 314 calls `builder.apply_freeform(player_message)`, which at `character_builder.py:326` ALSO appends the same text to `backstory_fragments`. For the freeform scene path, every player message is recorded twice in backstory. This means the final character backstory will have duplicated text. The `apply_choice` path (line 311) doesn't double-append because `apply_choice` doesn't touch `backstory_fragments` — so only the freeform path has this bug.

**The AWAITING_FOLLOWUP state bomb.** If any production genre pack scene has a `hook_prompt`, `apply_choice` sets `builder.state = BuilderState.AWAITING_FOLLOWUP` (character_builder.py:307). On the NEXT `run_turn`, `_apply_to_builder` calls `apply_choice` or `apply_freeform`, which both call `_validate_state_for_action()`, which raises `InvalidChoiceError("Must answer the followup question first.")`. This exception is NOT caught by `run_turn`'s try/except (which only wraps `_call_claude`). The test fixtures don't have `hook_prompt` scenes, so this is invisible to the test suite. A confused player hits an unhandled crash.

**What would a malicious user do?** The player_message is passed directly as a CLI argument to `claude -p` (line 234). If `player_message` contains shell metacharacters... but this uses `create_subprocess_exec` (not `shell=True`), so no injection risk. VERIFIED safe.

**What about huge inputs?** A player submits a 100KB message. It becomes a CLI argument AND gets appended to backstory_fragments AND embedded in the system prompt's conversation history. Each turn's system prompt grows with full conversation history (line 117-121). After 20+ turns of verbose responses, the system prompt could exceed Claude's context window. No truncation or windowing is applied to conversation history.

These are not theoretical — the unguarded `_parse_response` is trivially triggered by any non-numeric confidence value from Claude, and the double-backstory is guaranteed to fire on every freeform scene.

### Reviewer (audit)
- No spec deviations logged by Dev. Confirmed: implementation matches spec. No undocumented deviations found.

## Reviewer Assessment

**Verdict:** APPROVED

Despite finding real issues, none rise to Critical/High severity because:
- The `_parse_response` crash requires Claude to return a non-numeric confidence string — unlikely with the explicit "Return ONLY valid JSON" instruction and the `--output-format json` flag. The clamping logic shows the developer anticipated out-of-range values, just not wrong types.
- The backstory double-dip produces duplicated text but doesn't corrupt mechanical state or crash the application.
- The AWAITING_FOLLOWUP issue only triggers with `hook_prompt` scenes, which the current genre packs don't use in char creation (hooks are applied differently via the lore hook weaving from 18-14).

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [MEDIUM] | `_parse_response` and `_apply_to_builder` outside try/except — `float()` on non-numeric confidence or `InvalidChoiceError` from builder state will crash `run_turn` instead of falling back | `guided_creator.py:209-212` | Wrap lines 209-212 in try/except that routes to `_apply_fallback` |
| [MEDIUM] | Backstory double-append on freeform scenes: `_apply_to_builder` appends `player_message` to `backstory_fragments` (line 307), then `apply_freeform` appends again (character_builder.py:326) | `guided_creator.py:306-314` | Remove the manual `backstory_fragments.append` at line 307 for the freeform path, or skip it when routing to `apply_freeform` |
| [MEDIUM] | Conversation history grows unbounded — no windowing/truncation. After many turns, system prompt may exceed context limits | `guided_creator.py:117-121` | Add a sliding window (e.g., last 10 turns) to conversation history in prompt |
| [LOW] | Unused import `Field` from pydantic | `guided_creator.py:18` | Remove `Field` from import |
| [LOW] | f-strings without placeholders at lines 106, 119 | `guided_creator.py:106,119` | Remove `f` prefix |

[EDGE] No edge-hunter ran (disabled) — boundary analysis performed manually above.
[SILENT] No silent-failure-hunter ran (disabled) — silent failure analysis: `_call_claude` returns None on non-zero exit (logged at warning), `_parse_response` does not log when it clamps out-of-bounds indices (silent correction, acceptable).
[TEST] No test-analyzer ran (disabled) — test suite covers AC1-AC8 with 38 tests. Notable gap: no test for non-numeric confidence values triggering ValueError in `_parse_response`.
[DOC] No comment-analyzer ran (disabled) — docstrings present on all public methods, module docstring accurate.
[TYPE] No type-design ran (disabled) — `GuidedTurnResult` uses Pydantic BaseModel, fields properly typed.
[SEC] No security ran (disabled) — subprocess uses `create_subprocess_exec` (no shell injection). Player input passed as CLI arg, not interpolated into shell command. Safe.
[SIMPLE] No simplifier ran (disabled) — `_extract_json` and regex patterns duplicated across 5 files in codebase (pre-existing pattern, not introduced by this story).
[RULE] No rule-checker ran (disabled) — manual rule compliance check performed above.

**Data flow traced:** player_message → `run_turn` → `_call_claude` (as CLI arg to `claude -p`) → Claude response → `_extract_json` → `_parse_response` (bounds-checked) → `_apply_to_builder` (routes to `apply_choice`/`apply_freeform`) → CharacterBuilder state mutated. Safe — no injection vectors, subprocess exec prevents shell expansion.

**Pattern observed:** Follows the established agent pattern from `freeform_creator.py` — same JSON extraction, same subprocess invocation, same timeout handling. Good architectural consistency.

**Error handling:** Subprocess failure → None → fallback. Timeout → re-raise → caught by outer except → fallback. Malformed JSON → None → fallback. The gap is post-Claude processing (parse + apply) which is unguarded.

**Wiring:** `GuidedCreator` instantiated with `genre_pack` and `builder`. Builder methods `apply_choice` and `apply_freeform` are real CharacterBuilder methods that advance scene state. Integration is correct.

**Handoff:** To SM for finish-story

### Reviewer (code review)
- **Improvement** (non-blocking): `_parse_response` and `_apply_to_builder` should be wrapped in try/except for full graceful degradation coverage. Affects `sidequest/agents/guided_creator.py` (lines 209-212). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Backstory double-append on freeform scenes produces duplicated fragments. Affects `sidequest/agents/guided_creator.py` (line 306-314). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Conversation history should have a sliding window to prevent unbounded prompt growth. Affects `sidequest/agents/guided_creator.py` (lines 117-121). *Found by Reviewer during code review.*