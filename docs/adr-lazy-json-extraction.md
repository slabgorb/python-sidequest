# ADR: Lazy JSON Extraction — Three-Tier Fallback for LLM Outputs

**Status:** Accepted
**Date:** 2026-03-21 (retrospective)

## Context

Every agent that consumes structured output from Claude via `claude -p` faces the same problem: Claude's response format is unpredictable. Sometimes it returns raw JSON. Sometimes it wraps JSON in markdown code fences. Sometimes it adds preamble text before the JSON. The prompt says "return JSON only" but Claude is probabilistic — it doesn't always comply.

This affects MusicDirector, SubjectExtractor, WorldState, and any future agent that needs structured output.

## Decision

**A three-tier extraction fallback attempts progressively looser parsing until valid JSON is found. Failure returns None — never raises exceptions.**

### Extraction Chain

```
1. json.loads(raw_text)         → Direct parse (Claude returned clean JSON)
   ↓ fails
2. Extract from ```json``` fence → Strip markdown code fence wrapper
   ↓ fails
3. Regex: first { ... } block   → Find JSON object in freeform text
   ↓ fails
4. Return None                   → Graceful degradation, caller decides fallback
```

### Why Not Stricter Prompting?

We tested explicit instructions ("respond with ONLY valid JSON, no markdown, no explanation"). Claude complies ~90% of the time. The remaining 10% would crash the game. A 10% crash rate on every LLM call is unacceptable for a real-time game.

### Why Not a Shared Utility?

The pattern is currently duplicated across agents. It SHOULD be extracted to a shared utility (`sidequest/agents/json_utils.py` or similar). This ADR documents the decision to tolerate Claude's variability; the deduplication is a future cleanup.

## Implementation

- `sidequest/agents/music_director.py` — `_extract_json()`
- `sidequest/media/subject_extractor.py` — similar inline implementation
