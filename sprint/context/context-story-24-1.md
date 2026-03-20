---
parent: context-epic-24.md
workflow: tdd
---

# Story 24-1: Core progression models — ProgressionState, AffinityState on Character

## Business Context

Characters in SideQuest are currently static after creation. `Character.level` is set once and never changes. There is no data structure to record that a rogue has been ambushing guards (Shadow affinity grows), that a fighter has been protecting allies (Iron affinity grows), or that the party rescued the village elder (a narrative milestone). Without these models, every other story in Epic 24 has nothing to read from or write to.

This story creates the data foundation for the entire progression system. `AffinityState` and `ProgressionState` are pure Pydantic models — no game logic, no patch wiring, no agent calls. Story 24-3 will wire them into `apply_patch()`. Story 24-2 will define the genre pack schema that configures thresholds and affinity names. All eight stories in the epic share this as their common data layer.

The Sunday 2026-03-22 game session requires milestone tracking and the session-end ceremony. Neither can ship without the models this story defines.

## Technical Guardrails

### Key files to modify

| File | Role |
|------|------|
| `sidequest/game/character.py` | Add `AffinityState` and `ProgressionState` models; attach `progression: ProgressionState` field to `Character` |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/game/item.py` | Reference pattern — `Item` and `Inventory` as nested Pydantic models with `Field(default_factory=...)` on the container; follow the same structure for `ProgressionState` on `Character` |
| `sidequest/game/state.py` | `GameState.save()` / `GameState.load()` use `model_dump_json()` / `model_validate_json()` — serialization is automatic as long as the models are valid Pydantic; no changes needed here |
| `tests/test_unified_character.py` | Existing character tests — all must stay green; the new `progression` field must have a default so existing `Character(name="Elara")` constructions continue to work without modification |
| `tests/test_save_reload.py` | Save/reload tests use `Character` objects — the new field must round-trip cleanly; `_rich_game_state()` builds characters without `progression`, so the default must be safe |

### Patterns to preserve

- **`Field(default_factory=...)` for mutable defaults.** `Character.inventory` uses `Field(default_factory=Inventory)`. The `progression` field must follow the same pattern: `progression: ProgressionState = Field(default_factory=ProgressionState)`.
- **Nested `BaseModel` composition.** `Inventory` contains `list[Item]`. `ProgressionState` contains `list[AffinityState]`. Both levels are `BaseModel` subclasses — no `dict` or raw type at either level.
- **No `model_config = ConfigDict(extra="allow")` on progression models.** Only `Item` and `Inventory` opt into extra fields (for genre-pack extensibility). Progression models should be strict.
- **`field_validator` stays in `Character`, not in sub-models.** The existing validators (`_migrate_inventory`, `name_must_not_be_blank`) are on `Character`. Don't add validators to `ProgressionState` or `AffinityState` unless there's a direct AC requirement.
- **`model_post_init` HP logic is untouched.** The HP-by-class default calculation in `Character.model_post_init` must not be modified.

### What NOT to touch

- `sidequest/game/state.py` — no progression patch branch yet (that is 24-3)
- `sidequest/game/progression.py` — does not exist yet; creating it is out of scope for this story
- `sidequest/genre/models.py` — `ProgressionConfig` and `AffinityDefinition` genre pack models are 24-2
- `tests/test_unified_character.py` — must remain green with zero modifications; the new field's default takes care of backward compatibility
- `tests/test_save_reload.py` — same; no modifications needed

## Scope Boundaries

### In scope

- Define `AffinityState(name: str, tier: int, progress: int)` as a `BaseModel` in `sidequest/game/character.py`
  - `tier`: int, default 0, range 0–3 (0 = Unawakened, 1 = Apprentice, 2 = Adept, 3 = Master)
  - `progress`: int, default 0, represents actions accumulated toward the next tier threshold
- Define `ProgressionState(affinities: list[AffinityState], milestones: list[str], milestone_count: int)` as a `BaseModel` in `sidequest/game/character.py`
  - `affinities`: list of `AffinityState`, default empty list
  - `milestones`: list of milestone label strings (e.g. `"survival:Silvermine rescue"`), default empty list
  - `milestone_count`: int, default 0, tracks cumulative milestones toward next level-up
- Add `progression: ProgressionState = Field(default_factory=ProgressionState)` to `Character`
- Write tests (TDD: RED then GREEN) in a new file `tests/test_progression_models.py` covering all ACs below
- Confirm `Character.model_dump_json()` / `Character.model_validate_json()` round-trips preserve `progression` fully

### Out of scope

- Threshold logic, tier advancement, or any mutation of `AffinityState.tier` or `progress` (that is `progression.py`, story 24-3+)
- Genre pack schema for `ProgressionConfig` / `AffinityDefinition` (story 24-2)
- `apply_patch()` progression branch (story 24-3)
- Session-end ceremony (story 24-6)
- Item evolution models or `WealthTier` (stories 24-7 and 24-8)
- Any changes to existing tests

## AC Context

### AC1: AffinityState model exists with correct fields and defaults

**What:** `AffinityState` is a `BaseModel` in `sidequest/game/character.py` with `name: str`, `tier: int = 0`, and `progress: int = 0`.

**Testable detail:**
- `AffinityState(name="Shadow")` succeeds; `tier == 0`, `progress == 0`
- `AffinityState(name="Iron", tier=2, progress=5)` succeeds; fields match
- `AffinityState(name="Shadow").model_dump()` returns `{"name": "Shadow", "tier": 0, "progress": 0}`
- `AffinityState` without `name` raises `ValidationError` (name is required, no default)

**Edge cases:**
- `tier` and `progress` accept 0 as a valid value (not falsy-filtered)
- No constraint on `name` content — genre packs will define valid affinity names; the model does not validate against an enum here

### AC2: ProgressionState model exists with correct fields and defaults

**What:** `ProgressionState` is a `BaseModel` with `affinities: list[AffinityState] = []`, `milestones: list[str] = []`, and `milestone_count: int = 0`.

**Testable detail:**
- `ProgressionState()` succeeds; all three fields are at their defaults
- `ProgressionState(affinities=[AffinityState(name="Wild", tier=1, progress=3)], milestones=["survival:first kill"], milestone_count=1)` succeeds; fields match
- `ProgressionState().model_dump()` returns `{"affinities": [], "milestones": [], "milestone_count": 0}`

**Edge cases:**
- `milestones` is a list of raw strings (no validation of format); the `"category:label"` convention is enforced by the agents that write it, not by the model
- `milestone_count` may diverge from `len(milestones)` — it is a cumulative counter that resets on level-up, while `milestones` is a full history; the model does not enforce equality

### AC3: Character.progression field is present with a safe default

**What:** `Character` has a `progression: ProgressionState` field that defaults to an empty `ProgressionState` without requiring it at construction time.

**Testable detail:**
- `Character(name="Elara")` succeeds; `char.progression == ProgressionState()`
- `Character(name="Kael", progression=ProgressionState(affinities=[AffinityState(name="Iron", tier=1, progress=4)]))` succeeds; `char.progression.affinities[0].name == "Iron"`
- `char.progression` is a `ProgressionState` instance (not `None`, not a `dict`)
- All existing `Character(name=...)` call sites continue to work without any modification

**Edge cases:**
- Two separately constructed `Character(name="X")` objects each get their own independent `ProgressionState` instance (default_factory, not a shared mutable default)

### AC4: ProgressionState serializes and deserializes correctly

**What:** Full JSON round-trip through `model_dump_json()` / `model_validate_json()` preserves all progression data.

**Testable detail:**
- Build a `Character` with a populated `progression` (multiple affinities at non-zero tiers, several milestones, non-zero `milestone_count`)
- `Character.model_validate_json(char.model_dump_json()) == char`
- The serialized JSON contains a `"progression"` key whose value is a dict with `"affinities"`, `"milestones"`, and `"milestone_count"`
- Each affinity in the serialized JSON has `"name"`, `"tier"`, and `"progress"` keys

**Edge cases:**
- A `Character` with default (empty) `ProgressionState` round-trips to an identical empty state — `progression` key is present in JSON, not absent
- Old save files that predate this field (no `"progression"` key in the JSON) load successfully because Pydantic fills the default — `model_validate_json('{"name": "Elara", "char_class": "Fighter"}')` succeeds and yields `progression == ProgressionState()`

### AC5: GameState save/load preserves progression data end-to-end

**What:** A `GameState` containing a `Character` with non-default `progression` survives `save()` / `load()`.

**Testable detail:**
- Build a `GameState` with one `Character` that has two populated affinities and one milestone
- `state.save(path)` followed by `GameState.load(path)` produces a state where `restored.characters[0].progression.affinities[0].tier` matches the original
- `restored.characters[0].progression.milestones` matches the original list
- `restored.characters[0].progression.milestone_count` matches the original int

**Edge cases:**
- `GameState` with characters that have default (empty) `ProgressionState` round-trips without errors — the existing `test_save_reload.py` tests continue to pass without modification

## Assumptions

- `AffinityState` and `ProgressionState` are defined in `character.py` alongside `Character`, not in a separate `progression.py` module. The `progression.py` module (game logic) will import from `character.py`; placing the models there avoids a circular import chain when that module is created in 24-3.
- `tier` range (0–3) is documented in the model docstring as a convention, not enforced by a `Field(ge=0, le=3)` constraint. The progression logic in 24-3+ will enforce bounds when mutating. The model stays simple.
- `progress` is a raw counter (int). Threshold values live in the genre pack's `AffinityDefinition.tier_thresholds` (story 24-2). The model holds the count; the genre pack holds the meaning.
- `milestones` stores full history as a list of strings. `milestone_count` is the running counter that resets on level-up. Both fields are needed: history for session-end ceremony context (24-6), count for level-up gating (24-4).
- Existing tests (`test_unified_character.py`, `test_save_reload.py`) must pass without modification. The `Field(default_factory=ProgressionState)` default ensures backward compatibility with all existing `Character(name=...)` construction patterns.
