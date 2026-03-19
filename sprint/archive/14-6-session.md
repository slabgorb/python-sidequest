---
story_id: "14-6"
jira_key: "no-jira"
epic: "14"
workflow: "tdd"
---
# Story 14-6: Discord /stats command — session statistics, player highlights, and fun game metrics

## Story Details
- **ID:** 14-6
- **Jira Key:** no-jira
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-19T11:20:58Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T11:20:58Z | - | - |

## Story Context

### Title
Discord /stats command — session statistics, player highlights, and fun game metrics

### Description
Implement a Discord slash command `/stats` that provides in-session analytics: turn count, player action distribution, trope stage progression, and fun metrics like "Biggest Bluff", "Most Creative Action", "Damage Dealt", etc.

### Acceptance Criteria
1. Command displays per-player stats (actions submitted, trope stage, damage dealt)
2. Session-level stats (turn count, total actions, elapsed time in-game)
3. Fun metrics tracked (biggest bluff, most creative, etc.) with emoji/badges
4. Stats refresh on-demand via the command (no caching)
5. Stats embed is readable and properly formatted in Discord
6. Stats are persisted in MultiplayerSession state between turns
7. No impact on existing turn mechanics or message delivery

### Story Context (Epic 14)
Part of Epic 14: Discord Session Quality of Life, Phase 2. This story extends the turn reminder and drop-in/drop-out features with a fun stats dashboard. Complements FR41 (session analytics) from the PRD.

### Dependencies
- Epic 9/10: Discord Bot Core + Session Management
- Epic 11: Perception & Asymmetric Information (stats reflect true game state)
- Story 14-1 through 14-5: All prior QoL features already delivered

### Technical Notes
- Stats data structure: `SessionStats` Pydantic model in `sidequest/game/session_stats.py`
- Stats tracking in `MultiplayerSession.stats` attribute
- Slash command handler in `sidequest/discord/bot.py` (follows pattern of existing commands)
- Fun metrics computed on-demand from `actions` history and character progression
- No algorithmic complexity -- mostly display and aggregation

## Delivery Findings

No upstream findings.

## Design Deviations

No design deviations logged.
