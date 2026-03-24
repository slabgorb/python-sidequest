---
story_id: "56-8"
jira_key: none
epic: "56"
workflow: "tdd"
---
# Story 56-8: Scenario: Murder on the Midnight Express

## Story Details
- **ID:** 56-8
- **Title:** Scenario: Murder on the Midnight Express — Orient Express locked-room mystery scenario pack
- **Jira Key:** none (personal project)
- **Workflow:** tdd
- **Stack Parent:** none (completed foundation)
- **Points:** 8

## Acceptance Criteria

1. **Scenario YAML Structure** — Midnight Express scenario pack has complete scenario.yaml defining:
   - 4-6 player roles with archetype hints and narrative positions
   - 3 acts with clear pacing beats and narrator tone guidance
   - Scene budget (14-18 scenes for 3-4 hour session)
   - Pressure events at key plot moments
   - Escalation beats at 50%, 75%, and climax

2. **NPC Definition** — npcs.yaml defines 5-7 suspects with:
   - Distinct archetypes (conductor, passenger, steward, porter, etc.)
   - Conlang names using pulp noir/Victorian era conventions
   - When-guilty truth, cover story, and breaking evidence
   - When-innocent actual activity, suspicions, and secrets
   - Behavioral quirks and appearance details for narrator

3. **Clue Graph** — clue_graph.yaml with 8-10 clues exercising:
   - Multiple discovery methods: forensic, interrogate, observe, search
   - Visibility levels: obvious, hidden, requires_skill
   - Red herrings and misdirection
   - Dependencies and deduction chains
   - Location mapping (train car specific)

4. **Assignment Matrix** — assignment_matrix.yaml defining:
   - 3 suspect configurations (innocent A, guilty B, guilty C variants)
   - Motive vocabulary: betrayal, revenge, greed, jealousy, ambition
   - Method vocabulary: poison, suffocation, stabbing, blunt_force, staged_accident
   - Opportunity mapping: locked_car, dining_hall, sleeping_berth, corridor, engineering

5. **Atmosphere Matrix** — atmosphere_matrix.yaml with 3+ variants:
   - Weather/setting conditions (stormy night, dawn approach, midnight)
   - Mood baselines specific to Orient Express (claustrophobic, paranoid, tense)
   - Concurrent events (power loss, bridge crossing, station stop)
   - NPC mood overrides affecting suspect interrogation tone

6. **Test Coverage** — All scenario components have unit tests:
   - scenario.yaml schema validation and pacing calculations
   - NPC prompt generation from when_guilty and when_innocent states
   - Clue graph activation (linear chains, dependencies, red herrings)
   - Assignment resolution and suspect determination
   - Atmosphere variant application (mood, weather, events)

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-24T12:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T12:00:00Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No deviations from spec.

## Implementation Notes

### Foundation: Scenario Engine (Stories 56-2 through 56-7)

This story depends on a fully-wired scenario engine built in preceding stories:

- **56-2: AssignmentEngine** (`sidequest/scenario/engine.py`) — Assigns guilty/innocent roles to suspects, resolves accusations
- **56-3: NpcPromptBuilder** (`sidequest/scenario/npc_prompts.py`) — Generates narrator prompts for NPC interrogations from scenario data
- **56-4: ClueGraphActivator** (`sidequest/scenario/clue_activation.py`) — Manages clue discovery and visibility based on player actions
- **56-5: PacingClockRuntime** (`sidequest/scenario/pacing.py`) — Drives scene pacing, escalation events, and pressure beats
- **56-6: SessionArchiver + DepthTracker** (`sidequest/scenario/archiver.py`, `sidequest/game/depth_tracker.py`) — Persists session data, tracks clue discovery depth
- **56-7: AccusationResolver** (`sidequest/scenario/accusation.py`) — Validates accusations and determines guilt/innocence with tie-breaking

### Scenario Pack Structure

The Midnight Express scenario will be packaged at `genre_packs/low_fantasy/scenarios/midnight_express/`:

```
midnight_express/
├── scenario.yaml              # Pacing, acts, roles, pressure events
├── npcs.yaml                  # Suspects with when_guilty/when_innocent states
├── clue_graph.yaml            # Clues, discovery methods, dependencies, red herrings
├── assignment_matrix.yaml     # Suspect configurations, motives, methods, opportunities
├── atmosphere_matrix.yaml     # Variants: weather, mood, concurrent events
└── README.md                  # Scenario brief for narrators
```

### Test Fixtures

Reference test fixtures exist at `tests/fixtures/genre_packs/test_pack/scenarios/test_scenario/`:
- `scenario.yaml` — Pacing structure with acts and pressure events
- `npcs.yaml` — Suspect definitions with when_guilty/when_innocent patterns
- `clue_graph.yaml` — Graph structure with nodes, edges, red herrings
- `assignment_matrix.yaml` — Motive/method/opportunity vocabulary
- `atmosphere_matrix.yaml` — Multiple variants with concurrent events

### Naming Conventions

All NPC names must use conlang patterns appropriate to **Pulp Noir / Orient Express Era** (1920s-1930s):
- Eastern European: Varek, Kalia, Maren, Irina, Dmitri
- Arabic: Rashid, Amara, Karim, Leila
- Asian: Hiroshi, Mingshan, Kusari, Yuki
- French: Lucienne, Beaumont, Marchand, Dufour
- English: Thornton, Ashford, Blakemore, Whistler

Do NOT use generic English descriptors. All names must feel period-appropriate and culturally resonant.

---

Generated for TDD workflow. Session file enables task tracking and phase transitions.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `genre_packs/low_fantasy/scenarios/midnight_express/scenario.yaml` - Meta, 5 player roles, 3 acts, 16-scene budget, pressure events, escalation beats
- `genre_packs/low_fantasy/scenarios/midnight_express/npcs.yaml` - 6 suspects with conlang names, when_guilty/when_innocent overlays
- `genre_packs/low_fantasy/scenarios/midnight_express/clue_graph.yaml` - 9 clue nodes (DAG), 4 discovery methods, red herrings, deduction chain
- `genre_packs/low_fantasy/scenarios/midnight_express/assignment_matrix.yaml` - 6 suspects, full motive/method/opportunity vocabulary
- `genre_packs/low_fantasy/scenarios/midnight_express/atmosphere_matrix.yaml` - 3 variants with Orient Express mood baselines

**Tests:** 83/83 passing (GREEN)
**Branch:** feat/56-8-midnight-express-scenario (pushed)

**Handoff:** To next phase (verify or review)
