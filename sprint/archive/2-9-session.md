---
story_id: "2-9"
jira_key: ""
epic: "2"
workflow: "tdd"
---
# Story 2-9: NPC Archetype System

## Story Details
- **ID:** 2-9
- **Epic:** 2 (Genre Packs & Character Creation)
- **Title:** NPC Archetype System
- **Points:** 3
- **Priority:** p2
- **Workflow:** tdd
- **Stack Parent:** none

## Description

Build an NPC archetype system that allows genre packs to define NPC templates/archetypes that can be instantiated into full NPCs. This builds on story 2-8's NPC model and registry.

### Acceptance Criteria

1. **Archetype Model** - Create an `NPCArchetype` Pydantic model that captures NPC template data (name, role, personality traits, stats, equipment templates, dialogue patterns)
2. **Archetype Registry** - Extend the NPC registry with archetype management (list archetypes, get archetype by ID, validate archetype schema)
3. **Archetype Instantiation** - Implement NPC instantiation from archetypes with support for customization (override stats, personality, equipment)
4. **Genre Pack Integration** - Allow genre packs to define archetypes in YAML (under `npcs.archetypes`)
5. **Test Coverage** - Full coverage with tests for archetype definition, loading, instantiation, and customization

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T18:16:55Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T18:16:55Z | - | - |

## Delivery Findings

No upstream findings

## Design Deviations

No deviations recorded
