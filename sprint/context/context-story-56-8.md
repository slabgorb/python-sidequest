---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-8: Scenario: Murder on the Midnight Express — first pulp noir whodunit

## Business Context

First playable scenario. 10 NPCs on a luxury train, one is a murderer. Inherits `pulp_noir` genre pack for tone, rules, art style, and audio. This is the proof-of-concept for the entire scenario engine — if this scenario plays well, the architecture is validated.

All NPC names must be conlang-compliant (use pulp_noir culture naming patterns).

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `genre_packs/pulp_noir/scenarios/midnight_express/scenario.yaml` | Metadata, pacing clock, act structure |
| `genre_packs/pulp_noir/scenarios/midnight_express/assignment_matrix.yaml` | 10 suspects × motives × methods × opportunities |
| `genre_packs/pulp_noir/scenarios/midnight_express/clue_graph.yaml` | Evidence DAG: physical clues, deductions, red herrings |
| `genre_packs/pulp_noir/scenarios/midnight_express/atmosphere_matrix.yaml` | 3 weather × 2 time × 2 concurrent events |
| `genre_packs/pulp_noir/scenarios/midnight_express/npcs.yaml` | 10 NPCs with 4 depth layers each + guilty/innocent overlays |

### NPC Cast (10 suspects)

Each NPC needs:
- 4 depth layers (facts + dialogue_style per tier)
- `when_guilty` overlay (truth, cover_story, breaking_evidence)
- `when_innocent` overlay (actual_activity, suspicion, secret)
- Conlang-compliant name from pulp_noir naming corpus

**Archetype targets:** bartender, aristocrat, conductor, journalist, doctor, singer, businessman, widow, soldier, priest. Each has a genuine motive category (money, revenge, blackmail, passion, ideology) that makes them a plausible suspect regardless of actual guilt.

### Assignment Matrix Scale

- 10 suspects × ~3 motives each × ~3 methods × 3 opportunities = ~270 valid combinations per suspect
- ~2,700 total distinct assignments
- 3 atmosphere variants × 2 time variants × 2 concurrent events = 12 atmosphere permutations
- **Total: ~32,400 distinct scenario configurations**

### Clue Graph Requirements

- Each suspect needs a complete evidence chain (5-8 clues → 2-3 deductions → 1 conclusion)
- 10 evidence chains, only 1 active per run
- Red herrings: 2-3 per inactive suspect chain scattered into the active run
- Physical clue locations: bar_car, sleeping_car, luggage_car, dining_car, observation_car, engine_room, conductor_office
- Discovery methods: search, interrogate, observe, forensic (examine closely)
- ~60-80 total clue nodes, ~30-40 edges

### Pacing Clock

```yaml
scene_budget: 14
acts:
  - id: discovery
    name: "The Body"
    scenes: 4
    trope_range: [0.0, 0.28]
    narrator_tone: "Noir atmosphere. Rain on windows. The body is discovered in the sleeping car. Establish the confined space, the cast of suspects, the isolation."
  - id: investigation
    name: "The Investigation"
    scenes: 7
    trope_range: [0.28, 0.78]
    narrator_tone: "Hard-boiled investigation. Alibis unravel. Everyone has something to hide. The detective is the only honest person on this train."
  - id: confrontation
    name: "The Accusation"
    scenes: 3
    trope_range: [0.78, 1.0]
    narrator_tone: "Tension at breaking point. The train approaches the station. Make the accusation or the killer walks free."
```

## Scope Boundaries

**In scope:**
- All 5 YAML files for the scenario
- 10 fully-specified NPCs with depth layers and role overlays
- Complete assignment matrix with combinatorial validation
- Complete clue graph with evidence chains for all 10 suspects
- Atmosphere matrix with 12 permutations
- Tests: scenario loads via GenrePackLoader, all archetype_refs valid, clue graph is valid DAG, assignment matrix produces valid combinations

**Out of scope:**
- Engine code (56-1 through 56-7)
- Art assets (future)
- Audio tracks (inherits pulp_noir)
- Playtesting (future)

## AC Context

### AC-1: Scenario loads and validates

**What:** `GenrePackLoader.load_scenario("pulp_noir", "midnight_express")` returns a valid `ScenarioPack` with all fields populated.

### AC-2: All 10 NPCs have complete overlays

**What:** Each NPC has both `when_guilty` (truth, cover_story, breaking_evidence) and `when_innocent` (actual_activity, suspicion, secret) populated. All 4 depth layers defined.

### AC-3: Assignment matrix produces valid combinations

**What:** Generate 100 random assignments — all produce valid suspect/motive/method/opportunity combinations.

### AC-4: Clue graph is a valid DAG per suspect

**What:** For each of the 10 possible killers, activating their evidence subgraph produces a connected, acyclic chain from physical clues through deductions to a conclusion.

### AC-5: Conlang-compliant NPC names

**What:** All 10 NPC names follow the pulp_noir culture naming patterns. No English descriptive names.
