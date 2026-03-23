# E56: Scenario Packs — Repeatable Bottle Episodes — Epic Context

## Overview

A hidden-role scenario engine for 2-hour replayable sessions with cumulative world memory. Closed settings with randomized role assignment (killer, rat, impostor, saboteur), clue graphs (physical or behavioral), atmosphere matrices, NPC depth layers that unlock across runs, and scene-budget pacing via the trope engine.

The engine is role-agnostic — content determines the variant. The same architecture serves whodunit (Orient Express), rat hunt (Reservoir Dogs), and future types (heist, werewolf, political intrigue). Two proof-of-concept scenarios: a pulp noir whodunit and a post-heist rat hunt.

See `docs/adr-scenario-packs.md` for the full architectural design.

### What "Done" Looks Like

- ScenarioPack schema extends GenrePack with assignment matrix, clue graph, atmosphere matrix, pacing clock (56-1)
- Assignment engine randomizes hidden role, motive, method, atmosphere at session start (56-2)
- NPC agent receives guilt-aware prompts: truth/cover/break for guilty, alibi/suspicion/secret for innocent (56-3)
- Clue graph activates correct evidence subgraph, shuffles placement, tracks discovery (56-4)
- Pacing clock maps scene budget to trope progression with pressure events (56-5)
- Cumulative memory persists NPC depth unlocks and session archives via RAG (56-6)
- Accusation mechanic evaluates who/why/how against assignment with dramatic consequences (56-7)
- First scenario "Murder on the Midnight Express" playable end-to-end (56-8)
- Second scenario "The Warehouse" proves engine generality with behavioral clues (56-9)
- Session scoring produces newspaper-article writeup (56-10)
- Multiplayer hidden role assigns player as killer/rat via perception rewriter (56-11)

### Planning Documents

| Document | Purpose |
|----------|---------|
| `docs/adr-scenario-packs.md` | Full ADR with architecture, data models, reuse inventory |
| `sprint/epic-56.yaml` | Story breakdown with descriptions and points |

## Background

### Why Now

- Replayability is the biggest missing value driver — current genre packs are play-once-through-slowly
- 2-hour sessions match real family/friend play patterns better than open-ended campaigns
- Cumulative depth (NPC layers enriching across runs) is a unique differentiator
- Leverages 10+ existing systems: trope engine, perception rewriter, RAG retriever, NPC disposition, aside parameter, intent router, world state patches, narrative log, turn manager, prompt composer

### Key Design Principles

- **Diamond and Coal across sessions** — player investigative attention promotes NPC details permanently. Run 5 Marco is a character you *know*.
- **Cut the Dull Bits, hard** — 2hr means every scene must advance the investigation. Scene budget (12-15 scenes) enforces this structurally.
- **Content, not code, determines the variant** — whodunit vs rat hunt is a YAML difference, not an architecture difference.
- **NPC depth layers are universal** — they belong on the NPC model, not the scenario pack. Campaign bartenders benefit too. Different unlock cadence, same mechanism.

### SOUL.md Alignment

| Principle | Application |
|-----------|-------------|
| Living World | NPCs have genuine motives, suspicions, and secrets independent of player action |
| Genre Truth | Noir scenarios have moral ambiguity; the killer may be sympathetic |
| Cut the Dull Bits | Scene budget enforces tight pacing; no filler scenes |
| Diamonds and Coal | Depth layers: coal on first meeting, diamond after sustained engagement |
| Cost Scales with Drama | Accusation scenes get full dramatic treatment; routine searches are quick |
| Rule of Cool | Creative interrogation techniques rewarded with depth unlocks |
| Yes, And | Player theories about NPCs get woven into cumulative memory |

## Technical Architecture

### Directory Structure

```
genre_packs/
  pulp_noir/
    pack.yaml, lore.yaml, rules.yaml, ...
    scenarios/
      midnight_express/
        scenario.yaml           # ScenarioPack: metadata, pacing, acts
        assignment_matrix.yaml  # suspects × motives × methods × opportunities
        clue_graph.yaml         # DAG: evidence nodes, deduction edges, red herrings
        atmosphere_matrix.yaml  # weather, time, concurrent events, NPC mood seeds
        npcs.yaml               # NPC role overlays (when_guilty, when_innocent)
        cumulative/             # grows across runs (gitignored)
          session_archive.jsonl
          depth_unlocks.yaml
```

### System Reuse Map

| Need | Existing System | Extension |
|------|----------------|-----------|
| Pacing clock | Trope engine | Scene counter → trope progression. Zero new code. |
| Asymmetric narration | Perception rewriter | Add role modifiers to perception set (~20 lines) |
| Cross-session memory | RAG retriever | Add `scenario_cumulative` source type (~10 lines) |
| Private communication | Aside parameter (TurnManager) | Already merged. Zero new code. |
| NPC personality | NPC agent + archetypes | Add depth layers, role overlay fields (~120 lines) |
| Suspicion tracking | NPC disposition (int → attitude) | Already numeric. Zero new code. |
| Session logs | Narrative log JSONL | Same append pattern, new file |
| Turn sync | TurnManager barrier | Already barrier-synced. Zero new code. |
| Evidence tracking | WorldStatePatch | Add `clues_discovered` field (~10 lines) |
| Action routing | Intent router | Add `ACCUSE` intent category (~20 lines) |

### New Modules

| Module | Location | Purpose |
|--------|----------|---------|
| `ScenarioPack` model | `sidequest/genre/models.py` | Pydantic models: AssignmentMatrix, ClueGraph, AtmosphereMatrix, PacingClock |
| `AssignmentEngine` | `sidequest/scenario/assignment.py` | Combinatorial role selection, repeat avoidance |
| `ClueGraph` | `sidequest/scenario/clue_graph.py` | DAG activation, evidence placement shuffle, discovery tracking |
| `ScenarioContextBuilder` | `sidequest/scenario/context.py` | Role-specific prompt injection into agent context |
| `AccusationHandler` | `sidequest/scenario/accusation.py` | Parse accusation, evaluate against assignment, produce consequences |
| `SessionArchiver` | `sidequest/scenario/archiver.py` | Post-session extraction, cumulative memory writes |
| `DepthTracker` | `sidequest/game/depth_tracker.py` | Universal NPC depth unlock tracking and persistence |

### Key Data Flow

```
Session Init:
  GenrePackLoader.load_scenario() → ScenarioPack
  AssignmentEngine.assign() → ScenarioAssignment (killer, motive, method, atmosphere)
  ClueGraph.activate(assignment) → active evidence subgraph + scattered red herrings
  NPC depth layers loaded from cumulative/depth_unlocks.yaml
  Trope engine initialized with investigation arc (scene_budget → progression)

Turn Loop:
  Player action → Intent Router
    → investigate/explore → Narrator (with scenario context)
    → interrogate/talk → NPC Agent (with guilt-aware prompt + depth-appropriate facts)
    → accuse → AccusationHandler (evaluate against assignment)
  World State Agent → track clue discovery, update NPC interaction counts
  Trope engine → tick scene counter, fire pressure events at thresholds
  Depth tracker → evaluate unlock conditions after NPC interactions

Post-Session:
  SessionArchiver → write session_archive.jsonl, update depth_unlocks.yaml
  Score calculation → newspaper article writeup
  Cumulative fragments → RAG retriever index for next run
```

## Cross-Epic Dependencies

| Dependency | Epic | Status | Why |
|-----------|------|--------|-----|
| Trope engine | Core | Done | Pacing clock mapped to trope progression |
| Perception rewriter | Core | Done | Role-based asymmetric narration |
| RAG lore retriever | E53 | Done | Cumulative memory storage and retrieval |
| NPC disposition system | Core | Done | Suspicion tracking via numeric disposition |
| Aside parameter | E47 | Done (just merged) | Hidden-role private communication |
| Intent router | Core | Done | Accusation routing (needs ACCUSE intent) |
| Prompt composer zones | Core | Done | Scenario context injection into PRIMACY/EARLY zones |
| World state patches | Core | Done | Clue discovery tracking |
| Genre pack loader | Core | Done | Scenario discovery parallel to world discovery |
| pulp_noir genre pack | Core | Done | First scenario inherits this genre |
