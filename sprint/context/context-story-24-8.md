---
parent: context-epic-24.md
workflow: trivial
---

# Story 24-8: Wealth descriptors — tier labels, genre-pack configurable thresholds

## Business Context

The AI narrator currently has direct access to the raw `Inventory.gold` integer value. Exposing a bare number breaks immersion: a medieval peasant doesn't know she has "201 gold pieces," she knows she's "doing well for herself." This story adds a lookup table that maps gold counts to evocative tier labels and exposes a single method the narrator can call to get a human-readable wealth descriptor. Raw gold values must never appear in narration after this story ships.

Genre packs have wildly different economic scales. A gritty survival pack where 20 gold is a fortune needs different labels than a high-fantasy pack where 500 gold is pocket change. The threshold table must therefore live in the genre pack schema (introduced in 24-2), not hardcoded in Python. The default `low_fantasy` pack supplies the reference tier definitions.

This is the simplest story in Epic 24 — it is a pure addition with no side effects on the rest of the progression system. No patch keys, no `ProgressionState`, no session-end wiring. Just a lookup table and a method.

## Technical Guardrails

### Key files to modify

| File | Role |
|------|------|
| `sidequest/genre/models.py` | Add `WealthTier` model and `wealth_tiers` field to `ProgressionConfig` (or directly to `GenrePack` if 24-2 has not yet landed `ProgressionConfig`) |
| `genre_packs/low_fantasy/pack.yaml` | Add `wealth_tiers` list under the `progression:` block |
| `sidequest/game/progression.py` | Add `wealth_descriptor(gold: int, genre_pack: GenrePack) -> str` function |
| `sidequest/game/character.py` | Add `wealth_descriptor(genre_pack: GenrePack) -> str` property or method that delegates to `progression.wealth_descriptor` |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/game/item.py` | `Inventory.gold` is the source value — `int`, defaults to `0` |
| `sidequest/game/character.py` | `Character.inventory: Inventory` is how gold is accessed from a character |
| `sidequest/genre/models.py` | Understand current `GenrePack` and `InventoryConfig` shape before adding `WealthTier` |
| `sprint/context/context-epic-24.md` | Architecture diagram showing where `WealthTier` fits in `ProgressionConfig` |

### Data model

`WealthTier` is a minimal Pydantic model:

```python
class WealthTier(BaseModel):
    model_config = ConfigDict(extra="allow")

    max_gold: int | None  # None means "no upper bound" (the top tier)
    label: str
```

Tiers are ordered ascending by `max_gold`. The lookup finds the first tier whose `max_gold` is `None` or `>= gold`. If `wealth_tiers` is empty or absent from the genre pack, fall back to a built-in default list so the function always returns a string.

### Default tier table (low_fantasy pack.yaml)

```yaml
progression:
  wealth_tiers:
    - max_gold: 20
      label: "Penniless"
    - max_gold: 75
      label: "Scraping by"
    - max_gold: 200
      label: "Comfortable"
    - max_gold: 500
      label: "Prosperous"
    - max_gold: null
      label: "Wealthy"
```

### Relationship to 24-2

Story 24-2 adds `ProgressionConfig` to `GenrePack` and populates `genre_packs/low_fantasy/pack.yaml` with the full `progression:` block. `WealthTier` should live inside `ProgressionConfig` as `wealth_tiers: list[WealthTier] = []`. If 24-2 has not yet merged when this story starts, add `ProgressionConfig` with only `wealth_tiers` and leave a clear comment that 24-1 and 24-2 will expand it.

### Patterns to preserve

- All existing `GenrePack` fields remain unchanged — `WealthTier` is purely additive.
- `Inventory.gold` is the single source of truth for the gold value. Do not cache the descriptor on `Character`.
- The function must accept `genre_pack: GenrePack`, not a bare list, so callers always pass full pack context.
- Do not import `progression.py` from `character.py` at module level if it would create a circular import — use a `TYPE_CHECKING` guard or accept the genre pack as a parameter passed in from the call site.

### What NOT to touch

- `GameState.apply_patch()` — this story adds no new patch keys.
- `Inventory` — gold is read, never written by this story.
- Agent prompts — the narrator already references the character context dict; this story only ensures the descriptor is available, not that it's wired into narration context (that wiring is part of 24-3 or the orchestrator integration).
- Any other `ProgressionState` or `AffinityState` fields — this story is self-contained.

## Scope Boundaries

**In scope:**
- `WealthTier` Pydantic model with `max_gold: int | None` and `label: str`
- `wealth_tiers: list[WealthTier]` field on `ProgressionConfig` (or directly on `GenrePack` if 24-2 is not yet merged)
- `wealth_descriptor(gold: int, genre_pack: GenrePack) -> str` function in `sidequest/game/progression.py`
- `Character.wealth_descriptor(genre_pack: GenrePack) -> str` convenience method that reads `self.inventory.gold`
- Default tier definitions in `genre_packs/low_fantasy/pack.yaml` under `progression.wealth_tiers`
- Built-in fallback tier list when `genre_pack.progression` is absent or `wealth_tiers` is empty
- Unit tests: correct label returned for boundary values at each tier edge; fallback fires when tiers list is empty

**Out of scope:**
- Wiring the descriptor into agent narration context (that is an orchestrator/agent concern, not a data model concern)
- Any UI or Discord display of the wealth label
- Patch keys or `apply_patch()` changes
- `ProgressionState`, `AffinityState`, milestone tracking — no progression state mutations
- Validating that gold never goes negative (handled elsewhere if at all)

## AC Context

### AC1: WealthTier model exists and loads from YAML

**What:** `WealthTier` is a Pydantic model on `GenrePack` (via `ProgressionConfig`) and the low_fantasy pack YAML defines five tiers.

**Testable detail:**
- `GenrePackLoader` loads `genre_packs/low_fantasy/` without error after `wealth_tiers` is added
- `genre_pack.progression.wealth_tiers` is a list of five `WealthTier` instances with the expected labels and thresholds
- `WealthTier(max_gold=None, label="Wealthy")` is valid (the open-ended top tier)

**Edge cases:**
- A genre pack with no `progression:` key at all — `GenrePack.progression` should be `None` or default to an empty `ProgressionConfig`; the loader must not raise

### AC2: `wealth_descriptor` returns the correct label

**What:** `progression.wealth_descriptor(gold, genre_pack)` returns the right label for each tier boundary.

**Testable detail:**
- `gold=0` → `"Penniless"`
- `gold=20` → `"Penniless"` (inclusive upper bound)
- `gold=21` → `"Scraping by"`
- `gold=75` → `"Scraping by"`
- `gold=76` → `"Comfortable"`
- `gold=200` → `"Comfortable"`
- `gold=201` → `"Prosperous"`
- `gold=500` → `"Prosperous"`
- `gold=501` → `"Wealthy"`
- `gold=999999` → `"Wealthy"` (no upper bound on top tier)

**Edge cases:**
- `gold < 0` — return the lowest tier label (do not crash)
- `wealth_tiers` list is empty — return a built-in fallback (e.g., `"Of modest means"` or a minimal hardcoded table)
- `genre_pack.progression` is `None` — fall back gracefully

### AC3: `Character.wealth_descriptor` delegates correctly

**What:** `character.wealth_descriptor(genre_pack)` returns the same result as `wealth_descriptor(character.inventory.gold, genre_pack)`.

**Testable detail:**
- Create a `Character` with `inventory.gold = 150`; call `character.wealth_descriptor(low_fantasy_pack)` → `"Comfortable"`
- Changing `character.inventory.gold` to `600` and calling again → `"Wealthy"` (no caching)

**Edge cases:**
- Character with default `Inventory()` (gold=0) → lowest tier label, not an error
