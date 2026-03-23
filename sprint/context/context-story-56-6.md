---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-6: Cumulative memory layer — cross-session NPC enrichment via RAG

## Business Context

This is the moat. After each scenario run, NPC backstory discovered by players becomes permanent world knowledge. Next run — possibly with a completely different player character — Marco the bartender is a richer person. His daughter's illness, his gambling debt, his past as an informant: these facts now *exist* in the world because a prior detective dug them out.

The cumulative layer is about **world depth, not relationship memory**. The NPCs don't remember the player (the player might be someone new each run). The NPCs become deeper *characters* because the system has unlocked their backstory tiers. Marco volunteers depth-1 facts to *any* detective now, not because he trusts them, but because those facts are now part of who he is in this world.

For campaigns, the mechanism is different — it *is* relationship memory. The tavern keeper remembers *you* because you've visited six times. But for scenarios, it's purely NPC enrichment: the world gets deeper, the player is just whoever walks in.

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/scenario/archiver.py` | New file: `SessionArchiver` — extracts key discoveries, writes session_archive.jsonl, updates depth_unlocks.yaml |
| `sidequest/lore/retriever.py` | Add `scenario_cumulative` as valid source type for `LoreFragment` |
| `sidequest/orchestrator.py` | Call `SessionArchiver.archive()` on scenario session end. Index cumulative fragments into RAG retriever on scenario init. |
| `sidequest/game/depth_tracker.py` | Add `save()` call at session end, `load()` at session start (created in 56-3) |

### SessionArchiver

```python
class SessionArchiver:
    def __init__(self, cumulative_dir: Path):
        self.cumulative_dir = cumulative_dir

    def archive(self, state: GameState, assignment: ScenarioAssignment,
                depth_tracker: DepthTracker, clue_runtime: ClueGraphRuntime,
                score: SessionScore) -> None:
        """Write post-session data to cumulative directory."""
        # 1. Append session summary to session_archive.jsonl
        self._append_session_record(state, assignment, clue_runtime, score)
        # 2. Save depth tracker state
        depth_tracker.save(self.cumulative_dir / "depth_unlocks.yaml")
        # 3. Extract lore fragments from discoveries for RAG indexing
        self._extract_cumulative_fragments(state, clue_runtime)

    def _append_session_record(self, ...):
        """Append one JSON line to session_archive.jsonl."""
        record = {
            "session_id": state.session_id,
            "timestamp": datetime.now().isoformat(),
            "assignment": assignment.model_dump(),
            "outcome": "solved" if clue_runtime.evidence_completeness() >= 0.8 else "unsolved",
            "scenes_used": state.scene_count,
            "false_accusations": state.false_accusation_count,
            "clues_found": sorted(clue_runtime.discovered),
            "clues_missed": sorted(clue_runtime.active_nodes - clue_runtime.discovered),
            "npc_interrogations": depth_tracker.interaction_summary(),
            "score": score.model_dump(),
        }

    def _extract_cumulative_fragments(self, state, clue_runtime):
        """Create LoreFragment objects from session discoveries for RAG."""
        fragments = []
        for clue_id in clue_runtime.discovered:
            node = clue_runtime.graph.get_node(clue_id)
            fragments.append(LoreFragment(
                id=f"scenario_cumulative_{clue_id}",
                source="scenario_cumulative",
                content=f"Prior investigation revealed: {node.description}",
                token_estimate=len(node.description.split()) * 2,
                metadata={"clue_id": clue_id, "discovery_session": state.session_id},
            ))
        # Write to cumulative_fragments.jsonl for RAG seeding on next run
```

### RAG Integration

On scenario init, the orchestrator seeds the RAG retriever with cumulative fragments:

```python
# In orchestrator scenario init:
cumulative_fragments_path = scenario_dir / "cumulative" / "cumulative_fragments.jsonl"
if cumulative_fragments_path.exists():
    for fragment in load_jsonl(cumulative_fragments_path):
        await self._lore_retriever.index(LoreFragment(**fragment))
```

The existing `EmbeddingLoreRetriever` handles similarity search across all source types. Cumulative fragments are retrieved alongside genre pack lore — no special retrieval logic needed.

### Narrator Cumulative Context

The ScenarioContextBuilder (from 56-3) adds a world-enrichment block to the narrator:

```
[SCENARIO — WORLD DEPTH]
This scenario world has been enriched by prior investigations.
NPCs are deeper than first-run defaults:
- Marco: depth 2 unlocked (daughter's illness, gambling debt, police informant past)
- Duchess: depth 1 unlocked (inheritance dispute with victim)
These are now character facts, not secrets. NPCs may volunteer depth-appropriate
details naturally in conversation — they are part of who these people are.
The player character is new. NPCs do not recognize them from prior runs.
```

Note: The player may be a completely different character each run. The world remembers its own depth; it does not remember the player. The "deja vu" atmosphere effect is optional and narrator-driven, not system-imposed.

### What NOT to Touch

- RAG retriever internals — just add a source type string
- DepthTracker core logic (56-3) — this story calls save/load, doesn't modify unlock conditions
- Session scoring logic (56-10) — this story archives the score, doesn't calculate it

## Scope Boundaries

**In scope:**
- `SessionArchiver` class (session record, depth save, fragment extraction)
- `session_archive.jsonl` append logic
- `cumulative_fragments.jsonl` for RAG seeding
- RAG retriever source type extension (`scenario_cumulative`)
- Orchestrator hooks: archive on session end, seed RAG on scenario init
- Narrator cumulative awareness context block
- Tests: archive round-trip, fragment extraction, RAG seeding, cumulative context formatting

**Out of scope:**
- DepthTracker implementation (56-3)
- Session scoring calculation (56-10)
- Assignment repeat avoidance (reads archive, implemented in 56-2)
- Evidence history analysis (future analytics)

## AC Context

### AC-1: Session archive persists across runs

**What:** After a scenario session completes, a JSON record is appended to `session_archive.jsonl` containing assignment, outcome, clues found/missed, NPC interrogation counts, and score.

**Verify:** Complete a scenario, check JSONL file contains the record. Complete a second scenario, check file contains two records (appended, not overwritten).

### AC-2: NPC depth persists via DepthTracker

**What:** Depth unlocks earned during a session are saved to `depth_unlocks.yaml`. On the next scenario run, the DepthTracker loads prior state and NPCs start at their earned depth.

**Verify:** Unlock depth 1 on Marco in session 1. Start session 2, assert Marco's depth starts at 1. Marco's depth-1 facts appear in NPC context without re-earning them.

### AC-3: Cumulative fragments indexed into RAG

**What:** Discovered clues are extracted as `LoreFragment` objects with source `scenario_cumulative`. On next run, the RAG retriever can return these fragments in response to related queries.

**Verify:** Discover "broken_watch" in session 1, archive it. Start session 2, query RAG for "time of death" — assert cumulative fragment about the broken watch is returned.

### AC-4: Narrator receives world-depth context

**What:** When cumulative memory indicates prior runs have enriched NPCs, the narrator receives a `[WORLD DEPTH]` context block listing which NPCs are at which depth tiers. The block clarifies that NPCs are richer characters, not that they remember a specific player.

**Verify:** First run: no world depth block (all NPCs at depth 0). Second run (depth unlocks exist): block lists enriched NPCs with their unlocked tiers. Block explicitly states "The player character is new. NPCs do not recognize them."
