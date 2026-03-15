---
story_id: "E1-7"
jira_key: "none"
epic: "E1"
workflow: "tdd"
---
# Story E1-7: Claude team mode orchestration

## Story Details
- **ID:** E1-7
- **Jira Key:** none (no Jira)
- **Epic:** E1 (Core Storytelling Loop)
- **Workflow:** tdd
- **Type:** refactor
- **Points:** 5
- **Priority:** p0
- **Assignee:** keithavery
- **Stack Parent:** none

## Story Context

Replace pexpect-based process coordination with Claude team mode for agent orchestration. The current implementation uses subprocesses and pexpect for inter-agent communication, which is fragile and difficult to maintain. Claude team mode provides native support for coordinated multi-agent work with better error handling, state management, and narrative context preservation.

**User Memory:** See project_claude_team_mode.md for decision rationale.

## Workflow Tracking
**Workflow:** tdd (Test-Driven Development)
**Phase:** verify
**Phase Started:** 2026-03-15T14:02:58Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T13:37:45Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No deviations recorded yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

## TEA Assessment

### RED Phase — Failing Tests Written

**Test file:** `tests/test_orchestrator_sdk.py`
**Test count:** 49 failing tests across 11 test classes

**Coverage by acceptance criteria:**

| AC | Description | Tests |
|----|-------------|-------|
| AC1 | ClaudeAgent with two execution modes | 10 tests (import, init, mode, model, session_id) |
| AC2 | Headless mode via `claude -p` subprocess | 8 tests (CLI flags, system prompt, session-id, JSON output, model, permissions) |
| AC3 | Tmux mode with visible panes | 4 tests (create session, naming, teardown, send-keys) |
| AC4 | Orchestrator lifecycle in both modes | 7 tests (agent creation, prompts, mode propagation, start/stop) |
| AC5 | Message passing orchestrator-to-agents | 5 tests (routing, context, world_state calls, state patches) |
| AC6 | Session persistence via --session-id | 2 tests (same ID across sends, resume flag) |
| AC7 | Error handling (timeouts, failures) | 5 tests (timeout, non-zero exit, invalid JSON, graceful fallback) |
| AC8 | No pexpect dependency | 1 test (source scan) |

**Architecture decisions encoded in tests:**
- Two modes: `ExecutionMode.HEADLESS` (production) and `ExecutionMode.TMUX` (debug)
- Headless: `claude -p --session-id UUID --system-prompt "..." --output-format json --model MODEL`
- Tmux: agents in named tmux panes, messages via `tmux send-keys`
- Custom exceptions: `AgentError`, `AgentTimeoutError`
- Orchestrator accepts mode flag, defaults to headless
- No Anthropic API SDK — uses `claude` CLI via subprocess only

**Design deviation:** Originally planned to use `anthropic` Python SDK. Changed to CLI subprocess approach because user has no API key (Claude Max subscription, CLI only).