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
