---
story_id: "58-1"
jira_key: ""
epic: "58"
workflow: "trivial"
---
# Story 58-1: Extract ClaudeAgent to sidequest/agents/claude_agent.py — standalone subprocess wrapper

## Story Details
- **ID:** 58-1
- **Epic:** 58 - Orchestrator Decomposition
- **Workflow:** trivial
- **Points:** 2
- **Priority:** p1
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** trivial
**Phase:** setup
**Phase Started:** 2026-03-24T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24 | - | - |

## Story Description

Extract the `ClaudeAgent` subprocess wrapper from `sidequest/orchestrator.py` into a standalone module at `sidequest/agents/claude_agent.py`. This is the first decomposition task in Epic 58 (Orchestrator Decomposition), preparing for lazy genre binding and service extraction.

**Current state:** The `_call_claude()` method in orchestrator.py handles subprocess communication with the Claude CLI.

**Target state:** Extract this into a reusable `ClaudeAgent` class that can be:
- Imported independently
- Tested without orchestrator context
- Reused across multiple agent types
- Maintained as a clean contract between orchestrator and subprocess layer

## Delivery Findings

### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/claude_agent.py` - **CREATE** — ClaudeAgent, ExecutionMode, AgentError, AgentTimeoutError, RESPONSE_TIMEOUT, _strip_shell_noise, AgentSession alias
- `sidequest/orchestrator.py` - **MODIFY** — Removed moved code, added re-export imports from new module, removed unused stdlib imports (enum, uuid, subprocess)

**Tests:** 7927/7927 passing (GREEN)
**Branch:** feat/58-1-extract-claude-agent (pushed)

**Handoff:** To SM for review/finish
