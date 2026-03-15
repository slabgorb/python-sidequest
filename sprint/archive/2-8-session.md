---
story_id: "2-8"
jira_key: ""
epic: "2"
workflow: "tdd"
---

# Story 2-8: NPC Registry and Persistence

## Story Details

- **ID:** 2-8
- **Title:** NPC Registry and Persistence
- **Epic:** 2 (Genre Packs & Character Creation)
- **Points:** 5
- **Priority:** p1
- **Workflow:** tdd
- **Repos:** sidequest
- **Stack Parent:** none

## Description

Build an NPC registry and persistence system for the sidequest game. This system will:

1. Create a unified NPC model (similar to the Character model) that combines narrative and mechanical aspects
2. Implement a registry to manage all NPCs in the game world
3. Add persistence layer to save/load NPCs from the session
4. Support NPC creation from genre-defined archetypes
5. Enable lookup and manipulation of NPCs during gameplay

## Acceptance Criteria

- [ ] AC1: NPC model supports both narrative (description, personality, role) and mechanical (stats, disposition) data
- [ ] AC2: NPCRegistry can be instantiated, NPCs added/retrieved/updated/removed
- [ ] AC3: NPCs can be serialized to JSON and loaded back with full fidelity
- [ ] AC4: Registry integrates with GameState persistence (save/load cycle)
- [ ] AC5: NPC lookup by ID and by role/type is efficient and well-tested
- [ ] AC6: All code has type hints; mypy passes; 90%+ test coverage

## Technical Context

**Related Stories:**
- 2-4: CharacterBuilder Model (defines pattern for unified models)
- 2-5: Character Creation Scene Definitions (genre integration pattern)
- 2-6: Character Creation CLI Flow (persistence integration pattern)

**Related Components:**
- `sidequest/game/character.py` - Reference implementation (unified character model)
- `sidequest/game/state.py` - GameState for save/load/patch
- `sidequest/game/session.py` - Session persistence helper
- `sidequest/genre/models.py` - Pydantic models reference

**Key Design Patterns:**
1. Unified model combining narrative + mechanical data (like Character)
2. State management through GameState patching
3. Persistence through JSON serialization with Pydantic

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T14:15:00Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15 | - | - |

## Delivery Findings

No upstream findings at setup.

## Design Deviations

None at setup.

## Branch

**Branch Name:** feat/2-8-npc-registry-persistence
**Created:** 2026-03-15
