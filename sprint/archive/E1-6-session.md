---
story_id: "E1-6"
jira_key: "none"
epic: "E1"
workflow: "tdd"
---
# Story E1-6: LLM-based intent router

## Story Details
- **ID:** E1-6
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-15T13:29:23Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T13:21:58Z | - | - |

## Delivery Findings

No upstream findings

## Design Deviations

No design deviations

## TEA Assessment

### RED Phase — Failing Tests Written

**Test file:** `tests/test_intent_router.py`
**Test count:** 48

#### Coverage by Acceptance Criteria

| AC | Description | Tests |
|----|-------------|-------|
| AC1 | IntentRoute model + Intent enum | 8 model tests + 6 enum tests |
| AC2 | classify() contract (returns IntentRoute, passes context to LLM) | 5 tests |
| AC3 | Correct classification of combat, dialogue, exploration, inventory, world query, meta | 10 tests |
| AC4 | Multi-agent routing (combat+narrator, npc+world_state) | 3 tests |
| AC5 | Art generation trigger | 3 tests |
| AC6 | Orchestrator integration (agent names, default mappings) | 2 tests |
| AC7 | Edge cases — empty input, gibberish, malformed JSON, missing fields, unknown intent/agent | 6 tests |
| — | Classification prompt structure | 5 tests |

#### Module Interface Defined

- `IntentRoute` — Pydantic model: intent, agents, confidence, reasoning, trigger_art, primary_agent property
- `IntentRouter` — class with `classify(player_input, game_state)` and `build_classification_prompt()`
- `Intent` — enum: COMBAT, DIALOGUE, EXPLORATION, INVENTORY, WORLD_QUERY, META
- `VALID_AGENTS` — set of orchestrator agent names
- `DEFAULT_AGENT_FOR_INTENT` — fallback mapping from intent to primary agent
- Graceful fallback to narrator/exploration on any LLM parse failure