---
story_id: "9-4"
jira_key: "MSSCI-9-4"
epic: "MSSCI-9"
workflow: "tdd"
---
# Story 9-4: Slash commands — /start (load save), /save (persist state), /map

## Story Details
- **ID:** 9-4
- **Jira Key:** MSSCI-9-4
- **Epic:** MSSCI-9 (Discord Bot Foundation)
- **Workflow:** tdd (Test-Driven Development)
- **Points:** 3
- **Priority:** p1
- **Stack Parent:** 9-3 (completed)

## Acceptance Criteria

As a Discord bot, I implement three slash commands to manage game sessions:

1. **`/start [save_name]`** — Load a saved game session
   - Accept optional save name parameter (defaults to "latest")
   - Load GameState from persisted save file
   - Establish player presence and context
   - Return confirmation message with game state summary

2. **`/save [save_name]`** — Persist current session to disk
   - Accept optional save name parameter
   - Serialize current GameState using persistence layer
   - Store in designated saves directory
   - Return confirmation with save metadata (timestamp, player count, etc.)

3. **`/map`** — Display current world map
   - Render ASCII or emoji map of current location
   - Show player positions
   - Show discovered locations and points of interest
   - Return as Discord embed or code block

All commands must:
- Be defined in `sidequest/discord/commands.py`
- Include proper error handling (missing saves, invalid state, etc.)
- Return user-friendly Discord messages
- Log command invocations for debugging
- Work within existing SidequestBot event handler structure

## Implementation Context

**Depends on:** Story 9-3 (SidequestBot foundation with on_ready and player tracking)

**Blocking:** Story 9-7 (Session recovery)

**Related code:**
- `sidequest/discord/` — Discord bot package
- `sidequest/game/session.py` — Session persistence helpers
- `sidequest/game/state.py` — GameState model with save/load
- `sidequest/game/persistence.py` — Low-level save/load logic

## TEA Assessment

**Tests Required:** Yes
**Reason:** Three new slash commands with distinct behavior and error handling

**Test Files:**
- `tests/test_discord_slash_commands.py` - 24 tests for /start, /save, /map commands

**Tests Written:** 24 tests covering 3 ACs + cross-cutting concerns
**Status:** RED (all 24 failing — ImportError on missing command functions)

| AC | Tests | Coverage |
|----|-------|----------|
| AC1: /start | 7 | load save, default to latest, state summary, missing save error, logging, returns GameState |
| AC2: /save | 8 | persist to disk, custom name, roundtrip validity, confirmation with metadata, no-state error, logging |
| AC3: /map | 7 | current location, player positions, discovered locations, code block/embed format, no-state error, logging |
| Integration | 2 | module exports all three, importable alongside bot |

**Handoff:** To Major Winchester for implementation

## Workflow Tracking
**Workflow:** tdd
**Phase:** green
**Phase Started:** 2026-03-17T10:36:36Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17T21:45:00Z | - | - |

## Delivery Findings

No upstream findings at setup stage.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Gap** (non-blocking): AC says commands defined in `sidequest/discord/commands.py` (flat module) but the repo has `sidequest/discord/commands/` (package with `__init__.py`). Tests import from `sidequest.discord.commands` which works for both layouts. Dev should implement in the existing package. Affects `sidequest/discord/commands/__init__.py` (needs command exports). *Found by TEA during test design.*

## Design Deviations

No spec deviations recorded at setup stage.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Command signature uses dependency injection instead of Discord slash command decorators**
  - Spec source: session 9-4, AC cross-cutting
  - Spec text: "Be defined in sidequest/discord/commands.py" and "Work within existing SidequestBot event handler structure"
  - Implementation: Tests use plain async functions with injected saves_dir/state params rather than nextcord slash_command decorators
  - Rationale: Allows unit testing without Discord gateway connection; decorator wiring is an integration concern for Dev
  - Severity: minor
  - Forward impact: Dev must wire the tested functions into actual nextcord slash commands