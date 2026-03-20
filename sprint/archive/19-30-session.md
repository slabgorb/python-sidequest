---
story_id: "19-30"
jira_key: none
epic: 19
workflow: trivial
---

# 19-30: Update /help text with all registered commands

## Story Context
The /help command currently lists only /start, /save, /map, /turn, and /help. Bot registers 12 slash commands total. Update help text to include all registered commands.

## SM Assessment
Trivial 1-point story. Single file change to help.py COMMANDS_TEXT constant. Tests exist and should be updated to verify new commands appear.

## Design Deviations

### Dev (implementation)
None expected — straightforward text update.

## Workflow Tracking
- [x] setup
- [ ] implement
- [ ] review
- [ ] finish