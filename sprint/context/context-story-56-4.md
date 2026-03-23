---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-4: Clue graph activation and evidence placement shuffle

## Business Context

When the assignment engine picks a killer, the clue graph must light up the right evidence trail and scatter red herrings from other suspects. Players find clues through exploration and interrogation; the world state agent tracks what's been discovered. Evidence locations shuffle each run — meta-knowledge of *what* to look for is rewarded, but *where* stays fresh.

Must support both physical evidence (whodunit — objects at locations) and behavioral evidence (rat hunt — contradictions in NPC testimony).

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/scenario/clue_graph.py` | New file: `ClueGraphRuntime` — activate subgraph, shuffle placement, track discovery |
| `sidequest/agents/world_state.py` | Extend `WorldStatePatch` with `clues_discovered: list[str]` field |
| `sidequest/game/state.py` | Add `discovered_clues: set[str]` and `active_evidence_subgraph: list[str]` to GameState |
| `sidequest/scenario/context.py` | Add `format_evidence_context()` to ScenarioContextBuilder for narrator/world-state agent |

### ClueGraphRuntime

```python
class ClueGraphRuntime:
    def __init__(self, graph: ClueGraph, assignment: ScenarioAssignment):
        self.graph = graph
        self.assignment = assignment
        self.active_nodes: set[str] = set()
        self.placement: dict[str, str] = {}  # node_id → location
        self.discovered: set[str] = set()

    def activate(self, seed: int | None = None) -> None:
        """Activate the evidence subgraph for the assigned killer."""
        # 1. Find all nodes that implicate the guilty suspect (directly or via edges)
        # 2. Walk prerequisite chains to include enabling clues
        # 3. Add red herrings from other suspects' paths
        # 4. Shuffle physical clue locations from each node's locations list
        # 5. Store activated node set and placement map

    def discover(self, clue_id: str) -> DiscoveryResult:
        """Record a clue discovery. Returns what it reveals."""
        # 1. Add to discovered set
        # 2. Check if any deduction nodes now have all prerequisites met
        # 3. Auto-activate met deduction nodes
        # 4. Return: clue description, newly unlocked deductions, suspects implicated

    def get_undiscovered_at_location(self, location: str) -> list[ClueNode]:
        """What clues are findable at this location?"""

    def get_discoverable_by_method(self, method: str) -> list[ClueNode]:
        """What clues can be found via this discovery method?"""

    def evidence_completeness(self) -> float:
        """0.0-1.0: how much of the guilty evidence trail has been found."""
```

### WorldStatePatch Extension

```python
# In WorldStatePatch:
clues_discovered: list[str] | None = None  # clue IDs found this turn
```

The world state agent receives evidence context in its prompt — "These clues exist at the current location: [list]. If the player's action would plausibly discover one, include its ID in `clues_discovered`."

### Discovery Flow

```
Player: "I search under the bar cushions"
  → Narrator describes the search
  → World State agent patch includes: clues_discovered: ["broken_watch"]
  → Orchestrator calls clue_graph.discover("broken_watch")
  → Returns: "A pocket watch stopped at 11:07pm"
  → If deduction unlocked: "This establishes the time of death"
  → Narrator receives deduction in next turn's context
```

### What NOT to Touch

- ClueGraph Pydantic model (56-1) — this story uses it, doesn't define it
- Assignment engine (56-2) — this story receives the assignment, doesn't create it
- NPC prompts (56-3) — clue context for NPCs is separate from role context
- Accusation mechanic (56-7) — uses evidence_completeness() but is a separate story

## Scope Boundaries

**In scope:**
- `ClueGraphRuntime` class: activation, placement shuffle, discovery tracking, completeness
- `WorldStatePatch.clues_discovered` field
- `GameState.discovered_clues` set
- Evidence context formatting for world state agent
- Location-based and method-based clue queries
- Deduction auto-activation when prerequisites met
- Tests: subgraph activation for different killers, placement shuffle determinism with seed, discovery tracking, deduction chaining, completeness calculation

**Out of scope:**
- Physical clue rendering/display (future client work)
- NPC testimony contradiction detection (handled by NPC agent naturally via 56-3 prompts)
- Accusation evaluation (56-7)
- Cumulative evidence history (56-6)

## AC Context

### AC-1: Subgraph activates correctly per assignment

**What:** Given killer=Marco with method=poison, the activated evidence subgraph includes all clues on the poison-Marco evidence chain plus red herrings from other suspects.

**Verify:** Activate with different assignments, assert correct subgraph each time. Assert red herrings are included but don't lead to the actual killer.

### AC-2: Evidence placement shuffles per run

**What:** Physical clues have multiple valid locations. Each run, locations are shuffled. Same seed produces same placement (deterministic).

**Verify:** Activate twice with different seeds, assert different placements. Same seed produces identical placement.

### AC-3: Discovery tracks and chains deductions

**What:** When `discover("broken_watch")` is called and broken_watch is a prerequisite for `time_of_death_1107`, the deduction auto-activates once all prerequisites are discovered.

**Verify:** Discover prerequisites one by one. Assert deduction not active until final prerequisite discovered. Assert deduction returns suspect elimination information.

### AC-4: Evidence completeness calculates correctly

**What:** `evidence_completeness()` returns 0.0 when nothing found, 1.0 when all guilty-path evidence found. Intermediate values proportional.

**Verify:** Assert 0.0 at start. Discover half the guilty path clues, assert ~0.5. Discover all, assert 1.0. Red herring discovery doesn't affect completeness.

### AC-5: World state agent receives evidence context

**What:** When a scenario is active, the world state agent's prompt includes what clues are discoverable at the current location and by the current discovery method.

**Verify:** Build world state context at a location with 2 undiscovered clues. Assert clue descriptions appear in context. Assert already-discovered clues are excluded.
