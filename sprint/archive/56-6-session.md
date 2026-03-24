---
story_id: "56-6"
jira_key: "none"
epic: "56"
workflow: "tdd"
---
# Story 56-6: Cumulative memory layer — cross-session world memory for scenario packs

## Story Details
- **ID:** 56-6
- **Title:** Cumulative memory layer — cross-session NPC enrichment via RAG
- **Jira Key:** none (personal project)
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 5

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-24T06:15:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T06:15:00Z | - | - |

## Epic Context

**Epic 56:** Scenario Packs — Repeatable Bottle Episodes

This story completes the cumulative memory layer for scenario packs. Prior stories have built:
- 56-2: AssignmentEngine (hidden role randomization)
- 56-3: NpcPromptBuilder (guilt-aware prompts)
- 56-4: ClueGraphActivator (evidence subgraph activation)
- 56-5: PacingClockRuntime (scene budget pacing)

This story adds cross-session persistence so NPC depth unlocks and session archives accumulate across runs, enriching the world without requiring the player to be the same character each session.

## Story Context

### Business Value
After each scenario run, player-discovered details become permanent world knowledge. Next run — possibly with a completely different character — NPCs are richer people. Marco the bartender's daughter's illness, his gambling debt, his past as an informant: these facts now exist in the world.

### Key Design Constraint
The cumulative layer is about **world depth, not relationship memory**. NPCs do not remember individual players. NPCs become deeper *characters* because the system has unlocked their backstory tiers. Depth-1 facts are volunteered to *any* detective now because they're part of who that NPC is.

### Acceptance Criteria

#### AC-1: Session archive persists across runs
After a scenario session completes, a JSON record is appended to `session_archive.jsonl` containing assignment, outcome, clues found/missed, NPC interrogation counts, and score.

**Verify:** Complete a scenario, check JSONL file contains the record. Complete a second scenario, check file contains two records (appended, not overwritten).

#### AC-2: NPC depth persists via DepthTracker
Depth unlocks earned during a session are saved to `depth_unlocks.yaml`. On the next scenario run, the DepthTracker loads prior state and NPCs start at their earned depth.

**Verify:** Unlock depth 1 on Marco in session 1. Start session 2, assert Marco's depth starts at 1. Marco's depth-1 facts appear in NPC context without re-earning them.

#### AC-3: Cumulative fragments indexed into RAG
Discovered clues are extracted as `LoreFragment` objects with source `scenario_cumulative`. On next run, the RAG retriever can return these fragments in response to related queries.

**Verify:** Discover "broken_watch" in session 1, archive it. Start session 2, query RAG for "time of death" — assert cumulative fragment about the broken watch is returned.

#### AC-4: Narrator receives world-depth context
When cumulative memory indicates prior runs have enriched NPCs, the narrator receives a `[WORLD DEPTH]` context block listing which NPCs are at which depth tiers. The block clarifies that NPCs are richer characters, not that they remember a specific player.

**Verify:** First run: no world depth block (all NPCs at depth 0). Second run (depth unlocks exist): block lists enriched NPCs with their unlocked tiers. Block explicitly states "The player character is new. NPCs do not recognize them."

## Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/scenario/archiver.py` | **New:** `SessionArchiver` — extracts key discoveries, writes session_archive.jsonl, updates depth_unlocks.yaml |
| `sidequest/lore/retriever.py` | Add `scenario_cumulative` as valid source type for `LoreFragment` |
| `sidequest/orchestrator.py` | Call `SessionArchiver.archive()` on scenario session end. Index cumulative fragments into RAG retriever on scenario init. |
| `sidequest/game/depth_tracker.py` | Add `save()` call at session end, `load()` at session start (created in 56-3) |

## Implementation Focus

### SessionArchiver Class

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

## What NOT to Touch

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

## Delivery Findings

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

None yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
