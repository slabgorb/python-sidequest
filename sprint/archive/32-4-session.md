---
story_id: "32-4"
jira_key: "none"
epic: "32"
workflow: "tdd"
---
# Story 32-4: Sanitize prompt injection surfaces — hook text, action strings, error messages

## Story Details
- **ID:** 32-4
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** none
- **Priority:** p1
- **Points:** 3
- **Type:** bug

## Context

The retrospective identified three security vulnerabilities where player-authored input is injected into agent prompts without sanitization:

1. **hook.text injection** (21-8) — Player-written hook text is inserted into agent prompts unsanitized. Players could embed XML-style tags or control sequences to manipulate agent behavior.
2. **Action string injection** (10-3) — Action strings with bracket notation like `[SYSTEM]`, `[INST]`, etc. pass through `MessageComposer` and can be injected into prompts.
3. **Error message leakage** (19-13) — Raw Python exceptions are dispatched to players, leaking internal system details and potentially containing user input echoed back.

## Acceptance Criteria

1. **Sanitize hook.text** — Strip or escape XML-like tags (`<`, `>`, `[]`) from player hook text before injection into agent prompts
2. **Sanitize action strings** — Remove bracket notation (`[SYSTEM]`, `[INST]`, `[/INST]`, etc.) from action strings in MessageComposer
3. **Sanitize error messages** — Return generic user-facing error message to players; log full details internally
4. **Extend sanitization utility** — Use existing `_sanitize_player_input()` or create shared sanitization utility in `sidequest/comms/` for reuse
5. **Test coverage** — Add adversarial tests for all three injection vectors with payloads attempting to escape sanitization

## Affected Files

Based on the story context:
- `sidequest/game/character.py` — Hook execution and text handling
- `sidequest/comms/message_composer.py` — Action string composition
- `sidequest/game/session.py` or orchestrator error handling — Error dispatch
- `tests/` — New adversarial test suite

## Workflow Tracking
**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-21T11:18:17Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T10:27:38Z | 2026-03-21T10:28:27Z | 49s |
| red | 2026-03-21T10:28:27Z | 2026-03-21T10:31:18Z | 2m 51s |
| green | 2026-03-21T10:31:18Z | 2026-03-21T11:17:58Z | 46m 40s |
| spec-check | 2026-03-21T11:17:58Z | 2026-03-21T11:18:17Z | 19s |
| verify | 2026-03-21T11:18:17Z | 2026-03-21T11:18:17Z | 0s |
| review | 2026-03-21T11:18:17Z | - | - |

## Delivery Findings

No upstream findings at setup.

## Design Deviations

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/comms/sanitize.py` — New shared sanitization utility with `sanitize_player_text()`
- `sidequest/agents/narrator.py` — Wire sanitization into `format_hooks_context()`
- `sidequest/game/message_composer.py` — Wire sanitization into `MessageComposer.compose()`
- `sidequest/orchestrator.py` — Delegate `_sanitize_player_input()` to shared utility

**Tests:** 47/47 passing (GREEN), 87 related tests also pass (no regressions)
**Branch:** feat/32-4-sanitize-prompt-injection (pushed)

**Handoff:** To next phase (review)

### Delivery Findings
- No upstream findings during implementation.

## Sm Assessment

3pt security hardening — sanitize 3 prompt injection vectors (hook text, action strings, error messages). Critical for gameplay safety. Peloton mode.