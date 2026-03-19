---
story_id: "19-7"
jira_key: "none"
epic: "19"
workflow: "tdd"
---
# Story 19-7: Logging cleanup and source labeling

## Story Details
- **ID:** 19-7
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 2
- **Epic:** 19 (Integration Wiring Catch-Up)

## Story Description

Fix duplicate log handler attachment on restart. Ensure all modules use `__name__`-based loggers for source identification. Update formatter to bracket logger names for readability. Prevent test runs from polluting the discord.log file.

**Acceptance Criteria:**
1. Guard against duplicate FileHandler attachment when app restarts
2. Verify all modules use `logging.getLogger(__name__)` for source identification
3. Update log format to show bracketed source names (e.g., `[sidequest.orchestrator]`)
4. Separate test logging from production logging — tests should not write to discord.log

**Context:**
- Current logging setup is in `main.py:87-97`
- Default log format needs formatter update to include source bracket
- Test runs are currently polluting `~/.sidequest/logs/discord.log`
- Some modules may be using string logger names or missing `__name__` references

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-19T13:39:38Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T13:38:50Z | 2026-03-19T13:39:38Z | 48s |
| red | 2026-03-19T13:39:38Z | - | - |

## Delivery Findings

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Sm Assessment

Logging cleanup — fix duplicate handlers, consistent source labels, proper log format. 2-point housekeeping story.

## Design Deviations

No deviations logged.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->