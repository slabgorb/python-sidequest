---
story_id: "19-23"
jira_key: "none"
epic: "19"
workflow: "tdd"
---

# Story 19-23: Instantiate SlashCommandRouter at orchestrator init with built-in commands

## Story Details
- **ID:** 19-23
- **Epic:** 19 (Integration Wiring Catch-Up)
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** none
- **Priority:** p1
- **Points:** 2

## Story Context

This is an **Integration Wiring** story. The `SlashCommandRouter` class has been built and tested (from story 19-13) but is not yet instantiated at orchestrator startup. Currently, slash commands are handled ad-hoc without a unified router.

**Current State:**
- `SlashCommandRouter` exists in `sidequest/discord/slash_command_router.py`
- It has been tested with player input and intent routing
- It is **not** instantiated in the orchestrator
- Slash command handling is currently scattered/ad-hoc

**Target State:**
- Instantiate `SlashCommandRouter` at orchestrator initialization
- Wire Discord slash commands through the router instead of handling them ad-hoc
- Commands pass through the unified routing interface

## Acceptance Criteria

1. SlashCommandRouter is instantiated in Orchestrator.__init__() with built-in commands (start, save, map, help, inventory, stats)
2. All Discord slash commands route through SlashCommandRouter instead of ad-hoc handlers
3. Router maintains the player input + intent route interface from 19-13
4. Tests verify slash commands execute through the router and work end-to-end
5. No duplicate command registration or handling logic

## Built-in Commands to Register

The following Discord slash commands exist in sidequest/discord/commands/:

- `start` — Load a saved game session
- `save` — Save the current game
- `map` — Show current area map
- `help` — Show help and game info
- `inventory` — Show character inventory
- `stats` — Show session statistics

These commands are currently registered on the Discord bot via decorators. The story wires them through SlashCommandRouter so they're called consistently through a unified interface.

## Workflow Tracking

**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-19T11:55:32Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 | 2026-03-19T11:55:32Z | 11h 55m |
| red | 2026-03-19T11:55:32Z | - | - |

## Delivery Findings

No upstream findings.

## Sm Assessment

Wire SlashCommandRouter into orchestrator init. Routes existing slash commands through centralized router. TDD workflow.

## Design Deviations

No design deviations recorded.