---
parent: context-epic-58.md
workflow: trivial
---
# Story 58-1: Extract ClaudeAgent to sidequest/agents/claude_agent.py — standalone subprocess wrapper

## Business Context

ClaudeAgent is a general-purpose subprocess wrapper for `claude -p` that has no business living inside the 2469-line Orchestrator. Multiple agents (`MusicDirector`, `PerceptionRewriter`, `IntentRouter`, `GuidedCreator`, `FreeformCreator`) each re-implement their own `_call_claude()` methods. Extracting ClaudeAgent to a standalone module is the foundation for the entire decomposition epic and enables future deduplication of those bespoke subprocess patterns.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/agents/claude_agent.py` | **CREATE** — Move `ClaudeAgent`, `ExecutionMode`, `AgentError`, `AgentTimeoutError`, `RESPONSE_TIMEOUT`, `_strip_shell_noise` from orchestrator.py |
| `sidequest/orchestrator.py` | **MODIFY** — Remove ClaudeAgent class and helpers, add `from sidequest.agents.claude_agent import ClaudeAgent, ExecutionMode, AgentError, AgentTimeoutError` |
| Tests referencing ClaudeAgent | **MODIFY** — Update imports |

### What Moves

From `orchestrator.py` (approx lines 140-363):
- `RESPONSE_TIMEOUT` constant
- `_strip_shell_noise()` helper function
- `AgentError` exception class
- `AgentTimeoutError` exception class
- `ExecutionMode` enum
- `ClaudeAgent` class (with `_send_headless`, `_send_tmux`, `send`, `send_streaming`, `start`, `stop`)

### What Does NOT Move

- Orchestrator's usage of ClaudeAgent (agent creation, `self.agents` dict) stays in orchestrator
- No behavioral changes — this is a pure move refactor
- No deduplication of other agents' `_call_claude()` methods yet (future stories)

### Critical Constraints

- **No Anthropic SDK** — ClaudeAgent uses `claude -p` subprocess pattern exclusively (project rule)
- **No behavioral changes** — pure extraction, all existing tests must pass unchanged (except imports)
- **Preserve both modes** — headless (`claude -p`) and tmux modes must both work
- **Preserve streaming** — `send_streaming()` with `stream-json` output format must be preserved exactly

## Scope Boundaries

**In scope:**
- Move ClaudeAgent and related types to `sidequest/agents/claude_agent.py`
- Update orchestrator.py imports
- Update any test imports
- Verify all tests pass

**Out of scope:**
- Refactoring ClaudeAgent's API
- Deduplicating `_call_claude()` in other agents
- Adding new features to ClaudeAgent
- Changing any runtime behavior

## AC Context

1. `sidequest/agents/claude_agent.py` exists with `ClaudeAgent`, `ExecutionMode`, `AgentError`, `AgentTimeoutError`
2. `sidequest/orchestrator.py` imports from the new module — no duplicate class definition
3. All existing tests pass with updated imports
4. `_strip_shell_noise` and `RESPONSE_TIMEOUT` live in the new module
