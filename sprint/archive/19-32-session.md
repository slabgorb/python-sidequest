---
story_id: "19-32"
jira_key: none
epic: 19
workflow: trivial
---

# 19-32: Fix geography duplication in narrator prompt

## Story Context

The orchestrator injects `[GEOGRAPHY]` as a separate section (orchestrator.py ~line 371) AFTER already including geography in the `[LORE]` section via `format_lore_context()`. This means geography appears twice in every agent's prompt, wasting tokens.

## SM Assessment

1-point trivial fix. Remove the duplicate `[GEOGRAPHY]` injection since `format_lore_context()` already includes geography in the `[LORE]` section.

## Design Deviations

### Dev (implementation)

_None — straightforward removal of duplicate injection._

## Workflow Tracking

- [x] setup
- [x] implement
- [ ] review
- [ ] finish