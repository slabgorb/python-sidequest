---
story_id: "37-1"
jira_key: "none"
epic: "none"
workflow: "tdd"
---
# Story 37-1: Add known_abilities field to Character model

## Story Details
- **ID:** 37-1
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** none

## Context

**Epic 37:** Ability Validation -- Keep Players Honest

This story adds a `known_abilities: list[str]` field to the Character model
so the system can track which abilities a character has actually learned.
The field stores flat ability strings matching the text in progression.yaml.

### Requirements
1. Add `known_abilities: list[str] = []` to `Character` after `progression` (line 141)
2. Field stores flat ability strings matching `progression.yaml` text
3. Must serialize/deserialize correctly with GameState save/load
4. Old saves without the field must load cleanly (Pydantic default handles this)

### Key Files
- `sidequest/game/character.py` -- Character model (class at line 115, insert after line 141)
- `sidequest/game/state.py` -- GameState save/load
- `genre_packs/elemental_harmony/progression.yaml` -- source of ability strings

### Design Notes
- The field is a simple `list[str]` with Pydantic default `[]`
- No validation logic in this story -- just the field and serialization
- Backward compatibility is free via Pydantic's default factory
- Existing tests for Character and GameState round-trip should still pass

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-22T12:00:00

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T12:00:00 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

Agents log spec deviations as they happen -- not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
