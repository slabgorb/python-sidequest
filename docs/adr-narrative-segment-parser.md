# ADR: Narrative Segment Parser — Speaker Attribution via Regex

**Status:** Accepted
**Date:** 2026-03-21 (retrospective)

## Context

The voice pipeline needs to know WHO is speaking to select the right voice. Claude's narrator agent produces prose with natural dialogue attribution:

> "You'll find no mercy here," growled Aldric, drawing his blade.

The system needs to extract: segment "You'll find no mercy here" → speaker Aldric; segment "drawing his blade" → speaker narrator. Each speaker maps to a different voice preset (Aldric gets a gruff voice, narration gets the narrator voice).

## Decision

**`NarrativeSegmentParser` uses priority-ordered regex patterns to detect dialogue tags and attribute speech to characters. Non-dialogue text defaults to the narrator voice.**

### Pattern Priority

| Priority | Pattern | Example Match |
|----------|---------|---------------|
| 1 | QUOTE_NAME_VERB | "text," said Aldric |
| 2 | QUOTE_VERB_NAME | "text," growled the innkeeper |
| 3 | TAG_THEN_QUOTE | Aldric said, "text" |
| 4 | QUOTE_THE_NAME_VERB | "text," the old woman whispered |

Patterns are evaluated in order. First match wins for each dialogue segment.

### Why Regex, Not LLM

**Speed.** Parser runs on every narrative response. Regex takes <1ms. An LLM call would add 2-5s to every turn's voice pipeline.

**Determinism.** Same text always produces same segments. Essential for testing and debugging the voice pipeline.

**Good enough.** Literary dialogue attribution follows well-established conventions. Four regex patterns cover >95% of Claude's output because Claude itself follows these conventions.

### Known Limitations

- Nested quotes ("He said 'she told me "run"'") may misparse
- Thoughts vs speech distinction not handled (both become voiced)
- Unusual attribution styles (e.g., no dialogue tag, just context) fall back to narrator

These are acceptable trade-offs — the failure mode is always "use narrator voice," never silence or crash.

## Implementation

`sidequest/voice/parser.py` — `NarrativeSegmentParser` with four compiled regex patterns
