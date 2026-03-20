---
parent: context-epic-24.md
workflow: tdd
---

# Story 24-2: Genre pack progression schema — Pydantic models and low_fantasy definitions

## Business Context

The character progression system (epic 24) requires genre packs to declare what affinities exist, what triggers growth in each affinity, how many milestones constitute a level, and how wealth is described in narration. Without this schema, the runtime logic in story 24-3 (patch integration), 24-5 (affinity tracking), 24-4 (milestone leveling), and 24-8 (wealth descriptors) has no data to act on. Every downstream story in the epic depends on this story having shipped.

This story adds `ProgressionConfig` and its supporting models to `genre/models.py`, attaches it to `GenrePack`, and populates `genre_packs/low_fantasy/pack.yaml` with the concrete low_fantasy progression definitions. The loader requires no structural changes — it loads `pack.yaml` into the `meta` field via `PackMeta`, so the `progression` key inside `pack.yaml` will be carried through `GenrePack`'s `extra="allow"` behaviour unless the field is explicitly declared. The field must be explicitly declared on `GenrePack` so that it is validated and typed, not silently stored as an untyped extra.

This story also establishes the progression schema contract that future genre packs must honour. Any pack that ships a `progression:` block in its `pack.yaml` must conform to the `ProgressionConfig` model validated here.

**Depends on:** 24-1 (needs `ProgressionState` model to exist in `character.py`, though this story does not import it directly — the models here are the genre-pack side of the contract, not the character-state side).

## Technical Guardrails

### Key files to modify

| File | Change |
|------|--------|
| `sidequest/genre/models.py` | Add `AffinityDefinition`, `WealthTier`, `ProgressionConfig` models; add `progression: ProgressionConfig \| None = None` field to `GenrePack` |
| `genre_packs/low_fantasy/pack.yaml` | Add `progression:` block with 8 affinities, 6 milestone categories, leveling config, and wealth tiers |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/genre/loader.py` | Understand how `pack.yaml` is loaded via `_FILE_MAP` — confirms `progression` must be declared on `GenrePack`, not handled by a separate YAML file |
| `sidequest/game/character.py` | Understand `AffinityState` and `ProgressionState` added in 24-1 — the `AffinityDefinition.name` values here must match what the character-state side expects |
| `sidequest/game/progression.py` | Once 24-3 ships, progression logic reads `ProgressionConfig` from the genre pack — ensure field names align |

### Patterns to preserve

- **`model_config = ConfigDict(extra="allow")`** — all existing models in `models.py` use this. New models must too, for forward-compat with future pack extensions.
- **Optional fields with sensible defaults** — follow the pattern of existing models (`RulesConfig`, `AudioConfig`, etc.): required fields are typed without defaults, optional fields use `= []`, `= {}`, or `= None`.
- **`GenrePack` optional fields** — the `progression` field must be `ProgressionConfig | None = None` so that genre packs without a progression block still load. Do not make it required.
- **`_FILE_MAP` in `loader.py`** — the loader maps YAML filenames to model classes. The `progression` data lives inside `pack.yaml` (not a separate file), so no change to `_FILE_MAP` is needed. `GenrePack.model_validate(pack_data)` will pick up `progression` from the deserialized `pack.yaml` dict because `PackMeta` is the model for `meta` field, and the full `pack.yaml` dict is passed as `pack_data["meta"]`. Wait — re-read the loader: `pack.yaml` maps to `(PackMeta, "meta", True, False, None)`, meaning only the `meta` field is populated from `pack.yaml`, and `progression` would not be present in `pack_data` at all.

  **Correct approach:** The `progression:` block needs its own file, `progression.yaml`, OR the loader's handling of `pack.yaml` must be extended to also extract `progression`. The established pattern for single-object optional fields (like `inventory.yaml` → `InventoryConfig`) is a dedicated YAML file. Add `progression.yaml` as an optional file in `_FILE_MAP` mapping to `(ProgressionConfig, "progression", False, False, None)`, and write `genre_packs/low_fantasy/progression.yaml` rather than embedding `progression:` in `pack.yaml`.

  This matches the established pattern and requires a one-line addition to `_FILE_MAP` and a new import — no restructuring of the loader logic.

- **`loader.py` import list** — add `ProgressionConfig` to the imports from `sidequest.genre.models`.

### What NOT to touch

- `sidequest/game/character.py` — `AffinityState` and `ProgressionState` are 24-1's territory.
- `sidequest/game/progression.py` — the runtime logic module is 24-3 through 24-8's territory.
- `sidequest/game/state.py` — patch integration is 24-3's territory.
- Existing fields on `GenrePack` — do not rename, reorder, or remove any existing field.
- The four required YAML files (`pack.yaml`, `lore.yaml`, `rules.yaml`, `prompts.yaml`) — none of these need changes for this story.

## Scope Boundaries

**In scope:**

- New Pydantic models in `sidequest/genre/models.py`:
  - `AffinityDefinition` — `name: str`, `description: str`, `triggers: list[str]`, `tier_thresholds: list[int]` (length 3: thresholds for tiers 1, 2, 3)
  - `WealthTier` — `max_gold: int | None` (None = uncapped top tier), `label: str`
  - `ProgressionConfig` — `affinities: list[AffinityDefinition]`, `milestone_categories: list[str]`, `milestones_per_level: int = 3`, `max_level: int = 10`, `level_bonuses: dict[str, Any] = {}`, `wealth_tiers: list[WealthTier] = []`
- Add `progression: ProgressionConfig | None = None` to `GenrePack`
- Add `ProgressionConfig` to `loader.py`'s `_FILE_MAP` as an optional entry for `progression.yaml`
- Add `ProgressionConfig` to the import list in `loader.py`
- New file `genre_packs/low_fantasy/progression.yaml` with:
  - 8 affinities: Iron, Shadow, Lore, Wild, Faith, Silver Tongue, Craft, Vigil
  - Each affinity: name, description, 3–5 trigger phrases, `tier_thresholds: [5, 12, 25]`
  - 6 milestone categories: `survival`, `discovery`, `connection`, `sacrifice`, `triumph`, `revelation`
  - `milestones_per_level: 3`, `max_level: 10`
  - Wealth tiers: destitute (0), poor (10), modest (50), comfortable (200), wealthy (1000), rich (5000), noble (null)
- Tests covering: model construction, validation errors for bad data, `GenrePackLoader.load("low_fantasy")` populates `pack.progression` with typed data, affinity tier_thresholds must be exactly 3 elements

**Out of scope:**

- Runtime progression logic (24-3 through 24-8)
- `apply_patch()` changes
- `ProgressionState` / `AffinityState` on `Character` (24-1)
- `game/progression.py` module
- Session-end ceremony
- Any other genre packs beyond low_fantasy
- `level_bonuses` being deeply validated — it is a free-form dict in this story; semantic validation is deferred to the progression logic stories

## AC Context

### AC1: Pydantic models defined and importable

**What:** `AffinityDefinition`, `WealthTier`, `ProgressionConfig` exist in `sidequest/genre/models.py` and are importable.

**Testable detail:**
- `from sidequest.genre.models import AffinityDefinition, WealthTier, ProgressionConfig` succeeds
- `AffinityDefinition(name="Iron", description="...", triggers=["strikes", "blocks"], tier_thresholds=[5, 12, 25])` constructs without error
- `AffinityDefinition` with `tier_thresholds` of length != 3 raises `ValidationError` (add a `@model_validator` or `Field` constraint)
- `WealthTier(max_gold=None, label="noble")` constructs without error
- `ProgressionConfig(affinities=[], milestone_categories=[], milestones_per_level=3, max_level=10)` constructs with defaults populated
- All three models have `model_config = ConfigDict(extra="allow")`

**Edge cases:**
- `tier_thresholds=[5, 12]` (too short) must raise `ValidationError`
- `tier_thresholds=[5, 12, 25, 40]` (too long) must raise `ValidationError`
- `WealthTier(max_gold=0, label="destitute")` is valid (zero is a legitimate upper bound)

### AC2: `GenrePack` has `progression` field

**What:** `GenrePack.progression` is typed as `ProgressionConfig | None` and defaults to `None`.

**Testable detail:**
- Constructing `GenrePack` without a `progression` key does not raise an error; `pack.progression` is `None`
- Constructing `GenrePack` with `progression=ProgressionConfig(...)` stores the config and `pack.progression` is a `ProgressionConfig` instance
- The field appears in `GenrePack.model_fields`

### AC3: Loader handles `progression.yaml`

**What:** `GenrePackLoader` loads `progression.yaml` from a pack directory into `GenrePack.progression`.

**Testable detail:**
- `_FILE_MAP` contains an entry for `"progression.yaml"` mapping to `(ProgressionConfig, "progression", False, False, None)` — optional, single-object (not a list)
- A pack directory without `progression.yaml` loads successfully; `pack.progression is None`
- A pack directory with a malformed `progression.yaml` raises `ValueError` with a message containing `"progression.yaml"`
- `ProgressionConfig` is included in the import list at the top of `loader.py`

### AC4: low_fantasy progression data loads and validates

**What:** `GenrePackLoader().load("low_fantasy")` returns a pack where `pack.progression` is a fully populated `ProgressionConfig`.

**Testable detail:**
- `pack.progression` is not `None`
- `len(pack.progression.affinities) == 8`
- Affinity names (as a set) == `{"Iron", "Shadow", "Lore", "Wild", "Faith", "Silver Tongue", "Craft", "Vigil"}`
- Every affinity has `len(affinity.tier_thresholds) == 3`
- Every affinity has at least 2 trigger phrases
- `len(pack.progression.milestone_categories) == 6`
- `pack.progression.milestones_per_level == 3`
- `pack.progression.max_level == 10`
- `len(pack.progression.wealth_tiers) >= 5`
- The top wealth tier has `max_gold is None`
- Wealth tiers are ordered ascending by `max_gold` (with `None` last) — this is a data convention enforced by the YAML, not a model validator

**Edge cases:**
- The existing low_fantasy pack load (without `progression.yaml`) should have already been working; adding `progression.yaml` must not break any existing load test
- If `progression.yaml` is present but has an unknown top-level key, `extra="allow"` absorbs it silently
