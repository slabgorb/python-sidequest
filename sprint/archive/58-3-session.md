---
story_id: "58-3"
jira_key: ""
epic: "58"
workflow: "tdd"
---
# Story 58-3: Extract PromptBuilder — move _build_agent_context and scenario injection to dedicated class

## Story Details
- **ID:** 58-3
- **Title:** Extract PromptBuilder — move _build_agent_context and scenario injection to dedicated class
- **Points:** 5
- **Workflow:** tdd
- **Repos:** sidequest
- **Branch:** feat/58-3-extract-prompt-builder
- **Stack Parent:** 58-2 (feat/58-2-lazy-genre-binding)

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-24

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- **Added intent_router param to PromptBuilder constructor**
  - Spec source: context-story-58-3.md, Constructor Signature
  - Spec text: Constructor accepts "genre_pack, state, wish_engine, lore_retriever, npc_prompt_builder"
  - Implementation: Added `intent_router` as a 6th optional param (default None)
  - Rationale: NPC context routing requires intent_router._extract_target_npc() to identify target NPC. Without it, NPC context always falls back to full state JSON dump.
  - Severity: minor
  - Forward impact: none — additive optional param, existing callers unaffected

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/prompt_builder.py` - NEW: PromptBuilder class with build_context() and inject_scenario_context()
- `sidequest/orchestrator.py` - Added prompt_builder init, _sync_prompt_builder_state(), shim methods
- `tests/conftest.py` - Use real IntentRouter in mock fixture instead of MagicMock
- `tests/test_merchant_context_wiring.py` - Updated patch target to sidequest.prompt_builder
- `tests/test_world_state_structured.py` - Fixed detached state variable in test

**Tests:** 7997/7997 passing (GREEN)
**Branch:** feat/58-3-extract-prompt-builder (pushed)

**Handoff:** To reviewer

## Delivery Findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No upstream findings during implementation.
