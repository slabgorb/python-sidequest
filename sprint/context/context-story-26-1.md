---
parent: context-epic-26.md
workflow: tdd
---

# Story 26-1: Axis definition data model and loader

## Business Context

This is the foundation story for the entire Genre Alignment Axes epic. All subsequent stories (26-2 through 26-6) depend on the data model and loader infrastructure built here. Without this story, operators cannot define tone axes in genre packs, load them at session start, or compose them into prompts.

The key insight: axis definitions are *genre pack content* (like lore, rules, prompts). They live in `axes.yaml` files, get loaded by `GenrePackLoader`, and surface as a new `axes` field on the `GenrePack` model. This story establishes the contract that downstream stories will depend on.

Why it matters: Every tone experience the system will eventually deliver (comedic vs serious, grimdark vs hopeful) begins here. If the data model is incomplete, validation is missing, or loader discovery is broken, all downstream stories fail. Getting this foundation right is worth the 3 points.

## Technical Guardrails

### Key Files

- **`sidequest/genre/models.py`** — Add `AxisDefinition`, `AxisModifier`, and `AxisPreset` Pydantic models here. Add `axes` field to the existing `GenrePack` model (currently at L423-439).
- **`sidequest/genre/loader.py`** — Extend the `_FILE_MAP` dict (L26-39) to include an entry for `axes.yaml`. Update `GenrePackLoader.load()` logic to process axes following the existing pattern for optional files.

### Pydantic Model Patterns from Existing Code

Study the existing models in `models.py` for patterns:

- **`TropeDefinition`** (L26-42) shows the standard pattern: `BaseModel` with `model_config = ConfigDict(extra="allow")`, required string fields, float fields with `Field(ge=0.0, le=1.0)` for bounds, enums, lists. Uses `model_post_init()` to auto-generate `id` via UUID if empty (L39-41).
- **`PromptExtensions`** (L109-117) shows a simple config model with agent-specific string fields.
- **`NpcArchetype`** (L119-143) shows a richer model with `model_post_init()` for id generation, validation methods like `validate_stat_ranges()` (L139-142), and instantiation methods. **Do not follow this complexity for axes.** Keep axis models minimal.
- **List fields** use the pattern `field: list[SomeModel] = []` with default empty list (see `TropeDefinition.triggers` at L33, `Faction` list in `Lore` at L57).
- **Dict fields** use `dict[str, SomeType]` (see `RulesConfig.custom_rules` at L78, `RuleTierConfig` structures, and `PromptExtensions.rule_tiers` at L116).

### Loader Pattern from `_FILE_MAP`

The `_FILE_MAP` tuple structure at L26-39:
```python
_FILE_MAP: dict[str, tuple] = {
    "filename.yaml": (ModelClass, "genre_pack_field", is_required, is_list, ItemClass),
    # Examples:
    "pack.yaml": (PackMeta, "meta", True, False, None),
    "archetypes.yaml": (None, "archetypes", False, True, NpcArchetype),
}
```

- `ModelClass`: The Pydantic class to deserialize. `None` if `is_list=True` (use `ItemClass` instead).
- `"genre_pack_field"`: Name of the field on `GenrePack` to populate.
- `is_required`: If `True`, file must exist (L70-74). If `False`, optional — loader skips missing file gracefully.
- `is_list`: If `True`, YAML contains a list; deserialize each item via `ItemClass.model_validate()` (L100-106). If `False`, YAML is a dict; deserialize via `ModelClass.model_validate()` (L108-111).
- `ItemClass`: Used only when `is_list=True` — the model to instantiate for each list item.

### Constraints & Validation

1. **Backward compatibility (NFR-5):** `axes.yaml` must be *optional*. Genre packs without it load unchanged. Set `is_required=False` in `_FILE_MAP`.

2. **Modifier key validation:** After loading, validate that modifier keys (e.g., `"high"`, `"low"`) match the pole names in their corresponding axis definition. Example: if `gravity` definition has `poles: ["high", "low"]`, then the `gravity` modifiers dict must have exactly keys `"high"` and `"low"` — no extra keys, no missing poles. Add a `@model_validator(mode="after")` to `AxisModifier` or to the axis container model.

3. **Preset validation:** After loading, validate that preset `values` dicts reference only axis ids that exist in `definitions`. Example: if preset has `{"comedy": 0.1, "nonexistent": 0.5}` but `nonexistent` is not a defined axis id, raise `ValidationError`. Add a `@model_validator(mode="after")` to the axis container.

4. **No duplication of axis ids:** Each axis in `definitions` must have a unique `id`. Validate this at container level.

### Data Structure Design

Base your structure on the example in `prd-genre-alignment-axes.md` lines 70-122. You need:

1. **`AxisDefinition`** model:
   - `id: str` — unique identifier (e.g., `"gravity"`, `"comedy"`)
   - `name: str` — display name (e.g., `"High / Low"`)
   - `description: str` — explanation of what this axis controls
   - `poles: list[str]` — exactly 2 strings, the two ends of the spectrum (e.g., `["high", "low"]`)
   - `default: float` — initial value (0.0–1.0), where 0.0 = first pole, 1.0 = second pole
   - `genre_specific: bool` — whether this axis is unique to this genre pack or shared across packs

2. **`AxisModifier`** model:
   - A dict-like structure mapping axis id → {pole_name → modifier_text}
   - Can be modeled as `dict[str, dict[str, str]]` or a separate Pydantic model wrapping that dict.
   - Recommendation: keep it simple. YAML structure is `modifiers: { gravity: { high: "...", low: "..." }, comedy: { ... } }`. Model this as a dict field in a container.

3. **`AxisPreset`** model:
   - `name: str` — preset name (e.g., `"pratchett"`)
   - `description: str` — what this preset represents
   - `values: dict[str, float]` — maps axis id to float value (0.0–1.0)

4. **Container model (name TBD: could be `AxisConfig`, `AxisPack`, or similar)**:
   - `definitions: list[AxisDefinition] = []`
   - `modifiers: dict[str, dict[str, str]] = {}` — keyed by axis id, each value is {pole_name: text}
   - `presets: list[AxisPreset] = []`
   - Add `@model_validator(mode="after")` methods to validate:
     - Modifier keys match pole names
     - Preset axis ids exist in definitions
     - Axis ids are unique

5. **`GenrePack` field:**
   - Add `axes: YourContainerModel = YourContainerModel()` (or similar, with sensible default for backward compat)

### Loader Changes

1. Add entry to `_FILE_MAP` for `axes.yaml`:
   ```python
   "axes.yaml": (YourContainerModel, "axes", False, False, None),
   ```

2. The existing loader loop (L76-115) will handle the rest automatically. No new code needed — the pattern is already there.

3. **Note:** Do not validate modifier/preset consistency in the loader itself. Let Pydantic validators on the model handle it. The loader's job is to read YAML and deserialize; the model's job is to validate structure.

## Scope Boundaries

### In Scope

- Define `AxisDefinition`, `AxisModifier`, `AxisPreset` Pydantic models in `sidequest/genre/models.py`
- Create a container model to hold `definitions`, `modifiers`, and `presets`
- Add `axes` field to `GenrePack` model
- Extend `_FILE_MAP` in `loader.py` with `axes.yaml` entry
- Add Pydantic validators to enforce:
  - Modifier keys match axis definition pole names
  - Preset axis ids reference defined axes
  - Axis ids are unique within a pack
  - Default values are 0.0–1.0
  - Poles list has exactly 2 elements
- Write unit tests for model validation (TDD story)

### Out of Scope

- **GameState changes (26-2):** Do not add `axis_values` to `GameState` here. That's story 26-2.
- **Tone context composition (26-3):** Do not write `format_tone_context()` here. That's story 26-3.
- **Orchestrator wiring (26-4):** Do not inject `[TONE]` into agent prompts here. That's story 26-4.
- **Reference data (26-5):** Do not create `axes.yaml` for `low_fantasy` pack here. That's story 26-5.
- **`/tone` command (26-6):** Do not add CLI command here. That's story 26-6.
- **Audio coupling:** Axes do not affect `AudioConfig` or audio rendering. Leave audio unchanged.

## AC Context

Expand each acceptance criterion into testable detail:

### AC 1: Loader discovers and parses axes.yaml

**Given:** A genre pack directory contains a valid `axes.yaml` file with:
```yaml
definitions:
  - id: gravity
    name: "High / Low"
    description: "..."
    poles: ["high", "low"]
    default: 0.5
    genre_specific: true

modifiers:
  gravity:
    high: "..."
    low: "..."

presets:
  - name: pratchett
    description: "..."
    values: { gravity: 0.3 }
```

**When:** `GenrePackLoader.load(pack_name)` is called

**Then:**
- Loader returns a `GenrePack` with `axes` field populated
- `axes.definitions` contains the parsed `AxisDefinition` objects
- `axes.modifiers["gravity"]` maps `{"high": "...", "low": "..."}`
- `axes.presets` contains the parsed `AxisPreset` objects
- No parsing errors are raised

### AC 2: Backward compatibility — missing axes.yaml

**Given:** A genre pack directory exists without an `axes.yaml` file

**When:** `GenrePackLoader.load(pack_name)` is called

**Then:**
- Loader returns a valid `GenrePack` with `axes` field set to empty/default state (e.g., `axes.definitions = []`, `axes.modifiers = {}`, `axes.presets = []`)
- No `FileNotFoundError` is raised
- All other genre pack fields load normally

### AC 3: Validation — modifier keys must match definition pole names

**Given:** An `axes.yaml` with an axis definition `gravity: poles: ["high", "low"]` but modifiers with keys `gravity: {high: "...", wrong: "..."}`

**When:** `GenrePackLoader.load(pack_name)` is called

**Then:**
- A `ValidationError` is raised with clear message: "axis 'gravity' modifiers have keys {'high', 'wrong'}, but poles are ['high', 'low']"
- Load fails; pack is not returned

### AC 4: Validation — preset axis ids must exist

**Given:** An `axes.yaml` with preset `pratchett: values: {gravity: 0.3, nonexistent: 0.5}` but only `gravity` is defined

**When:** `GenrePackLoader.load(pack_name)` is called

**Then:**
- A `ValidationError` is raised with clear message: "preset 'pratchett' references undefined axis 'nonexistent'"
- Load fails; pack is not returned

### AC 5: Validation — axis ids are unique

**Given:** An `axes.yaml` with two definitions having the same `id: gravity`

**When:** `GenrePackLoader.load(pack_name)` is called

**Then:**
- A `ValidationError` is raised: "duplicate axis id 'gravity'"
- Load fails; pack is not returned

### AC 6: Float bounds — default and preset values are 0.0–1.0

**Given:** An `axes.yaml` with `default: 1.5` or a preset `values: {gravity: -0.1}`

**When:** `GenrePackLoader.load(pack_name)` is called

**Then:**
- Pydantic validation fails with bounds error
- ValidationError raised; pack load fails

### AC 7: Poles constraint — exactly 2 poles

**Given:** An `axes.yaml` with `poles: ["only_one"]` or `poles: ["a", "b", "c"]`

**When:** `GenrePackLoader.load(pack_name)` is called

**Then:**
- ValidationError raised: "poles must contain exactly 2 strings, got {1 or 3}"
- Pack load fails
