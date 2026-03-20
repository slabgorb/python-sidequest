---
story_id: "27-5"
jira_key: "none"
epic: "27"
workflow: "trivial"
---
# Story 27-5: Agency rule deduplication

## Story Details
- **ID:** 27-5
- **Title:** Agency rule deduplication
- **Points:** 2
- **Jira Key:** none (personal project)
- **Workflow:** trivial
- **Stack Parent:** none

## Context
The GamePromptComposer is now live in the orchestrator (27-4 complete). This story removes the now-redundant agency rule duplications from:
1. Four agent system prompts (narrator, combat, npc, world_state)
2. Four `<rule>` tags in `genre_packs/low_fantasy/prompts.yaml` (agency and self-check rules)

These rules are now injected by the composer in the PRIMACY zone via `PromptComposer._BASE_CRITICAL`, so the scattered copies are dead code.

## Workflow Tracking
**Workflow:** trivial
**Phase:** setup
**Phase Started:** 2026-03-20

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No deviations yet.

## Acceptance Criteria

1. **Deduplication** — Agency rules exist in exactly 1 place: `PromptComposer._BASE_CRITICAL`
   - No `<rule name="agency">` tags in `genre_packs/low_fantasy/prompts.yaml`
   - No `<rule name="self-check">` tags in `genre_packs/low_fantasy/prompts.yaml`
   - No `[Agency Rules]` text block in any agent `*_SYSTEM_PROMPT` constant

2. **Injection verification** — Agency rules appear in assembled prompts via the composer
   - Add a test that calls `GamePromptComposer.compose_system_prompt("narrator", game_state)` and asserts `_BASE_CRITICAL` rules appear in the PRIMACY zone
   - Repeat for all 4 agents

3. **No functional change** — Prompt output for agency/self-check is functionally identical
   - Snapshot test comparing old prompts (with duplicated rules) vs. new prompts (with injected rules) should show zero difference in agency rule text
   - The only difference should be the **location** in the prompt (PRIMACY zone via composer, not ad-hoc in the middle)

4. **Genre pack compatibility** — Genre packs can still add/override rules
   - Verify that low_fantasy `rule_tiers` (if any exist) are still merged correctly by `PromptComposer._merge_rule()`
   - Confirm critical rules cannot be removed (though they can be extended per-agent)
