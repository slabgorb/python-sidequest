# ADR: Freeform Character Parser — Prose-to-Structured Extraction with Fallback

**Status:** Accepted
**Date:** 2026-03-21 (retrospective)

## Context

The `CharacterBuilder` state machine guides players through genre-defined creation scenes. But some players want to skip the guided flow and just describe their character: "I'm a grizzled half-orc ranger who lost his family to a dragon and now hunts alone in the Thornwood."

This prose contains extractable structure: name (unspecified), race (half-orc), class (ranger), backstory (family killed by dragon), goals (implied: revenge/solitude). The system should accept this and populate a Character model.

## Decision

**`parse_freeform_character()` uses Claude CLI to extract structured fields from prose. On Claude failure or invalid JSON, it falls back to keyword-based heuristic parsing.**

### Extraction Chain

```
Player prose ("I'm a grizzled half-orc ranger...")
  → Claude CLI extraction (structured JSON output)
    → Success: populate Character model
    → Failure (timeout, invalid JSON, network):
      → Keyword heuristic parsing
        → Match race/class keywords against genre pack definitions
        → Extract quoted names
        → Infer goals from context words
```

### Fields Extracted

| Field | Claude Extraction | Keyword Fallback |
|-------|------------------|-----------------|
| name | NLP extraction | Quoted strings or capitalized nouns |
| race | Contextual understanding | Exact match against genre pack races |
| class | Contextual understanding | Exact match against genre pack classes |
| relationships | Narrative comprehension | Not attempted |
| goals | Inference from context | Not attempted |
| emotional_state | Tone analysis | Default: "determined" |

### Why Two Levels?

The Claude extraction handles ~95% of cases well. The keyword fallback ensures the game never stalls on character creation — even if Claude is down, the player gets a character (albeit less nuanced).

The fallback produces a "good enough" character that the player can refine through gameplay. Missing fields (relationships, goals) are populated by the narrator agent as the story develops.

## Implementation

`sidequest/game/freeform_parser.py` — `parse_freeform_character()` function
