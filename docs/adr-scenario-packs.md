# ADR: Scenario Packs — Repeatable Bottle Episodes

**Status:** Proposed
**Epic:** 56
**Date:** 2026-03-23

## Context

SideQuest supports open-ended campaign play but lacks a short-form, replayable game mode. Players want 2-hour self-contained sessions that get richer with each replay. The core concept: closed settings with hidden role assignment (killer, rat, impostor), where player-discovered NPC depth accumulates across runs via the RAG retriever.

The engine must be role-agnostic — the same architecture serves whodunit (physical evidence, deduction), rat hunt (behavioral evidence, social paranoia), and future variants (heist, werewolf, political intrigue). Content, not code, determines the variant.

## Decision

### 1. ScenarioPack Extends GenrePack

A scenario lives *inside* a genre pack, inheriting its tone, rules, art style, and audio. This follows the existing "Crunch in the Genre, Flavor in the World" principle — the genre is the rulebook, the scenario is a specific adventure within it.

```
genre_packs/
  pulp_noir/
    pack.yaml
    lore.yaml
    rules.yaml
    ...
    scenarios/
      midnight_express/
        scenario.yaml
        npcs.yaml
        assignment_matrix.yaml
        clue_graph.yaml
        atmosphere_matrix.yaml
        cumulative/              # grows across runs
          session_archive.jsonl
          depth_unlocks.yaml
```

**ScenarioPack** is a Pydantic model loaded by `GenrePackLoader.load_scenario(pack_name, scenario_name)`, parallel to `load_world()`. It references the parent genre pack for all inherited config.

**Rationale:** Scenarios are not independent products — a noir whodunit inherits noir rules, noir art, noir voice presets. Creating a separate top-level `scenario_packs/` directory would duplicate genre config or require cross-references. Nesting inside genre packs makes inheritance automatic.

### 2. Assignment Matrix — Combinatorial Role Selection

```yaml
# assignment_matrix.yaml
suspects:
  - id: marco_the_bartender
    can_be_guilty: true
    motives: [debt, revenge, blackmail]
    methods: [poison, knife, strangling]
    opportunities: [during_dinner, after_midnight, at_the_stop]
  - id: duchess_von_harrow
    can_be_guilty: true
    motives: [inheritance, silencing_witness, jealousy]
    methods: [poison, hired_accomplice]
    opportunities: [during_dinner, after_midnight]
  # ... 8 more suspects

atmosphere_variants:
  - id: snowstorm
    weather: blizzard
    train_status: stopped
    mood_baseline: claustrophobic
    concurrent_event: null
  - id: normal_journey
    weather: clear
    train_status: moving
    mood_baseline: tense
    concurrent_event: theft_in_progress
  - id: fogbound
    weather: dense_fog
    train_status: crawling
    mood_baseline: eerie
    concurrent_event: missing_passenger
```

At session start, the **AssignmentEngine** selects:
1. One suspect as the hidden role (weighted random, avoiding last N runs via cumulative memory)
2. One motive from that suspect's valid set
3. One method from that suspect's valid set
4. One opportunity window
5. One atmosphere variant
6. NPC mood baselines from the atmosphere variant

The assignment is stored in `GameState.scenario_assignment` — a field invisible to players and excluded from any context sent to player-facing agents without explicit filtering.

**Rationale:** Combinatorial selection from a constrained matrix ensures every run is valid (no impossible combinations) while providing `10 × 3 × 3 × 3 × 3 = 810` distinct configurations for the first scenario alone. The atmosphere matrix multiplies replay texture without touching the guilt logic.

### 3. Clue Graph — Directed Acyclic Evidence Network

```yaml
# clue_graph.yaml
nodes:
  - id: broken_watch
    type: physical        # physical | behavioral | testimonial
    description: "A pocket watch stopped at 11:07pm"
    discovery_method: search  # search | interrogate | observe | forensic
    visibility: obvious       # obvious | hidden | requires_skill
    locations:                # shuffled each run
      - under_bar_cushion
      - in_conductors_pocket
      - wedged_in_door_frame
    implicates: [time_of_death_1107]

  - id: duchess_alibi_contradiction
    type: behavioral
    description: "The Duchess claims she was reading, but her book is pristine"
    discovery_method: observe
    visibility: hidden
    implicates: [duchess_lied_about_location]

  - id: time_of_death_1107
    type: deduction
    description: "The murder happened at 11:07pm"
    requires: [broken_watch]  # must discover prerequisite first
    implicates: [eliminate_suspects_with_alibis_before_1107]

edges:
  - from: broken_watch
    to: time_of_death_1107
    relationship: proves

  - from: time_of_death_1107
    to: eliminate_suspects_with_alibis_before_1107
    relationship: eliminates

  - from: duchess_alibi_contradiction
    to: duchess_lied_about_location
    relationship: suggests

red_herrings:
  - id: bloody_handkerchief
    type: physical
    description: "A handkerchief with bloodstains in the luggage car"
    planted_by: marco_the_bartender  # innocent explanation: cut while washing glasses
    discovery_method: search
    visibility: obvious
```

**Activation:** When the assignment engine selects a killer, it activates that suspect's evidence subgraph (the chain of clues leading to them) and scatters red herring nodes from other suspects' paths. The clue `locations` field is shuffled each run — same evidence, different hiding spots.

**Behavioral clues** (for rat-hunt variants) use `discovery_method: interrogate` and track contradictions in NPC testimony rather than physical objects. The clue graph structure is identical; the content differs.

**World state agent** tracks `discovered_clues: list[str]` in GameState. When a player finds a clue, its ID is added to the discovered set. Deduction nodes auto-activate when all prerequisites are discovered.

**Rationale:** A DAG naturally models evidence chains (clue A + clue B → deduction C → eliminates suspect D). Red herrings are structurally identical to real clues but lead to dead-end subgraphs. The shuffle mechanism ensures meta-knowledge of *what* to find is rewarded, but *where* stays fresh.

### 4. NPC Depth Layers — A Universal System

**NPC depth layers are not scenario-specific.** They belong on the NPC model itself, available to every genre pack and every game mode. The tavern bartender in a low fantasy campaign should get deeper across six sessions of repeated visits, just as the suspect on the train gets deeper across five replays.

The mechanism is identical everywhere — tiered facts, tracked by a depth counter, surfaced into NPC agent context. What differs is the **unlock cadence**:

| Game Mode | Unlock Trigger | Pace |
|-----------|---------------|------|
| **Campaign** | Repeated interaction — visit the tavern 3 times, ask personal questions, show interest | Slow, organic, driven by player attention (Diamond and Coal) |
| **Scenario (single run)** | Interrogation intensity — press hard in one conversation | Fast, driven by investigative pressure |
| **Scenario (across replays)** | Cumulative — prior-run depth persists, new run starts where last left off | Persistent, the world remembers you |

#### Layer Schema (on NPC archetype, not scenario)

```yaml
# In archetypes.yaml (any genre pack)
- id: tavern_keeper
  name_pattern: "{culture_given} {culture_family}"
  personality: "Gruff, protective of regulars, observant"

  layers:
    - depth: 0  # always available on first meeting
      facts:
        - "Has worked here for years"
        - "Knows the regulars by name"
      dialogue_style: "Terse, deflects personal questions"

    - depth: 1  # unlocked by repeated visits or genuine interest
      facts:
        - "Has a family member who is ill"
        - "Owes money to someone powerful"
      dialogue_style: "Opens up about troubles if shown sympathy"

    - depth: 2  # unlocked by sustained engagement across sessions
      facts:
        - "Has a hidden past in a different profession"
        - "Recognized someone they shouldn't have"
      dialogue_style: "Careful, weighs words, occasionally lets something slip"

    - depth: 3  # only under extreme trust or pressure
      facts:
        - "Witnessed something they've been hiding"
        - "Is being coerced into silence"
      dialogue_style: "Desperate, torn between self-preservation and doing right"
```

Scenario packs add **role-specific overlays** on top of the universal layer system:

```yaml
# In scenario npcs.yaml (extends the archetype)
- id: marco_the_bartender
  archetype: tavern_keeper
  name: Marco Delacroix

  # Scenario-specific role overlays (injected based on assignment)
  when_guilty:
    truth: "Marco poisoned the victim's nightcap using belladonna from the medical kit"
    cover_story: "I was cleaning glasses in the bar car all evening. Ask anyone."
    breaking_evidence: [medical_kit_missing_belladonna, marco_fingerprints_on_victim_glass]

  when_innocent:
    actual_activity: "Sneaking to the luggage car to search for the conductor's ledger"
    suspicion: "The Duchess was acting strange — she ordered a drink she's never had before"
    secret: "He's skimming tips and hiding the money in a false-bottom suitcase"
```

#### Depth Tracking

Depth unlocks are tracked per NPC per save file (campaigns) or per scenario's `cumulative/` directory (scenario replays):

```yaml
# depth_unlocks.yaml
marco_the_bartender:
  current_depth: 2
  unlock_history:
    - depth: 1
      session: "2026-03-23T14:30:00"
      trigger: "Player asked about his family after noticing wedding ring"
    - depth: 2
      session: "2026-03-24T19:15:00"
      trigger: "Player confronted him about Naples police connection"
```

On the next session (or next scenario run), the NPC agent receives depth 0-2 facts in its context. Marco is now a *richer character* — his daughter's illness and gambling debt are part of who he is, not secrets he's hiding from this particular detective. The player might be someone entirely new; Marco doesn't remember them. But the *world* remembers that these facts have been surfaced, so Marco volunteers them naturally. Depth 3 requires a new breakthrough in this run.

**Important distinction:** In scenarios, cumulative memory enriches the *world*, not the NPC-player relationship. The player character may change between runs. In campaigns, it's both — the NPC remembers the player *and* gets deeper.

#### Unlock Evaluation

The world state agent evaluates depth unlock conditions as part of `_bg_state_update()`. After each NPC interaction, it checks:

1. **Interaction count** — how many times has the player engaged this NPC? (tracked in GameState)
2. **Interaction quality** — did the player ask personal questions, show sympathy, confront with evidence? (classified by world state agent from narration)
3. **Cumulative depth** — what tier is already unlocked from prior sessions?

If conditions are met, the depth counter increments. The trigger description is logged for cumulative memory. The NPC's next response draws from the newly available facts.

**Rationale:** This is the Diamond and Coal principle made systematic. Player attention promotes NPC details from coal to diamond — in campaigns through repeated visits, in scenarios through investigative pressure, and across replays through persistent memory. The mechanism is the same; only the pace differs. Building this on the NPC model (not the scenario model) means every NPC in every genre pack benefits immediately.

### 5. Guilt-Aware NPC Prompt Templates

The NPC agent receives role-specific context injected by the orchestrator, based on the current assignment. This is an extension of `_build_agent_context()`, not a new agent.

**For the guilty NPC:**
```
[CONFIDENTIAL — SCENARIO ROLE]
You are the killer in this scenario. Here is what happened:
- Truth: {when_guilty.truth}
- Your cover story: {when_guilty.cover_story}
- Evidence that would expose you: {when_guilty.breaking_evidence}

RULES:
- Maintain your cover story under normal questioning
- Show subtle nervousness when evidence is mentioned (don't overact)
- If confronted with breaking evidence, escalate: deny → deflect → confess
- You may lie about non-verifiable facts but not about things other NPCs witnessed
- Your dialogue should be subtly evasive, not obviously guilty
```

**For innocent NPCs:**
```
[CONFIDENTIAL — SCENARIO ROLE]
You are innocent but suspicious. Here is your situation:
- What you were actually doing: {when_innocent.actual_activity}
- Who you suspect and why: {when_innocent.suspicion}
- Your secret (unrelated to the crime): {when_innocent.secret}

RULES:
- Be evasive about your actual activity (it's embarrassing/illegal but not the crime)
- Share your suspicion if pressed, but qualify it ("I'm not sure, but...")
- Protect your secret unless directly confronted with evidence
- React genuinely to accusations — you're innocent and offended
```

These are injected as `CONFIDENTIAL` blocks in the NPC agent's system prompt, gated by the scenario assignment. The perception rewriter ensures these blocks never leak to player-facing narration.

**Rationale:** Three prompts per NPC role (truth/cover/break for guilty; activity/suspicion/secret for innocent) give the LLM enough structure to improvise convincingly without scripting exact dialogue. This is Granny Weatherwax's insight — don't give the LLM a novel, give it a *character*.

### 6. Pacing Clock via Trope Engine

The scenario's pacing maps directly onto the existing trope engine. A scenario defines a master trope — the **investigation arc** — with escalation beats at act boundaries:

```yaml
# In scenario.yaml
pacing:
  scene_budget: 14
  acts:
    - id: discovery
      name: "Discovery"
      scenes: 4
      trope_range: [0.0, 0.28]
      narrator_tone: "Establish the setting. Introduce suspects. The body is found."
    - id: investigation
      name: "Investigation"
      scenes: 7
      trope_range: [0.28, 0.78]
      narrator_tone: "Clues emerge. Alibis crack. Suspicion shifts. Pressure builds."
    - id: confrontation
      name: "Confrontation"
      scenes: 3
      trope_range: [0.78, 1.0]
      narrator_tone: "The net closes. Accusations fly. The truth is forced out."

  pressure_events:
    - at_scene: 10
      event: "The lights flicker and go out for thirty seconds. When they return, something has changed."
    - at_scene: 12
      event: "A new piece of evidence surfaces — someone left it deliberately."
    - at_scene: 13
      event: "The train begins to slow. You're running out of time."

  escalation_beats:
    - at: 0.3
      inject: "[PACING] Act 1 complete. The investigation begins in earnest."
    - at: 0.6
      inject: "[PACING] The suspects are getting nervous. Someone is about to crack."
    - at: 0.85
      inject: "[PACING] Final act. The accusation must come soon or the moment passes."
```

Each player action increments a scene counter. The trope progression is `scenes_used / scene_budget`. Escalation beats fire at the defined thresholds, injecting pacing hints into the narrator's context — exactly as the existing trope engine already does.

**Rationale:** The trope engine already handles progression tracking, escalation beat firing, and pacing hint injection. Mapping scenes to trope progression reuses 100% of this infrastructure. No new pacing system needed.

### 7. Cumulative Memory Layer

After each session completes, a **SessionArchiver** extracts key discoveries and writes them to the scenario's `cumulative/` directory:

```
cumulative/
  session_archive.jsonl    # append-only log of all sessions
  depth_unlocks.yaml       # NPC depth tier unlocks
  evidence_history.yaml    # which clues were found, which missed
  player_profiles.yaml     # investigation style, false accusations, scores
```

**session_archive.jsonl** stores per-session summaries:
```json
{
  "session_id": "abc123",
  "timestamp": "2026-03-23T14:30:00",
  "assignment": {"killer": "marco", "motive": "debt", "method": "poison", "atmosphere": "snowstorm"},
  "outcome": "solved",
  "scenes_used": 11,
  "false_accusations": 1,
  "clues_found": ["broken_watch", "medical_kit_missing", "marco_fingerprints"],
  "clues_missed": ["duchess_alibi_contradiction", "conductors_logbook"],
  "npc_interrogations": {"marco": 3, "duchess": 2, "conductor": 1},
  "score": {"speed": 7, "accuracy": 6, "thoroughness": 5, "overall": 6}
}
```

On the next run:
1. **AssignmentEngine** reads `session_archive.jsonl` to avoid repeating the last N killers
2. **NPC depth layers** read `depth_unlocks.yaml` to surface earned facts
3. **RAG retriever** indexes prior-session discoveries as lore fragments with source `"scenario_cumulative"`
4. **Narrator** receives a cumulative context block: "The detective has investigated this route before. They know Marco's daughter is sick. They've accused the wrong person once."

The existing `EmbeddingLoreRetriever` handles the RAG integration — cumulative facts are just lore fragments with a new source type. No new retrieval infrastructure needed.

**Rationale:** The RAG retriever already supports multiple source types (`genre_pack`, `lore_established`, `npc`, `quest`). Adding `scenario_cumulative` as a source type is a one-field extension. The JSONL append pattern matches the existing `narrative_log.jsonl`.

### 8. Accusation Mechanic

Accusations are a special action type routed by the intent router. When a player says "I accuse the Duchess," the orchestrator:

1. **Checks the clue gate** — trope progression must be ≥ 0.6 (enough evidence gathered). Below threshold: "You don't have enough evidence yet. The other passengers would dismiss you."

2. **Parses the accusation** — who (suspect), why (motive), how (method). Partial accusations accepted.

3. **Evaluates against assignment:**
   - **Correct (person + motive + method):** Narrator plays confrontation → confession → reveal. Trope resolves at 1.0.
   - **Correct person, wrong details:** "The Duchess's face goes pale — but she recovers." Partial information drops. Player needs more evidence.
   - **Wrong person:** Accused rebuts convincingly. Real killer relaxes. NPCs become less cooperative (disposition -10 toward accuser). Scene consumed.

4. **Records in cumulative memory** — false accusations persist across runs. Next time, the narrator knows: "Last time you accused the Duchess. She was innocent."

**Rationale:** The accusation is the climax mechanic. Making it a dramatic scene (not a quiz) follows the Tabletop First principle — a DM would play out the confrontation, not just say "correct/incorrect." False accusation consequences create genuine tension around the decision.

### 9. Perception Rewriter Extension

The existing `PerceptionRewriter` handles status-based narration filtering (blinded, charmed, etc.). For scenarios, we extend the modifier set with role-based perception:

```python
_SCENARIO_PERCEPTION = {
    "guilty_role": "You notice details that confirm your cover story is holding. "
                   "When evidence against you is mentioned, you feel a flash of panic.",
    "investigator_role": "Your trained eye catches details others miss. "
                         "Body language, micro-expressions, inconsistencies in stories.",
    "rat_role": "You notice which NPCs are watching you. "
                "Every conversation feels like it might be your last.",
}
```

For multiplayer hidden-role games (56-11), the perception rewriter sends different narration to the player-as-killer vs. innocent players — exactly as it already does for blinded vs. sighted characters. The aside parameter lets the hidden-role player communicate privately with the narrator.

**Rationale:** The perception rewriter already parallelizes per-player rewrites via `rewrite_for_players()`. Adding role-based modifiers is the same pattern as adding `"charmed"` to the status set. No architectural change needed.

## Architecture Diagram

```mermaid
graph TD
    subgraph "Genre Pack (inherited)"
        GP[pulp_noir] --> Rules[Rules]
        GP --> Tone[Tone/Art/Audio]
        GP --> NPCArch[NPC Archetypes]
    end

    subgraph "Scenario Pack (new)"
        SP[midnight_express] --> AM[Assignment Matrix]
        SP --> CG[Clue Graph DAG]
        SP --> ATM[Atmosphere Matrix]
        SP --> NPC_Layers[NPC Depth Layers]
        SP --> Pacing[Pacing Clock]
    end

    GP -.->|inherits| SP

    subgraph "Session Init"
        AE[Assignment Engine] --> |selects| Killer[Hidden Role]
        AE --> |selects| Motive
        AE --> |selects| Method
        AE --> |selects| Atmosphere
        AE --> |activates| EvidenceSubgraph[Evidence Subgraph]
        AE --> |scatters| RedHerrings[Red Herrings]
        CM[Cumulative Memory] --> |avoids repeats| AE
        CM --> |unlocks depths| NPC_Layers
    end

    subgraph "Turn Loop (existing, extended)"
        Input[Player Action] --> IR[Intent Router]
        IR --> |investigate| Narrator
        IR --> |interrogate| NPCAgent[NPC Agent]
        IR --> |accuse| AccMech[Accusation Mechanic]

        Narrator --> |context| ScenCtx[Scenario Context Builder]
        NPCAgent --> |context| ScenCtx
        ScenCtx --> |reads| Killer
        ScenCtx --> |reads| NPC_Layers
        ScenCtx --> |reads| EvidenceSubgraph

        AccMech --> |evaluates| Killer
        AccMech --> |consequence| GameState
    end

    subgraph "Pacing (trope engine)"
        SceneCounter[Scene Counter] --> |progression| TropeEngine[Trope Engine]
        TropeEngine --> |beats| PressureEvents[Pressure Events]
        TropeEngine --> |hints| Narrator
    end

    subgraph "Multiplayer (existing)"
        PR[Perception Rewriter] --> |role-filtered| PlayerA[Player A sees...]
        PR --> |role-filtered| PlayerB[Player B sees...]
        Aside[Aside Parameter] --> |private notes| NPCAgent
    end

    subgraph "Post-Session"
        SessionArchiver --> CM
        SessionArchiver --> |score| Newspaper[Newspaper Writeup]
        SessionArchiver --> |fragments| RAG[RAG Retriever]
    end
```

## Reuse Inventory

| Existing System | Reused For | Changes Needed |
|----------------|-----------|----------------|
| GenrePack + Loader | Scenario inherits genre config | Add `load_scenario()`, `scenarios/` discovery |
| Trope engine | Pacing clock (scene budget → progression) | Map scene counter to trope progression |
| NPC archetypes + registry | Suspect cast management | Add `hidden_role`, `when_guilty`, `when_innocent` fields |
| NPC agent + format_npc_context | Guilt-aware dialogue | Inject `[CONFIDENTIAL]` role blocks into context |
| Perception rewriter | Role-based asymmetric narration | Add role modifiers to perception set |
| RAG retriever | Cumulative memory across runs | Add `scenario_cumulative` source type |
| Intent router | Accusation detection | Add `ACCUSE` intent category |
| Aside parameter (TurnManager) | Hidden-role private communication | Already built and merged |
| GameState.apply_patch() | Evidence discovery, accusation consequences | Add `discovered_clues`, `accusations` to patch |
| Narrative log (JSONL) | Session archive | Same append-only pattern |
| WorldStatePatch | Clue discovery tracking | Add `clues_discovered` field |

## New Code Required

| Component | Location | Size Estimate |
|-----------|----------|---------------|
| `ScenarioPack` model | `sidequest/genre/models.py` | ~150 lines |
| `AssignmentEngine` | `sidequest/scenario/assignment.py` | ~200 lines |
| `ClueGraph` model + activation | `sidequest/scenario/clue_graph.py` | ~250 lines |
| `ScenarioContextBuilder` | `sidequest/scenario/context.py` | ~200 lines |
| `AccusationHandler` | `sidequest/scenario/accusation.py` | ~150 lines |
| `SessionArchiver` | `sidequest/scenario/archiver.py` | ~150 lines |
| `NPC depth layers` (universal) | `sidequest/game/npc.py` + `sidequest/agents/npc.py` | ~120 lines (model + context formatting + unlock evaluation) |
| `DepthTracker` | `sidequest/game/depth_tracker.py` | ~100 lines (unlock tracking, persistence) |
| Orchestrator integration | `sidequest/orchestrator.py` | ~100 lines (hooks into existing flow) |

**Total new code: ~1,420 lines** across 7 new files and 3 modified files. NPC depth layers benefit all game modes, not just scenarios. The rest is content (YAML scenario and archetype definitions).

## Alternatives Considered

**Alternative 1: Separate ScenarioEngine class.** A standalone engine parallel to the Orchestrator that manages scenario-specific logic. Rejected — would duplicate agent coordination, context building, and streaming infrastructure. The Orchestrator already does all of this; scenarios are a *mode*, not a separate system.

**Alternative 2: Scenario as a World variant.** Treat scenarios as `worlds/` within a genre pack, using the existing world merge mechanism. Rejected — worlds modify lore and geography but don't have assignment matrices, clue graphs, or pacing clocks. Scenarios need their own schema.

**Alternative 3: Hard-code the first scenario.** Build Murder on the Midnight Express as a one-off, extract the pattern later. Rejected — the Reservoir Dogs rat hunt variant proves the engine needs to be generic from day one. Building the abstraction first costs marginally more and prevents a rewrite.

## Consequences

- Scenarios become first-class content alongside genre packs and worlds
- The trope engine gains a new use case (pacing clock) without modification
- NPC depth layers create a progression system orthogonal to character progression
- Cumulative memory establishes a precedent for cross-session learning that could extend to campaigns
- The accusation mechanic introduces a new intent type, requiring intent router training

## Related ADRs

- [Genre Pack Architecture](adr-genre-pack-architecture.md) — parent structure
- [RAG Lore Retrieval](adr-rag-lore-retrieval.md) — cumulative memory retrieval
- [Perception Rewriter](adr-perception-rewriter.md) — role-based asymmetric narration
- [Trope Engine](adr-trope-engine.md) — pacing clock mechanism
- [NPC Disposition System](adr-npc-disposition-system.md) — suspicion tracking
- [Intent-Based Agent Routing](adr-intent-based-agent-routing.md) — accusation routing
