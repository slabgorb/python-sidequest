---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-12: BeliefState model — per-NPC knowledge bubble with initial beliefs YAML schema

## Business Context

NPCs in scenario packs currently operate from a fixed prompt — they know exactly what they were told at session init and nothing changes. Real suspects form opinions, hear rumours, and get lied to. The BeliefState model gives each NPC their own epistemological bubble: what they know for certain, what they suspect, what players have told them, and where those claims contradict their knowledge.

This is the foundation of the information bubble system. Only the guilty party knows full truth. Innocent NPCs have partial knowledge, suspicions, and observations — never certainty. Players can feed lies to manipulate NPC beliefs. NPCs act on perception, not omniscient puppet-mastering.

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/scenario/belief.py` | New file: `BeliefState`, `Claim`, `Suspicion`, `Contradiction` Pydantic models |
| `sidequest/game/state.py` | Add `npc_beliefs: dict[str, BeliefState]` field to GameState (serializable, excluded from player-facing context) |
| `sidequest/genre/models.py` | Add `initial_beliefs` field to `ScenarioNpc` model |
| `genre_packs/low_fantasy/scenarios/midnight_express/npcs.yaml` | Add `initial_beliefs` section to each NPC |

### BeliefState Model

```python
class Claim(BaseModel):
    """A statement made by a player (or another NPC) to this NPC."""
    source: str              # player_id or npc_id who made the claim
    content: str             # what was claimed
    scene_number: int        # when it was claimed
    believed: bool = True    # does the NPC currently believe it?

class Suspicion(BaseModel):
    """An NPC's suspicion about another NPC."""
    target_npc_id: str
    confidence: float = Field(ge=0.0, le=1.0)  # 0 = vague, 1 = certain
    basis: str               # why they suspect this person

class Contradiction(BaseModel):
    """A detected conflict between a claim and a known fact or another claim."""
    claim_content: str
    contradicts: str         # the fact or claim it conflicts with
    detected_at_scene: int

class BeliefState(BaseModel):
    """Per-NPC knowledge bubble — what this NPC believes to be true."""
    facts: list[str] = Field(default_factory=list)
    # Confirmed knowledge: things the NPC witnessed or knows firsthand

    suspicions: list[Suspicion] = Field(default_factory=list)
    # Who does this NPC suspect and with what confidence?

    player_claims: list[Claim] = Field(default_factory=list)
    # What have players told this NPC?

    contradictions: list[Contradiction] = Field(default_factory=list)
    # Detected conflicts between claims and known facts

    credibility: dict[str, float] = Field(default_factory=dict)
    # Per-source trust score (player_id or npc_id → 0.0-1.0)
    # Default trust for unknown sources: 0.5
```

### Initial Beliefs YAML Schema

In `npcs.yaml`, each NPC gains an `initial_beliefs` block populated at session init:

```yaml
- id: suspect_varek
  archetype_ref: train_conductor
  name: "Varek Ostrowski"
  initial_beliefs:
    facts:
      - "Was on duty in the engine room from 22:00 to midnight"
      - "Heard raised voices from the sleeping car around 23:30"
      - "The victim ordered a nightcap from the bar car at 22:15"
    suspicions:
      - target: suspect_lucienne
        confidence: 0.3
        basis: "Saw her pacing the corridor near the victim's berth"
    # credibility starts at default (0.5 for all sources)
  when_guilty:
    ...
  when_innocent:
    ...
```

The `initial_beliefs` section is role-agnostic — it represents what the NPC knows regardless of whether they are guilty or innocent in this run. The `when_guilty` / `when_innocent` overlays add role-specific knowledge on top.

### GameState Integration

```python
# In GameState:
npc_beliefs: dict[str, BeliefState] = Field(default_factory=dict)
# Keyed by npc_id. Serialized with game state. Excluded from agent context
# unless explicitly injected by the belief-aware prompt builder (56-13).
```

The `npc_beliefs` dict is populated at scenario init by merging:
1. `initial_beliefs` from the NPC YAML
2. Role-specific facts from `when_guilty` or `when_innocent` overlay (the guilty NPC knows the truth; innocents know their own alibi)

### Patterns to Follow

- **Pydantic models** — same pattern as `ScenarioAssignment`, `TropeState`, `CombatState`
- **Serializable** — must round-trip through `model_dump_json()` / `model_validate_json()` for save/load
- **Confidential** — belief state is god-view data. Individual NPCs only see their own beliefs (enforced in 56-13)
- **Scene-stamped claims** — claims record `scene_number` for timeline analysis in contradiction detection

### What NOT to Touch

- NpcPromptBuilder — belief-aware prompts are 56-13
- Claim creation from player input — lie injection is 56-14
- Autonomous NPC actions from beliefs — that is 56-15
- Contradiction detection logic — the model stores contradictions, but the detection algorithm is 56-14

## Scope Boundaries

**In scope:**
- `BeliefState`, `Claim`, `Suspicion`, `Contradiction` Pydantic models in `sidequest/scenario/belief.py`
- `initial_beliefs` field on `ScenarioNpc` in genre models
- `npc_beliefs` field on `GameState`
- Initial belief population at scenario init (merge YAML beliefs + role overlay facts)
- `initial_beliefs` sections for all Midnight Express NPCs in `npcs.yaml`
- Tests: model serialization round-trip, initial belief population from YAML, role-overlay fact merging, GameState save/load with beliefs

**Out of scope:**
- Belief-aware NPC prompts (56-13)
- Lie injection and claim creation (56-14)
- Contradiction detection algorithm (56-14)
- Autonomous NPC actions (56-15)
- Cross-NPC information spread (future)

## AC Context

### AC-1: BeliefState model validates and serializes

**What:** `BeliefState` with facts, suspicions, claims, contradictions, and credibility scores round-trips through JSON serialization without data loss.

**Verify:** Create a BeliefState with all fields populated. Dump to JSON, validate from JSON, assert equality. Assert `Suspicion.confidence` rejects values outside 0.0-1.0.

### AC-2: Initial beliefs load from NPC YAML

**What:** `ScenarioNpc` model accepts `initial_beliefs` field. Loading Midnight Express NPCs populates initial facts and suspicions for each NPC.

**Verify:** Load `npcs.yaml`. Assert each NPC with `initial_beliefs` has at least one fact. Assert suspicion targets reference valid NPC IDs within the scenario.

### AC-3: Role overlay merges into belief state

**What:** At scenario init, the guilty NPC's BeliefState includes facts from `when_guilty.truth` (they know what they did). Innocent NPCs include facts from `when_innocent.actual_activity` (they know their own alibi).

**Verify:** Given assignment with suspect_varek as guilty: assert Varek's belief facts include his truth. Assert Lucienne's (innocent) belief facts include her actual_activity. Assert no NPC's beliefs contain another NPC's role-overlay secrets.

### AC-4: GameState persists NPC beliefs

**What:** `npc_beliefs` field on GameState serializes and deserializes correctly. Beliefs survive save/load cycle.

**Verify:** Populate GameState with beliefs for 3 NPCs. Save to file, load from file, assert all beliefs match. Assert `npc_beliefs` is not included in player-facing context dumps.

### AC-5: All Midnight Express NPCs have initial beliefs

**What:** All 10 NPCs in `npcs.yaml` have `initial_beliefs` with at least 2 facts and at least 1 suspicion targeting another NPC in the scenario.

**Verify:** Load scenario, iterate NPCs, assert minimum belief population. Assert all suspicion targets are valid NPC IDs.
