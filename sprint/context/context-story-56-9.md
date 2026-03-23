---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-9: Scenario: The Warehouse — Reservoir Dogs rat-hunt variant

## Business Context

Second scenario proving engine generality. Post-heist warehouse — the crew got away but someone tipped off the cops. The hidden role is the rat (police informant), not a killer. Evidence is *behavioral* (contradictions in testimony, who knew police response patterns) not physical (no murder weapon to find).

This proves the same ClueGraph, AssignmentMatrix, and NPC prompt machinery serves a fundamentally different tension type: social paranoia vs. deductive investigation.

The rat has a sympathetic motive — family leverage, not malice. This follows the Captain Carrot principle: everyone has good in them.

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `genre_packs/pulp_noir/scenarios/the_warehouse/scenario.yaml` | Metadata, pacing (tighter — 10 scenes), act structure |
| `genre_packs/pulp_noir/scenarios/the_warehouse/assignment_matrix.yaml` | 6 crew × rat motives × leak methods × information vectors |
| `genre_packs/pulp_noir/scenarios/the_warehouse/clue_graph.yaml` | Behavioral evidence DAG: testimony contradictions, knowledge gaps |
| `genre_packs/pulp_noir/scenarios/the_warehouse/atmosphere_matrix.yaml` | Wounded member or not, siren proximity, paranoia baseline |
| `genre_packs/pulp_noir/scenarios/the_warehouse/npcs.yaml` | 6 crew with depth layers + rat/loyal overlays |

### Key Differences from Midnight Express

| Aspect | Midnight Express (whodunit) | The Warehouse (rat hunt) |
|--------|---------------------------|-------------------------|
| Hidden role | Killer | Rat (informant) |
| Evidence type | Physical objects | Behavioral contradictions |
| Discovery method | Search locations | Interrogate crew, catch lies |
| NPC count | 10 | 6 (tighter cast, deeper interactions) |
| Scene budget | 14 | 10 (faster, more intense) |
| Ticking bomb | Train arriving at station | Police closing in on warehouse |
| Atmosphere | Claustrophobic luxury | Paranoid warehouse |
| Moral tone | Noir ambiguity | Sympathetic betrayal |

### Behavioral Clue Graph

```yaml
# Example behavioral clues
nodes:
  - id: knew_east_entrance
    type: behavioral
    description: "Crew member knew the cops would hit the east entrance — only police intel would reveal the response plan"
    discovery_method: interrogate
    visibility: hidden
    implicates: [police_insider]

  - id: contradicts_timeline
    type: testimonial
    description: "Claims to have been at the van at 11:15 but another crew member saw the van empty at 11:10"
    discovery_method: interrogate
    visibility: obvious
    implicates: [timeline_liar]

  - id: burner_phone
    type: physical  # rare physical clue in mostly behavioral scenario
    description: "A second phone hidden in a jacket pocket — only one number in recent calls"
    discovery_method: search
    visibility: hidden
    implicates: [police_contact]
```

### Rat NPC Prompt Template

```
[CONFIDENTIAL — SCENARIO ROLE]
You are the rat. You informed the police about the heist. Here is your situation:
- Why you did it: {when_guilty.truth}  (e.g., "Your sister is in federal custody. The FBI offered a deal.")
- Your cover: {when_guilty.cover_story}  (e.g., "The cops probably tailed the getaway driver. It wasn't an inside job.")
- What breaks you: {when_guilty.breaking_evidence}

RULES:
- Deflect blame toward external factors (bad luck, followed, sloppy planning)
- Show genuine emotion about the heist going wrong (you ARE one of them, you just had no choice)
- If cornered with breaking evidence, reveal your motive with genuine pain
- You are not a villain. You are trapped.
```

### Pacing: Tighter, More Intense

```yaml
scene_budget: 10
acts:
  - id: aftermath
    name: "The Aftermath"
    scenes: 2
    narrator_tone: "Adrenaline crash. Blood and broken glass. The money's here but so is the heat. Someone talks first — that's when the paranoia starts."
  - id: interrogation
    name: "The Reckoning"
    scenes: 6
    narrator_tone: "Accusations fly. Alibis crack under pressure. Everyone's armed. The tension is physical — one wrong word and someone draws."
  - id: standoff
    name: "The Standoff"
    scenes: 2
    narrator_tone: "Sirens getting closer. Make the call now or everyone goes down. Point the finger or make a run for it."
```

## Scope Boundaries

**In scope:**
- All 5 YAML files for The Warehouse scenario
- 6 crew NPCs with depth layers and rat/loyal overlays
- Behavioral clue graph (testimony contradictions, knowledge gaps)
- Assignment matrix: 6 crew × 3 rat motives × 3 leak methods
- Atmosphere matrix: wounded/not, sirens near/far, paranoia level
- Tests: scenario loads, behavioral clues validate as DAG, assignment matrix valid

**Out of scope:**
- Engine modifications (all stories 56-1 through 56-7 handle the engine)
- Multiplayer mode where a player is the rat (56-11)

## AC Context

### AC-1: Scenario loads with behavioral clue graph

**What:** `load_scenario("pulp_noir", "the_warehouse")` returns valid ScenarioPack. Clue graph contains predominantly behavioral/testimonial nodes.

### AC-2: Same engine serves different tension type

**What:** The Warehouse uses identical model classes as Midnight Express (ScenarioPack, AssignmentMatrix, ClueGraph, etc.) with no code changes. Content-only difference.

### AC-3: Rat overlays express sympathetic motive

**What:** Every `when_guilty.truth` for the rat role includes a sympathetic element (family, coercion, impossible choice). The rat is trapped, not evil.

### AC-4: Tighter pacing validated

**What:** Scene budget of 10 with 3 acts (2+6+2). Pressure events fire in final 3 scenes. Atmosphere escalation matches warehouse tension.
