---
parent: context-epic-24.md
workflow: tdd
---

# Story 24-7: Item evolution — named items, power_level growth, narrative weight escalation

## Business Context

Items in SideQuest are currently static after they enter a character's inventory. A sword earned in session one is identical in the state model to the same sword in session ten, regardless of what it has survived. Real RPG investment comes from gear that accumulates meaning — the sword that killed the bandit king, renamed by the player and remembered by the narrator, now carrying a +1 to power with a lore entry confirming its history.

This story closes that gap by wiring `Item.narrative_weight` (already on the model but never written by game logic) into an evolution engine. When `narrative_weight` crosses a genre-configurable threshold, the item earns a name; when it crosses a higher threshold, it gains a `power_level` bump and a `lore` entry written by the narrator. The pattern is identical in spirit to the coal-to-diamond `promote_unstructured()` already in production: raw strings become structured `Item` objects when they gain narrative significance. This story extends that pattern into a second dimension — structured items continue to evolve as the game proceeds.

The work lands inside the existing `apply_patch()` pathway via a new `item_evolve` patch key (already designed in the epic architecture doc), so no new agent communication surface is required. Genre packs gain two new numeric fields (`naming_threshold`, `power_up_threshold`) under a `progression.item_evolution` block that controls when transitions fire.

This story depends on 24-3 (patch integration) because the `item_evolve` patch key must be dispatched by the same `apply_patch()` branch that handles `inventory_promote` and `character_updates`. The `ProgressionConfig` schema introduced in 24-2 is the natural home for the thresholds; if 24-2 is not yet merged, the `ProgressionConfig` may need a minimal stub or the thresholds can live on `InventoryConfig` temporarily — the implementer should check which epic stories have shipped before starting.

## Technical Guardrails

### Key files to modify

| File | Role |
|------|------|
| `sidequest/game/item.py` | No model changes needed; `power_level`, `narrative_weight`, `lore`, and `name` are already present. May add an `evolved_name: str \| None` field if a distinction between original name and earned name is required. |
| `sidequest/game/state.py` | Add `item_evolve` branch in `apply_patch()` dispatching to new evolution logic; handle the `narrative_weight` increment key on inventory items. |
| `sidequest/game/progression.py` | Add `evolve_items(char, genre_pack) -> list[EvolveEvent]` — evaluates `narrative_weight` against thresholds and mutates items in place. This is the new module introduced by the epic; confirm it exists before adding functions. |
| `sidequest/genre/models.py` | Add `ItemEvolutionConfig` (or extend `ProgressionConfig`) with `naming_threshold: float` and `power_up_threshold: float`; hook it into `ProgressionConfig` and thus `GenrePack`. |
| `genre_packs/low_fantasy/pack.yaml` | Add `item_evolution:` block under `progression:` with concrete threshold values appropriate to low-fantasy pacing. |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/game/item.py:101-114` | `promote_unstructured()` is the exact pattern to extend — understand its mutation model before writing evolution logic. |
| `sidequest/game/state.py:277-347` | Existing `inventory_promote` and `character_updates` patch handling shows how per-character inventory mutations are dispatched. `item_evolve` must follow the same character-lookup pattern. |
| `sidequest/game/state.py:175-230` | Full `apply_patch()` to understand the existing branch structure before adding a new key. |
| `sprint/context/context-epic-24.md` | Component map and patch key names (`item_evolve: [{name, power_level_delta, lore_entry, new_name}]`) are the authoritative spec for the patch schema. |

### Patterns to preserve

- **`Item.id` stability** — when an item is renamed ("Iron Sword" → "Old Reliable"), the `id` must not change. Downstream systems (patch targeting, session save/load) reference items by `id`. The `name` field is what updates; the existing `Item` object is mutated in place, not replaced.
- **`apply_patch()` character lookup pattern** — inventory mutations in `apply_patch()` consistently look up `self.characters[0]` for top-level keys or iterate `char_by_name` for `character_updates`. `item_evolve` should support both per-character and global (first character) variants to match the established convention.
- **Genre pack extra-allow permissiveness** — all models use `ConfigDict(extra="allow")`. New config fields for item evolution must follow the same pattern; do not add strict validation that would break genre packs that omit the block.
- **`lore_established` list in `GameState`** — when an item earns a lore entry, the same string should also be appended to `GameState.lore_established` (the narrator reads this list for world-state context). The `apply_patch()` `lore_established` branch already handles deduplication.

### What NOT to touch

- `Inventory.promote_unstructured()` — this handles unstructured-to-structured promotion, which is a separate lifecycle step. Item evolution operates on items already in `Inventory.items`, not on `unstructured` strings.
- `Item` field validators — `_auto_generate_id` runs on construction. Do not add validators that fire on every field assignment; Pydantic v2 validators on `BaseModel` with `validate_assignment=True` can cause unexpected recursion.
- `ItemRarity` enum — rarity is not part of the evolution mechanic in this story. Do not conflate `power_level` growth with rarity tier advancement; those are separate concerns and rarity changes are out of scope.
- Agent prompt files — item evolution is a state mutation, not a prompt change. The narrator learns about it through the updated `Item` fields injected into context, not through prompt modifications.

## Scope Boundaries

**In scope:**
- `ItemEvolutionConfig` model in `genre/models.py` with `naming_threshold: float` (default 0.5) and `power_up_threshold: float` (default 0.8); attach to `ProgressionConfig`
- `evolve_items(char, genre_pack) -> list[EvolveEvent]` in `game/progression.py` that:
  - Iterates `char.inventory.items`
  - For items where `narrative_weight >= naming_threshold` and `item.lore == ""` (i.e., not yet evolved): triggers naming phase — sets `item.lore` to a placeholder/generated entry, adds `"named"` tag
  - For items where `narrative_weight >= power_up_threshold` and `"power_up"` not in `item.tags`: bumps `item.power_level` by 1 (capped at 10), adds `"power_up"` tag
  - Returns a list of `EvolveEvent` dataclass/model instances describing what changed (item id, old name, new name if renamed, power delta, lore entry) — callers use this list to generate narrator hooks
- `item_evolve` patch key in `apply_patch()` accepting `list[dict]` each with `{name_or_id, narrative_weight_delta?, new_name?, power_level_delta?, lore_entry?}` — agents can push evolution directly via patch without going through `evolve_items()`
- `narrative_weight` increment support in `apply_patch()` — agents should be able to bump `narrative_weight` on a named item without also triggering a full evolution check (the check is deferred to `evolve_items()` which is called by the orchestrator at appropriate points)
- Low-fantasy genre pack `item_evolution:` config block with threshold values
- Unit tests covering: threshold boundary conditions, `id` stability through rename, `power_level` cap at 10, `lore_established` sync, missing `item_evolution` config falling back to defaults

**Out of scope:**
- AI-generated item names — naming in this story uses a deterministic placeholder pattern (e.g., `"Proven {original_name}"`) or a name supplied directly in the patch. Narrator-generated creative names (calling Claude to invent "Old Reliable") are a future enhancement.
- Rarity tier advancement — `ItemRarity` promotion is a separate concern and not part of this story.
- Evolution of items in `Inventory.unstructured` — those are not `Item` objects yet; promote them first with `promote_unstructured()`.
- Session-end ceremony integration — `generate_journey_summary()` (story 24-6) may reference evolved items, but that wiring is 24-6's responsibility.
- Discord/UI display of evolution events — evolution is a state change; surfacing it visually belongs to the narrator's next response, not to a dedicated UI event in this story.
- Multi-character item evolution — `evolve_items()` operates on a single character; multi-character dispatch is the orchestrator's concern.

## AC Context

### AC1: `ItemEvolutionConfig` model exists and is loaded from genre pack YAML

**What:** A new Pydantic model carries the evolution thresholds and is attached to `ProgressionConfig`; the low-fantasy pack defines concrete values.

**Testable detail:**
- `ItemEvolutionConfig` has `naming_threshold: float = 0.5` and `power_up_threshold: float = 0.8`; both must be in `[0.0, 1.0]`
- `ProgressionConfig.item_evolution: ItemEvolutionConfig = ItemEvolutionConfig()` — defaults to safe values when omitted from YAML
- Loading `genre_packs/low_fantasy/pack.yaml` via `GenrePackLoader` produces a `GenrePack` where `pack.progression.item_evolution.naming_threshold` equals the value defined in the YAML
- A genre pack YAML that omits `item_evolution:` entirely still loads without error, using defaults

**Edge cases:**
- `naming_threshold > power_up_threshold` — should raise `ValueError` at model validation time; the naming phase must always precede the power-up phase
- Threshold of `0.0` means every item immediately qualifies — valid config, do not guard against it

### AC2: `evolve_items()` fires naming phase at `naming_threshold`

**What:** When an item's `narrative_weight` meets or exceeds `naming_threshold` and has not yet been named (no `"named"` tag), the function marks it evolved.

**Testable detail:**
- Item with `narrative_weight=0.49`, `naming_threshold=0.5` — no evolution fires
- Item with `narrative_weight=0.5`, `naming_threshold=0.5` — naming phase fires: `"named"` tag added, `lore` is non-empty string
- Item already tagged `"named"` — naming phase does not fire again even if `narrative_weight` is above threshold
- `EvolveEvent` returned includes `item_id`, `phase="naming"`, and the lore string written
- `item.id` is unchanged before and after the call
- `item.name` is unchanged if no `new_name` was supplied in the event (naming phase does not rename the item unless explicitly instructed)

**Edge cases:**
- Item with `lore` already non-empty but no `"named"` tag (manually set lore) — treat `"named"` tag as the canonical gate, not lore emptiness, to avoid re-firing

### AC3: `evolve_items()` fires power-up phase at `power_up_threshold`

**What:** When an item meets or exceeds `power_up_threshold` and has not yet received a power-up (no `"power_up"` tag), `power_level` increments by 1.

**Testable detail:**
- Item with `narrative_weight=0.79`, `power_up_threshold=0.8` — no power-up fires
- Item with `narrative_weight=0.8` — `power_level` increments by 1, `"power_up"` tag added, `EvolveEvent` returned with `phase="power_up"` and `power_delta=1`
- Item at `power_level=10` — power-up does not push beyond 10; `EvolveEvent` still returned with `power_delta=0` to signal the attempt was made
- Item tagged `"power_up"` — power-up does not fire again regardless of `narrative_weight`
- Both naming and power-up phases can fire in the same `evolve_items()` call if both thresholds are crossed simultaneously; the returned list contains two `EvolveEvent` entries

**Edge cases:**
- Item that enters with `narrative_weight=0.9` and neither tag — both naming and power-up phases fire in order (naming first, then power-up)

### AC4: `apply_patch()` handles `item_evolve` and `narrative_weight` increments

**What:** Agents can push item evolution via the state patch; both direct evolution patches and `narrative_weight` delta patches are dispatched correctly.

**Testable detail:**
- Patch `{"item_evolve": [{"name": "Iron Sword", "new_name": "Old Reliable", "power_level_delta": 1, "lore_entry": "Carried through the Silvermine."}]}` — item with `name=="Iron Sword"` is found by name, `name` updated to `"Old Reliable"`, `power_level` incremented by 1 (capped at 10), `lore` set to the provided string, `"named"` and `"power_up"` tags added
- Patch `{"item_evolve": [{"name": "Iron Sword", "narrative_weight_delta": 0.3}]}` — `narrative_weight` incremented by 0.3 (clamped to `[0.0, 1.0]`); `evolve_items()` is NOT automatically called — threshold check is deferred
- Item not found by name — patch entry is silently skipped (same convention as `inventory_remove` for unknown items)
- Lore entry from `item_evolve` patch is also appended to `GameState.lore_established` (deduplication via existing branch)
- `apply_patch()` emits `CharacterStatsChanged` when `power_level` changes (same reactive pattern as HP changes)

**Edge cases:**
- `power_level_delta` that would push `power_level` above 10 — clamp to 10, do not raise
- `narrative_weight_delta` that would push `narrative_weight` above 1.0 — clamp to 1.0

### AC5: `item.id` is stable through all evolution mutations

**What:** Rename, power-up, and lore assignment never replace the `Item` object — they mutate fields on the existing instance.

**Testable detail:**
- Capture `item.id` before calling `evolve_items()` or applying an `item_evolve` patch; assert it equals `item.id` after
- The item is still findable via `inventory.find_by_name(new_name)` after rename (name updated)
- The item is no longer findable via `inventory.find_by_name(old_name)` after rename (name replaced, not aliased)
- `inventory.remove_item(item.id)` still works after rename

**Edge cases:**
- Two items with the same original name — `item_evolve` patch targeting by name matches the first occurrence (same convention as `remove_item`)
