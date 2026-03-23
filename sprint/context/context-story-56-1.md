---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-1: ScenarioPack schema — assignment matrix, clue graph, atmosphere matrix, pacing clock models

## Business Context

This is the foundation story — Pydantic models that define the data shape for all scenario packs. Without these models, no scenario can be loaded, validated, or processed. Every other story in the epic depends on this.

The models must be generic enough to serve both whodunit (physical evidence, deductive investigation) and rat hunt (behavioral evidence, social paranoia) variants. The same schema, different content.

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/genre/models.py` | Add `ScenarioPack`, `AssignmentMatrix`, `ClueNode`, `ClueEdge`, `ClueGraph`, `AtmosphereVariant`, `AtmosphereMatrix`, `PacingAct`, `PacingClock`, `NpcDepthLayer`, `NpcRoleOverlay` models |
| `sidequest/genre/loader.py` | Add `load_scenario(pack_name, scenario_name)` method to `GenrePackLoader`, add `scenarios/` directory discovery |
| `sidequest/genre/models.py` | Add `layers: list[NpcDepthLayer]` field to `NpcArchetype` (universal, not scenario-specific) |

### ScenarioPack Model

```python
class ScenarioPack(BaseModel):
    """A replayable scenario within a genre pack."""
    meta: ScenarioMeta  # name, version, description, duration_minutes, max_players
    assignment_matrix: AssignmentMatrix
    clue_graph: ClueGraph
    atmosphere: AtmosphereMatrix
    pacing: PacingClock
    npcs: list[ScenarioNpc]  # NPC role overlays referencing genre pack archetypes
    player_roles: list[PlayerRole] = []  # suggested player archetypes for compressed creation
```

### PlayerRole Model

The scenario suggests a role archetype for the player — not a fixed identity. "You're the detective" or "You're the veteran of the crew." The player fills in the details: name, personality, style. The rails are the *situation*, not the *identity*. Sherlock Holmes, Benoit Blanc, a nosy bartender, Miss Marple — they all work.

Character creation still runs, but compressed: pick your flavor, answer a hook question or two, and you're in. Skips the full genre-pack scene walkthrough in favor of getting to the action fast (2-hour session budget).

```python
class PlayerRoleHook(BaseModel):
    type: str  # MOTIVATION, RELATIONSHIP, SPECIALTY, etc.
    prompt: str  # "Why do you care about solving this?"

class PlayerRole(BaseModel):
    """A suggested player archetype for this scenario. Player chooses flavor, not identity."""
    id: str
    archetype_hint: str  # "A detective, private eye, journalist, or anyone with a reason to ask questions"
    narrative_position: str  # "You were called in / you're part of the crew / you stumbled into this"
    required_hooks: list[PlayerRoleHook] = []  # minimum hooks to establish stakes
    constraints: list[str] = []  # "Must have reason to interrogate NPCs", "Cannot be the killer in solo"
    suggested_flavors: list[str] = []  # "Hardboiled PI", "Retired cop", "Investigative journalist", "Nosy socialite"
```

**Midnight Express example:**
```yaml
player_roles:
  - id: lead_investigator
    archetype_hint: "A detective, private eye, journalist, retired cop, or anyone with a reason to ask uncomfortable questions"
    narrative_position: "You happen to be on the train when the murder occurs. The conductor asks for your help."
    required_hooks:
      - type: MOTIVATION
        prompt: "Why do you care about solving this? Professional duty, personal curiosity, or something else?"
    constraints:
      - "Must have a plausible reason to investigate"
      - "Cannot be the killer (in solo mode)"
    suggested_flavors:
      - "Hardboiled private eye"
      - "Retired police inspector"
      - "Investigative journalist"
      - "Eccentric amateur sleuth"
      - "Off-duty federal agent"
```

**Warehouse example:**
```yaml
player_roles:
  - id: crew_veteran
    archetype_hint: "A member of the heist crew — the one everyone trusts, the one who holds things together when they fall apart"
    narrative_position: "You planned this job. These are your people. And someone sold you out."
    required_hooks:
      - type: SPECIALTY
        prompt: "What's your role in the crew? Wheelman, safecracker, muscle, planner, or something else?"
      - type: RELATIONSHIP
        prompt: "Who in the crew did you personally bring in?"
    constraints:
      - "Must have pre-existing relationships with crew NPCs"
      - "In solo mode: cannot be the rat"
    suggested_flavors:
      - "The old-school professional"
      - "The hot-headed enforcer"
      - "The smooth-talking planner"
      - "The tech specialist"
```

### AssignmentMatrix Model

```python
class Suspect(BaseModel):
    id: str
    archetype_ref: str  # references NpcArchetype.id in genre pack
    can_be_guilty: bool = True
    motives: list[str]  # valid motives for this suspect
    methods: list[str]  # valid methods for this suspect
    opportunities: list[str]  # valid opportunity windows

class AssignmentMatrix(BaseModel):
    suspects: list[Suspect]
    motives: list[str]  # master list with descriptions
    methods: list[str]  # master list with descriptions
    opportunities: list[str]  # master list with descriptions
```

### ClueGraph Model

```python
class ClueNode(BaseModel):
    id: str
    type: Literal["physical", "behavioral", "testimonial", "deduction"]
    description: str
    discovery_method: Literal["search", "interrogate", "observe", "forensic"]
    visibility: Literal["obvious", "hidden", "requires_skill"]
    locations: list[str] = []  # shuffled each run (physical clues)
    implicates: list[str] = []  # suspect or deduction node IDs
    requires: list[str] = []  # prerequisite clue IDs (for deduction nodes)
    red_herring: bool = False
    planted_by: str | None = None  # innocent explanation source

class ClueEdge(BaseModel):
    from_node: str
    to_node: str
    relationship: Literal["proves", "suggests", "contradicts", "eliminates"]

class ClueGraph(BaseModel):
    nodes: list[ClueNode]
    edges: list[ClueEdge]
    red_herrings: list[ClueNode] = []
```

### AtmosphereMatrix Model

```python
class AtmosphereVariant(BaseModel):
    id: str
    weather: str
    setting_status: str  # e.g., "train_stopped", "warehouse_dark"
    mood_baseline: str  # injected into narrator tone
    concurrent_event: str | None = None  # secondary plot thread
    npc_mood_overrides: dict[str, str] = {}  # npc_id → mood seed

class AtmosphereMatrix(BaseModel):
    variants: list[AtmosphereVariant]
```

### PacingClock Model

```python
class PacingAct(BaseModel):
    id: str
    name: str
    scenes: int
    trope_range: tuple[float, float]  # maps to trope progression
    narrator_tone: str

class PressureEvent(BaseModel):
    at_scene: int
    event: str  # narrator injection text

class EscalationBeat(BaseModel):
    at: float  # trope progression threshold
    inject: str  # pacing hint text

class PacingClock(BaseModel):
    scene_budget: int = 14
    acts: list[PacingAct]
    pressure_events: list[PressureEvent] = []
    escalation_beats: list[EscalationBeat] = []
```

### NPC Depth Layers (universal — on NpcArchetype)

```python
class NpcDepthLayer(BaseModel):
    depth: int  # 0 = always available, 1+ = unlocked progressively
    facts: list[str]
    dialogue_style: str = ""

# Added to NpcArchetype:
class NpcArchetype(BaseModel):
    # ... existing fields ...
    layers: list[NpcDepthLayer] = []  # NEW — universal depth system
```

### Scenario NPC Overlays

```python
class NpcRoleOverlay(BaseModel):
    truth: str  # what they actually did
    cover_story: str
    breaking_evidence: list[str]  # clue IDs that crack them

class NpcInnocentOverlay(BaseModel):
    actual_activity: str  # real reason they look suspicious
    suspicion: str  # who they think did it
    secret: str  # non-crime secret making them evasive

class ScenarioNpc(BaseModel):
    id: str
    archetype_ref: str  # references NpcArchetype in genre pack
    name: str  # conlang-compliant
    when_guilty: NpcRoleOverlay
    when_innocent: NpcInnocentOverlay
```

### Loader Extension

```python
# In GenrePackLoader:
def load_scenario(self, pack_name: str, scenario_name: str) -> ScenarioPack:
    """Load a scenario from genre_packs/{pack}/scenarios/{scenario}/."""
    # Discover scenario directory
    # Load scenario.yaml, assignment_matrix.yaml, clue_graph.yaml,
    #   atmosphere_matrix.yaml, npcs.yaml
    # Validate: all archetype_refs exist in parent genre pack
    # Validate: clue graph is a valid DAG (no cycles)
    # Validate: all suspect IDs in assignment matrix match NPC IDs
    # Return hydrated ScenarioPack
```

### Patterns to Follow

- **Pydantic BaseModel with validation** — same as all genre pack models. Use `model_validator` for cross-field validation (e.g., clue graph DAG integrity).
- **YAML loading via `_load_files()` helper** — same loader pattern as genre pack files.
- **`extra = "allow"`** on models where genre packs may add custom fields — same as `WorldStatePatch`.

### What NOT to Touch

- Orchestrator — no runtime integration in this story
- NPC agent — no prompt injection yet
- GameState — no scenario state tracking yet
- Trope engine — no pacing wiring yet

## Scope Boundaries

**In scope:**
- All Pydantic models listed above
- `NpcDepthLayer` field added to `NpcArchetype` (universal)
- `GenrePackLoader.load_scenario()` method
- Scenario directory discovery (`scenarios/` within genre packs)
- Validation: DAG integrity, archetype refs, suspect-NPC alignment
- Tests: model construction, YAML round-trip, loader discovery, validation errors

**Out of scope:**
- Assignment engine runtime (56-2)
- Clue graph activation and placement (56-4)
- NPC prompt injection (56-3)
- Pacing clock wiring to trope engine (56-5)
- Actual scenario content YAML (56-8, 56-9)
- GameState integration (56-2 through 56-7)

## AC Context

### AC-1: ScenarioPack model loads from YAML

**What:** `ScenarioPack` Pydantic model can be constructed from a set of YAML files in a scenario directory. All fields validated.

**Why:** This is the data contract. Every other story reads from this model.

**Verify:** Load a test scenario YAML fixture, assert all fields populated, round-trip to dict and back.

### AC-2: ClueGraph validates as DAG

**What:** `ClueGraph` model validation rejects cyclic evidence chains. `requires` fields on deduction nodes must reference existing node IDs. `implicates` must reference valid suspect or node IDs.

**Why:** A cycle in the clue graph means an impossible investigation — clue A requires clue B requires clue A.

**Verify:** Valid graph passes validation. Graph with cycle raises `ValidationError`. Graph with dangling reference raises `ValidationError`.

### AC-3: AssignmentMatrix validates combinatorial integrity

**What:** Every suspect's `motives`, `methods`, `opportunities` lists reference entries in the master lists. At least one suspect has `can_be_guilty: true`.

**Why:** Invalid combinations would cause the assignment engine to fail at runtime.

**Verify:** Valid matrix passes. Matrix with unknown motive reference raises error. Matrix with no guilty-eligible suspects raises error.

### AC-4: NpcDepthLayer added to NpcArchetype universally

**What:** `NpcArchetype` gains an optional `layers: list[NpcDepthLayer]` field. Existing genre packs without layers continue to load (empty list default). Layers have `depth` (int), `facts` (list[str]), `dialogue_style` (str).

**Why:** Depth layers are universal — campaigns and scenarios both use them. The NPC model owns this, not the scenario pack.

**Verify:** Existing genre pack YAML loads without error (backward compatible). Archetype with layers field loads correctly. Depth 0 layer facts accessible immediately.

### AC-5: GenrePackLoader discovers scenarios

**What:** `GenrePackLoader.load_scenario(pack_name, scenario_name)` discovers and loads scenario directories from `genre_packs/{pack}/scenarios/{name}/`. Lists available scenarios via `list_scenarios(pack_name)`.

**Why:** Scenarios need the same discovery and validation pattern as worlds.

**Verify:** Loader finds test scenario directory. `list_scenarios()` returns scenario names. Missing scenario raises appropriate error. Archetype refs validated against parent genre pack.

### AC-6: PlayerRole model defines scenario player archetypes

**What:** `ScenarioPack.player_roles` contains a list of `PlayerRole` objects. Each has `archetype_hint` (what kind of character fits), `narrative_position` (why they're here), `required_hooks` (minimum creation questions), `constraints` (scenario-imposed limits), and `suggested_flavors` (quick-pick options for inspiration).

**Why:** 2-hour sessions can't spend 30 minutes on full character creation. The scenario suggests a role archetype but the player fills in identity — Sherlock Holmes, a nosy bartender, a father looking for his lost daughter. The rails are the *situation* (you're investigating / you're part of the crew), not the *identity*. Compressed creation: pick your flavor, answer a hook or two, play.

**Verify:** PlayerRole loads from YAML. Required hooks are present. Suggested flavors list is non-empty. Constraints are strings. ScenarioPack with no player_roles still loads (empty list default for backward compatibility).
