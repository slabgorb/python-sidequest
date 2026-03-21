# ADR: Unified Character Model — Narrative Identity and Mechanical Stats in One Object

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Early in development (Epic 1), the character system had separate models: `NarrativeCharacter` for story elements (personality, relationships, backstory) and mechanical fields for game stats (HP, AC, stats, level). This separation seemed clean — narrative and mechanics are different concerns.

In practice, the separation created problems:
1. Agents needed to reference both models simultaneously — the narrator needs personality AND HP
2. The world_state agent patches both narrative and mechanical fields in the same turn
3. Save/load had to serialize two objects per character
4. The character builder produced both objects from the same creation flow

At Epic 1, Story 10, the decision was made to merge them.

## Decision

**A single `Character` Pydantic model combines narrative identity and mechanical stats. All agents read from and patch the same object.**

### Model Structure

```python
class Character(BaseModel):
    # === Narrative Identity ===
    name: str
    description: str
    backstory: str
    personality: str
    relationships: list[Relationship]
    narrative_state: NarrativeState    # situation, emotional_state, goals
    statuses: list[str]                # perception-altering conditions
    hooks: list[NarrativeHook]         # authorized backstory (origin, wound, goal, secret)

    # === Mechanical Stats ===
    char_class: str
    race: str
    level: int
    hp: int
    max_hp: int
    ac: int
    stats: dict[str, int]              # genre-defined ability scores
    inventory: Inventory               # dual coal/diamond items
    progression: ProgressionState      # affinities, milestones, milestone_count
```

### Why Unified

**1. Agents see the whole character.** The narrator needs personality to write dialogue AND HP to describe injuries. The combat agent needs stats AND relationships (grudges affect tactics). Splitting them forces every agent to receive two objects.

**2. Patches are atomic.** A single turn might change HP (mechanical), emotional_state (narrative), and inventory (both). One patch to one object is simpler than coordinating patches across two objects.

**3. The character builder produces one output.** Scene choices generate mechanical effects (stat boosts) AND narrative hooks simultaneously. A unified model means one `build()` call, one return value.

**4. Save/load is straightforward.** One JSON file per character, one `model_dump()`, one `model_validate()`.

### Narrative-First Philosophy

Despite being unified, the model is **narrative-first**: narrative fields are defined before mechanical fields, narrative hooks are the primary backstory mechanism (not stats), and the narrator formats items by `narrative_weight`, not by mechanical power.

The PRD captures this: "who they are, not what stats they have."

### NPC Parallel

NPCs use the same unified pattern:

```python
class NPC(BaseModel):
    # Narrative: name, description, personality, backstory, dialogue_quirks
    # Mechanical: disposition, attitude, hp, ac, stats, inventory
```

The NPCRegistry manages NPCs as unified objects. The disposition → attitude derivation (see ADR: NPC Disposition System) is an example of mechanical → narrative translation within one model.

## Alternatives Considered

**1. Keep separate models with a composite wrapper**
Rejected. The wrapper would just be the unified model with extra indirection.

**2. Inheritance (MechanicalBase → NarrativeCharacter)**
Rejected. The relationship isn't hierarchical — narrative and mechanical fields are peers, not parent/child.

**3. Mixins (NarrativeMixin + MechanicalMixin → Character)**
Considered. Would allow reuse of NarrativeMixin for NPCs. Rejected because Pydantic model composition with mixins adds complexity without meaningful benefit.

## Consequences

**Positive:**
- Single object per character — simple to reason about, serialize, and patch
- All agents get the complete picture without object coordination
- Character builder outputs one object
- Narrative-first field ordering guides prompt formatting

**Negative:**
- Large model — Character has many fields, some irrelevant to specific agents
- No enforced access control — the narrator CAN read HP even if it shouldn't reference numbers
- NPC and Character share many fields but are separate models (no shared base class)
- The model grows as new systems are added (progression, inventory, statuses)
