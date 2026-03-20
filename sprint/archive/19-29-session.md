---
story_id: "19-29"
jira_key: "none"
epic: "19"
workflow: "trivial"
---
# Story 19-29: Wire /volume slash command registration on Discord bot

## Story Details
- **ID:** 19-29
- **Jira Key:** none
- **Epic:** 19 (Integration Wiring Catch-Up)
- **Workflow:** trivial
- **Stack Parent:** none

## Context

Story 20-7 implemented the `/volume` command logic in `sidequest/discord/commands/volume.py` with:
- `volume_command()` — set or display volume levels
- `restore_guild_volumes()` — restore saved volume settings per guild

The command is already imported in `sidequest/discord/commands/__init__.py` and needs registration via `@self.slash_command()` in `bot.py._register_slash_commands()`. This follows the same pattern as `/equip`, `/use`, and `/drop` from story 19-27.

## Workflow Tracking
**Workflow:** trivial
**Phase:** implement
**Phase Started:** 2026-03-19T22:49:56Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T19:00:00Z | 2026-03-19T22:49:56Z | 3h 49m |
| implement | 2026-03-19T22:49:56Z | - | - |

## Sm Assessment

Wire /volume slash command registration. 1-point trivial. Volume command logic exists in volume.py, import exists in __init__.py — just needs @self.slash_command() registration in bot.py.

## Delivery Findings

No upstream findings.

## Design Deviations

### Dev (implementation)
- No deviations from spec.