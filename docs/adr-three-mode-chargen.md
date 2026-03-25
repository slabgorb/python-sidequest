# ADR: Three-Mode Character Creation — Menu, Guided, and Freeform

**Status:** Accepted
**Date:** 2026-03-25 (retrospective)
**Extends:** ADR: Character Builder State Machine

## Context

The original character builder was a guided scene walkthrough: the genre pack defines scenes, each scene presents choices, the player picks one or types freeform. This works well for players who enjoy narrative character creation — but not everyone does.

Playtesting revealed three distinct player preferences:

1. **"Just let me pick from a list."** Experienced RPG players who know what they want. The narrative scenes are a barrier.
2. **"Walk me through it."** New players who want guidance. The original design serves them well.
3. **"Let me describe my character."** Creative players who want to write a paragraph and have the system figure out the mechanics.

## Decision

**Character creation supports three modes. The player chooses on entry. All three produce the same `Character` model output.**

### Menu-Driven

Quick selection from genre-defined options:
- Pick race from list
- Pick class from list
- Allocate stats (point buy or standard array per genre rules)
- Pick starting equipment
- Name your character
- Done in 60 seconds

### Guided Conversation

The original scene-based creation:
- Walk through genre-defined narrative scenes
- Each scene presents choices with mechanical effects
- Freeform answers parsed for narrative hooks
- Stats generated based on accumulated choices
- Takes 5-10 minutes, produces richer narrative hooks

### Freeform

Write a character description in natural language:
- "A scarred blacksmith who left her forge after a fire killed her apprentice. Strong but haunted. Carries a hammer she can't put down."
- The `FreeformParser` extracts: race hints, class hints, personality traits, narrative hooks, equipment
- System fills in mechanical gaps with genre-appropriate defaults
- Player confirms or adjusts

### Architecture

```
CharacterBuilder (state machine)
  ├── MenuMode — list-based selection, minimal interaction
  ├── GuidedMode — scene walkthrough (original)
  └── FreeformMode → FreeformParser → LLM extraction → confirmation
```

All three modes use the same `CharacterBuilder` state machine but enter at different states and skip different phases.

## Consequences

- `FreeformParser` depends on LLM to extract structured data from prose — adds one LLM call during creation
- Genre packs define options for all three modes in `char_creation.yaml`
- Menu mode needs no LLM calls — pure data lookup
- The Character model is identical regardless of creation mode — downstream systems don't know how the character was created
