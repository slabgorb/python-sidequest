# Epic 16: Narrative Trope Engine

## Overview

The Narrative Trope Engine introduces a system for recognizing, activating, and progressing narrative tropes during gameplay -- story patterns like "The Mentor's Sacrifice," "Corruption of Power," or "The Reluctant Hero" that shape the overarching narrative arc. Tropes are defined in genre packs as structured YAML, tracked as first-class state in `GameState`, detected and progressed by the world state agent, and injected as narrative pressure into the narrator's responses. The result: stories that organically develop familiar dramatic structures without railroading the player, because the system nudges tone and tension rather than dictating plot.

**Priority:** P1
**Repo:** .
**Stories:** 5 (11 points)

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **Architecture** (`docs/architecture.md`) | Agents section (narrator, world_state), Genre System, Game State |
| **Genre Packs** (`docs/genre-packs.md`) | Full file reference -- tropes.yaml will follow the same optional-file pattern as archetypes.yaml |
| **Epic YAML** (`sprint/epic-16.yaml`) | Story breakdown, dependencies, workflows |

## Background

### The Problem: Stories Without Structure

SideQuest's current narrative system is reactive. The narrator describes what happens in response to player actions. The world state agent tracks factual changes (location, inventory, quest progress). NPCs respond based on personality and disposition. But none of these agents have any awareness of *story shape* -- the dramatic arcs and patterns that make a narrative feel purposeful rather than random.

A player might spend 10 sessions wandering between taverns and dungeons, accumulating quests and loot, without the story ever building toward a climax or developing thematic tension. The world reacts to the player, but it does not *push back* with narrative intent. There is no sense that events are building toward something, no foreshadowing, no escalation of stakes that follows recognizable dramatic patterns.

### What Tropes Provide

Narrative tropes are recurring story patterns that audiences recognize and find satisfying -- not cliches to be avoided, but structural tools that give stories shape. Examples relevant to low fantasy:

- **The Corruption Arc**: A character or faction gains power and is gradually consumed by it. The world darkens around them. Allies become uneasy. The final confrontation is tragic rather than triumphant.
- **The Reluctant Hero**: The protagonist resists the call to action. Early narrative pressure emphasizes the cost of involvement. The turning point comes when inaction becomes more costly than action.
- **Betrayal From Within**: An ally is revealed as compromised. Early stages plant subtle inconsistencies. The world state agent tracks trust signals. The narrator weaves in foreshadowing.
- **The Siege**: A community is threatened. Resources dwindle. Morale breaks. The resolution depends on choices made under pressure.

These tropes do not script events. They create *narrative pressure* -- a set of tonal and situational nudges that the narrator incorporates into descriptions, and that the world state agent uses to bias event progression. The player remains in control of their actions; the trope shapes how the world responds.

### Why Genre Packs Own Trope Definitions

Different genres have different tropes. A cosmic horror pack would define "Slow Descent Into Madness" and "The Thing That Should Not Be." A heroic fantasy pack would define "The Chosen One's Burden" and "The Fellowship Tested." By placing trope definitions in genre packs (as a new optional `tropes.yaml` file), each genre can curate the story patterns that fit its tone and themes. The engine is genre-agnostic; the tropes are genre-specific.

### Current State

No trope infrastructure exists. The relevant integration points are:

- **Genre pack loader** (`sidequest/genre/loader.py`): Already supports optional YAML files via `_FILE_MAP`. Adding `tropes.yaml` follows the established pattern.
- **Genre models** (`sidequest/genre/models.py`): All models use `ConfigDict(extra="allow")` and Pydantic validation. A `TropeDefinition` model fits naturally.
- **GameState** (`sidequest/game/state.py`): Already tracks combat state, quest log, narrative log, and character evolution. Trope state is a new top-level field.
- **World state agent** (`sidequest/agents/world_state.py`): Already produces JSON patches. Trope stage transitions are a new patch type.
- **Narrator agent** (`sidequest/agents/narrator.py`): Already receives `[GENRE CONTEXT]` and `[GAME STATE]` blocks. Active trope pressure is a new context block.

## Technical Architecture

### Component Diagram

```
genre_packs/low_fantasy/tropes.yaml
       |
       v
GenrePackLoader._FILE_MAP["tropes.yaml"]
       |
       v
GenrePack.tropes: list[TropeDefinition]
       |
       ├──────────────────────────────────┐
       v                                  v
  Orchestrator                      Orchestrator
  (world_state prompt)              (narrator prompt)
       |                                  |
       v                                  v
  World State Agent                 Narrator Agent
  "detect triggers,                 "weave active trope
   advance stages"                   pressure into prose"
       |                                  |
       v                                  |
  WorldStatePatch                         |
  { trope_updates: ... }                  |
       |                                  |
       v                                  |
  GameState.active_tropes                 |
  (TropeState tracking)                   |
       |                                  |
       └───── read by ────────────────────┘
```

### Key Files (New)

| File | Purpose |
|------|---------|
| `sidequest/genre/models.py` | Add `TropeStage`, `TropeDefinition` Pydantic models |
| `sidequest/game/state.py` | Add `TropeState` model, `active_tropes` field on `GameState`, `apply_patch` trope handling |
| `sidequest/agents/world_state.py` | Extend `WorldStatePatch` with `trope_updates`, extend system prompt with trope awareness |
| `sidequest/agents/narrator.py` | Add `[ACTIVE TROPES]` context block formatting |
| `sidequest/genre/loader.py` | Register `tropes.yaml` in `_FILE_MAP` |
| `sidequest/orchestrator.py` | Wire trope context into narrator and world_state prompts, format active trope state |
| `genre_packs/low_fantasy/tropes.yaml` | Initial curated trope definitions for the default genre pack |

### Key Files (Existing, Modified)

| File | Modification |
|------|-------------|
| `sidequest/genre/loader.py` | Add `tropes.yaml` entry to `_FILE_MAP` (optional, list, `TropeDefinition`) |
| `sidequest/genre/models.py` | Add `TropeStage`, `TropeDefinition` models; add `tropes` field to `GenrePack` |
| `sidequest/game/state.py` | Add `TropeState` model; add `active_tropes: list[TropeState]` to `GameState`; extend `apply_patch` |
| `sidequest/agents/world_state.py` | Add `trope_updates` to `WorldStatePatch`; extend system prompt |
| `sidequest/agents/narrator.py` | Add trope context formatting function |
| `sidequest/orchestrator.py` | Inject trope definitions into world_state prompt; inject active trope pressure into narrator prompt |

### Data Models

#### TropeDefinition (genre pack YAML)

```python
class TropeStage(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str                          # e.g., "foreshadowing", "escalation", "climax"
    description: str                 # What this stage looks like narratively
    narrative_pressure: str          # Instructions for the narrator at this stage
    trigger_conditions: list[str]    # Natural-language conditions the world_state agent evaluates
    duration_hint: str = ""          # e.g., "2-4 turns", "until player acts"

class TropeDefinition(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str                          # e.g., "corruption_arc"
    name: str                        # e.g., "The Corruption Arc"
    description: str                 # What this trope is about
    genre_tags: list[str] = []       # e.g., ["dark", "political", "moral"]
    stages: list[TropeStage]         # Ordered progression
    activation_conditions: list[str] # When the world_state agent should activate this trope
    incompatible_with: list[str] = [] # Trope IDs that cannot be active simultaneously
```

#### TropeState (runtime tracking in GameState)

```python
class TropeState(BaseModel):
    trope_id: str                    # References TropeDefinition.id
    current_stage: str               # Current TropeStage.id
    activated_turn: int = 0          # Turn number when activated
    stage_entered_turn: int = 0      # Turn number when current stage was entered
    metadata: dict[str, Any] = {}    # Stage-specific data (e.g., which NPC is the betrayer)
```

### Data Flow: Trope Lifecycle

```
1. DORMANT
   - TropeDefinition exists in genre pack
   - World state agent sees activation_conditions in its prompt context
   - No runtime state

2. ACTIVATION
   - World state agent detects activation_conditions are met
   - Emits trope_updates patch: { "activate": "corruption_arc", "metadata": { "target": "Baron Aldric" } }
   - GameState creates TropeState, sets current_stage to first stage
   - Narrator receives [ACTIVE TROPES] block with stage 1 narrative_pressure

3. PROGRESSION
   - Each turn, world state agent evaluates trigger_conditions for next stage
   - When conditions met, emits: { "advance": "corruption_arc", "to_stage": "escalation" }
   - GameState updates TropeState.current_stage
   - Narrator receives updated narrative_pressure for the new stage

4. RESOLUTION
   - Final stage reached and its conditions are met
   - World state agent emits: { "resolve": "corruption_arc" }
   - GameState removes TropeState from active_tropes (or marks resolved)
   - Narrator stops receiving pressure for this trope
```

### WorldStatePatch Extension

The existing `WorldStatePatch` model uses `extra="forbid"`, so a new field must be explicitly added:

```python
class WorldStatePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # ... existing fields ...
    trope_updates: dict[str, Any] | None = None
    # Expected shape:
    # { "activate": "trope_id", "metadata": {...} }
    # { "advance": "trope_id", "to_stage": "stage_id" }
    # { "resolve": "trope_id" }
```

The `apply_patch` method on `GameState` must handle the new `trope_updates` key, creating, advancing, or resolving `TropeState` entries in `active_tropes`.

### Narrator Integration

The narrator receives trope context as a new block appended to its prompt context. This block is formatted per-turn from the active tropes in `GameState`:

```
[ACTIVE TROPES]
## The Corruption Arc (Stage: Escalation)
Baron Aldric's power grows. Subtle wrongness in his decisions.
Narrative pressure: Describe the Baron's actions as increasingly
detached and cold. Allies notice but hesitate to speak. The air
around his keep feels heavy, like a storm that never breaks.
```

This block is injected alongside `[GAME STATE]` and `[PLAYER ACTION]` in the message sent to the narrator each turn. The narrator is not told to "run" the trope -- it receives tonal and atmospheric guidance that it weaves into its natural prose.

### Orchestrator Wiring

The orchestrator is the integration hub. Its responsibilities for tropes:

1. **At construction**: If `genre_pack.tropes` is non-empty, append trope definitions (IDs, names, activation conditions) to the world state agent's system prompt as a `[TROPE DEFINITIONS]` context block.
2. **Per turn (before narrator call)**: Format `state.active_tropes` into an `[ACTIVE TROPES]` block and include it in the message sent to the narrator.
3. **Per turn (after world_state response)**: The existing `_apply_state_update` path already calls `apply_patch`, which will now handle `trope_updates`.

No new agent sessions are needed. No new agent processes. The trope engine operates entirely through existing agent communication channels with enriched context.

## Cross-Epic Dependencies

**Depends on:**
- No hard dependencies. Epic 16 builds on core infrastructure (genre packs, GameState, agents) that already exists and is stable.

**Depended on by:**
- No current epics depend on Epic 16. The trope engine is a new narrative capability layer. Future epics involving campaign management or multi-session story arcs would likely build on trope state.

**Soft relationships:**
- **Epic 11 (Perception & Asymmetric Information)**: Trope-driven narrative pressure could interact with perception rewrites -- a "corruption" trope might cause a charmed character to perceive the corrupted NPC differently. This is a future enhancement, not a dependency.
- **Discord epics (9-15)**: Trope state is transparent to the delivery layer. Discord players receive trope-influenced narration without any Discord-specific work.
