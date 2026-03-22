# Step 15: Narrative Tropes

<purpose>
Design 4-6 escalating plot thread templates (tropes) that drive campaigns. These are reusable narrative structures with triggers, escalation stages, and resolution options. They run in the background and create emergent story pressure.
</purpose>

<instructions>
1. Review genre vision, archetypes, and combat/magic design from prior steps
2. Elicit 4-6 plot thread templates that feel genre-native
3. For each trope: define escalation stages (0.0 to 1.0)
4. Configure passive progression rates and accelerators/decelerators
5. Link tropes to NPC archetypes where relevant
6. Write tropes.yaml to `genre_packs/{slug}/tropes.yaml`
</instructions>

<output>
- 4-6 narrative tropes defined with full escalation chains
- Passive progression configured for each trope
- Tropes linked to NPC archetypes
- `genre_packs/{slug}/tropes.yaml` written
</output>

## How Tropes Work

Tropes are **background plot threads** that progress over time and in response to player actions. They create narrative pressure even when the player is not actively engaging with them.

Each trope has:
- **Triggers** — what activates this trope
- **Escalation stages** — events that fire at specific tension levels (0.0 to 1.0)
- **Passive progression** — the trope advances slowly on its own
- **Accelerators** — player actions/keywords that speed it up
- **Decelerators** — player actions that slow it down
- **Resolution hints** — possible endings

## Reference: low_fantasy tropes.yaml (Condensed)

```yaml
- id: inquisition_closes_in
  name: The Inquisition Closes In
  description: >-
    The Order of the Ashen Veil tightens its grip on the region...
  category: conflict
  triggers:
    - use of magic
    - discovery of arcane items
  narrative_hints:
    - inquisitor patrols appear on the road
    - villagers whisper about recent burnings
  tension_level: 0.7
  resolution_hints:
    - expose the Veil's corruption
    - broker a truce between the Veil and practitioners
    - ignite open rebellion against the Order
  tags: [faction, persecution, magic]
  escalation:
    - at: 0.2
      event: >-
        An Ashen Veil patrol stops the party and inspects their
        belongings for arcane contraband.
      npcs_involved: [Zealous Inquisitor]
      stakes: Any magical items could be confiscated.
    - at: 0.4
      event: >-
        A hedge witch the party has met is arrested...
      npcs_involved: [Hedge Witch, Zealous Inquisitor]
      stakes: An ally may be lost.
    - at: 0.6
      event: >-
        The Inquisition issues a writ naming the party...
      npcs_involved: [Zealous Inquisitor]
      stakes: The party is now hunted.
    - at: 0.8
      event: >-
        The Grand Inquisitor arrives with a full retinue...
      npcs_involved: [Zealous Inquisitor]
      stakes: Open movement becomes dangerous.
    - at: 1.0
      event: >-
        The Inquisition launches a coordinated purge...
      npcs_involved: [Zealous Inquisitor]
      stakes: Total suppression. Allies face death.
  passive_progression:
    rate_per_turn: 0.01
    rate_per_day: 0.02
    accelerators:
      - magic
      - spell
      - arcane
    decelerators:
      - hide
      - disguise
      - bribe inquisitor
    accelerator_bonus: 0.05
    decelerator_penalty: 0.03
```

## Elicitation Questions

### 1. Genre-Specific Conflicts

> What are the 4-6 recurring conflict types in this genre? These should be stories that could happen in any campaign, not one-off events.
>
> Common categories:
> - **conflict** — war, persecution, power struggle
> - **revelation** — hidden truth, returning power, uncovered secret
> - **humanitarian** — plague, famine, refugee crisis
> - **economic** — trade war, resource scarcity, currency collapse
> - **supernatural** — ancient power, dimensional breach, corruption spread
> - **political** — succession crisis, factional split, foreign invasion
>
> For each, give a name and 1-2 sentence concept.

### 2. For Each Trope

> **{Trope Name}:**
>
> - **id** — snake_case identifier
> - **description** — 2-3 sentences of what is happening
> - **category** — conflict, revelation, humanitarian, economic, supernatural, political
> - **triggers** — 2-3 player actions that start this trope
> - **narrative_hints** — 2-3 environmental clues the narrator drops
> - **tension_level** — base tension (0.0-1.0, how serious is this?)
> - **resolution_hints** — 2-3 possible endings
> - **tags** — searchable tags

### 3. Escalation Stages

> For each trope, design 4-5 escalation stages from 0.2 to 1.0:
>
> - **at** — tension level that triggers this stage (0.2, 0.4, 0.6, 0.8, 1.0)
> - **event** — 2-3 sentences describing what happens
> - **npcs_involved** — which archetype names are present? (must match archetypes.yaml)
> - **stakes** — 1 sentence: what does the party risk?
>
> Each stage should escalate: from "minor inconvenience" at 0.2 to "world-changing crisis" at 1.0.

### 4. Passive Progression

> How fast does this trope advance on its own?
>
> - **rate_per_turn** — how much tension increases per player turn (0.005-0.02)
> - **rate_per_day** — how much tension increases per in-game day (0.01-0.03)
> - **accelerators** — keywords in player actions that speed it up (3-5)
> - **decelerators** — keywords in player actions that slow it down (3-5)
> - **accelerator_bonus** — how much each accelerator keyword adds (0.03-0.05)
> - **decelerator_penalty** — how much each decelerator keyword subtracts (0.02-0.04)

### 5. Cross-Trope Interactions

> Do any tropes interact? For example:
> - Does the magic persecution trope interact with the ancient power trope?
> - Does the economic collapse feed into the military conflict?
>
> Note these interactions in the trope tags for the world_state agent.

## Output: tropes.yaml

Write 4-6 full trope definitions:

```yaml
- id: {trope_id}
  name: {Trope Name}
  description: >-
    {2-3 sentences}
  category: {conflict|revelation|humanitarian|economic|supernatural|political}
  triggers:
    - {trigger1}
    - {trigger2}
  narrative_hints:
    - {hint1}
    - {hint2}
  tension_level: {0.0-1.0}
  resolution_hints:
    - {option1}
    - {option2}
    - {option3}
  tags: [{tag1}, {tag2}]
  escalation:
    - at: {0.2}
      event: >-
        {2-3 sentences}
      npcs_involved: [{Archetype Name}]
      stakes: {1 sentence}
    - at: {0.4}
      event: >-
        ...
      npcs_involved: []
      stakes: ...
    - at: {0.6}
      ...
    - at: {0.8}
      ...
    - at: {1.0}
      ...
  passive_progression:
    rate_per_turn: {0.005-0.02}
    rate_per_day: {0.01-0.03}
    accelerators:
      - {keyword}
    decelerators:
      - {keyword}
    accelerator_bonus: {0.03-0.05}
    decelerator_penalty: {0.02-0.04}
```

Save to: `genre_packs/{slug}/tropes.yaml`

## SUCCESS CRITERIA

- 4-6 tropes defined with genre-native conflicts
- Each trope has 4-5 escalation stages from minor to catastrophic
- Passive progression rates are balanced (not too fast, not too slow)
- NPC archetypes from step 6 are referenced in escalation events
- Resolution hints offer meaningful player choice
- Tags enable cross-trope awareness
- tropes.yaml written and valid YAML

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-validate" next="step-16-validate">
    Tropes locked in — continue to Validation
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to revise a trope
  </case>
  <case value="back-to-audio" next="step-14-audio">
    Back — the tropes change the audio mood design
  </case>
</switch>
