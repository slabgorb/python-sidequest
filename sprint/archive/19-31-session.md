---
story_id: "19-31"
jira_key: none
epic: 19
workflow: trivial
---

# 19-31: Rename /start command or add /load alias

## Story Context
/start currently loads a saved game session but "start" implies beginning a new game. Add /load as a non-breaking alias that calls the same handler, and update /start description for clarity.

## SM Assessment
1-point trivial story. Add /load slash command registration pointing to same start_command handler. Update /start description. Test.

## Design Deviations

### Dev (implementation)
- None expected — straightforward alias wiring.

## Workflow Tracking
- [x] setup
- [ ] implement
- [ ] review
- [ ] finish