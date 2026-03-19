---
story_id: "19-20"
jira_key: null
epic: "19"
workflow: "tdd"
---
# Story 19-20: Sanitize all player-facing error messages — no Python internals to Discord

## Story Details
- **ID:** 19-20
- **Title:** Sanitize all player-facing error messages — no Python internals to Discord
- **Jira Key:** Not assigned (JIRA_KEY: none)
- **Epic:** 19 (Integration Wiring Catch-Up)
- **Workflow:** tdd
- **Type:** refactor
- **Points:** 3
- **Priority:** p1
- **Repos:** sidequest (.)
- **Stack Parent:** none

## Context

This story is part of Epic 19 (Integration Wiring Catch-Up), a push to connect built-but-disconnected subsystems to live entry points. Story 19-20 focuses on error handling and user experience.

### Current State

Errors currently leak Python internals, tracebacks, and exception details to Discord players. Players see cryptic messages like:

```
KeyError: 'npc_id'
Traceback (most recent call last):
  File "orchestrator.py", line 145, in handle_player_input
    npc = self.state.npcs[intent.npc_id]
...
```

### Acceptance Criteria

1. All unhandled exceptions in `orchestrator.handle_player_input()` are caught and converted to generic player-facing messages
2. Error messages shown to players contain no:
   - Python module names or file paths
   - Variable names or code references
   - Traceback information
   - Internal error codes or exception types
3. Errors logged server-side (to discord.log) retain full context for debugging
4. All error paths are covered by tests (TDD workflow)
5. Common error scenarios (missing NPC, invalid input, state corruption) have specific but generic messages

### Example Conversions

| Internal Error | Player Message |
|---|---|
| `KeyError: 'npc_id'` | "Hmm, I couldn't find that character." |
| `ValueError: invalid_action` | "That action isn't valid right now." |
| `AttributeError: 'NoneType'` | "Something went wrong. Let me check the world state." |
| `RuntimeError: render failed` | "I'm having trouble visualizing that. Please try again." |

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-19T11:09:47Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T11:08:54Z | 2026-03-19T11:09:47Z | 53s |
| red | 2026-03-19T11:09:47Z | - | - |

## Delivery Findings

No upstream findings at setup phase.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Sm Assessment

Story 19-20 set up and ready. Builds on 19-19's `sanitize_error_for_player()` — this story wires it into all error paths. TDD workflow, peloton execution.

## Design Deviations

None at setup phase.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->