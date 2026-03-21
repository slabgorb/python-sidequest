# ADR: Session Persistence — JSONL Narrative Log and "Previously On..." Recap

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Players stop and resume game sessions. When they come back, they need context: where were they, what was happening, who was around? A tabletop DM handles this with a "Previously, on our adventure..." recap. SideQuest needs the same, automatically.

Two persistence needs:
1. **Game state** — structured data (characters, quests, location, combat)
2. **Narrative history** — what actually happened in the story

## Decision

**Game state persists as JSON (Pydantic model dump). Narrative history persists as an append-only JSONL log. On session resume, a recap is generated from the log.**

### Dual Persistence

| What | Format | File | Why |
|------|--------|------|-----|
| Game state | JSON | `state.json` | Structured, queryable, Pydantic serializable |
| Narrative log | JSONL | `narrative_log.jsonl` | Append-only, one event per line, streamable |

### Narrative Log Format

Each line is a JSON object representing one narrative event:

```json
{"turn": 12, "agent": "narrator", "input": "I search the chest", "response": "Inside the chest...", "location": "dungeon_vault", "timestamp": "2026-03-19T22:15:00Z"}
{"turn": 13, "agent": "combat", "input": "I attack the skeleton", "response": "Your blade strikes...", "location": "dungeon_vault", "timestamp": "2026-03-19T22:16:30Z"}
```

**Why JSONL, not a single JSON array?**
- Append-only: writing a new event doesn't require reading/rewriting the entire file
- Crash-safe: partial writes lose at most one event, not the entire log
- Streamable: can process the log line-by-line for large sessions
- Diffable: each turn is one line in version control

### Session Resume Recap

The `SessionManager` generates a recap from the narrative log + current state:

```python
class SessionManager:
    def load(self, save_dir: Path) -> SessionResult:
        state = GameState.model_validate_json(save_dir / "state.json")
        log = NarrativeLog.load(save_dir / "narrative_log.jsonl")
        recap = self._generate_recap(state, log)
        return SessionResult(state=state, recap=recap)

    def _generate_recap(self, state, log):
        # Extract: character names, last location, recent events
        # Format as: "Previously, [character] was in [location]..."
        # Include last 3-5 narrative beats for context
```

The recap is injected into the narrator's first turn prompt, providing continuity without the agent needing to read the full log.

### Auto-Save

The orchestrator auto-saves after every turn:
- `state.json` — full GameState dump
- `narrative_log.jsonl` — append the new turn's event

Auto-save directory is separate from manual saves, preventing accidental overwrites.

### Journey Summary

At session end, `generate_journey_summary()` produces a human-readable recap of progression events (level-ups, affinity tier changes, item evolutions). This summary is written to the narrative log as a special "session_end" event.

## Consequences

**Positive:**
- Crash-safe: JSONL loses at most one event on unexpected shutdown
- Automatic recap: players get context without manual note-taking
- Structured + narrative dual persistence covers both query and replay needs
- Append-only log is cheap and fast

**Negative:**
- JSONL files grow unbounded over long campaigns — may need rotation or archiving
- Recap generation is heuristic — may not capture what the player considers most important
- Dual format means two files to manage per save slot
- No log compaction — old events stay in the file forever
