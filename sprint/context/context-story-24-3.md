---
parent: context-epic-24.md
workflow: tdd
---

# Story 24-3: Patch integration — extend apply_patch for progression mutations

## Business Context

Characters in SideQuest are currently static after creation. The agent pipeline has no way to record skill growth or story achievements — AI agents can describe a rogue becoming deadlier in the shadows, but they cannot write that change into the character model. Story 24-3 closes that gap by wiring progression mutations into the existing `apply_patch()` pathway that all world-state updates already travel.

This story is the central switchboard of Epic 24. Every downstream story — milestone tracking (24-4), affinity narration (24-5), item evolution (24-7) — produces patches that flow through the branch added here. Getting the patch contract right, including incremental vs. absolute value handling and graceful failure on malformed input, is the work. Nothing visible to players ships in this story; the value is structural.

The Sunday 2026-03-22 game session depends on 24-4 and 24-5 which depend on this story shipping clean.

## Technical Guardrails

### Key files to modify

| File | Role |
|------|------|
| `sidequest/game/state.py` | Add `progression` branch to `apply_patch()`; emit `CharacterStatsChanged` on level-up |
| `sidequest/game/character.py` | Depends on 24-1 having added `AffinityState`, `ProgressionState`, and `Character.progression` — read 24-1's output before touching this file |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/game/state.py:175-363` | The full `apply_patch()` body — understand all existing branches before adding a new one |
| `sidequest/game/character.py` | Confirms the `ProgressionState` / `AffinityState` shape delivered by 24-1 |
| `tests/test_character_evolution.py` | Gold standard for how apply_patch tests are structured in this repo |
| `sprint/context/context-epic-24.md` | Authoritative patch key specification and data-flow diagrams |

### Patterns to preserve

- **Existing `apply_patch()` branch structure** — each top-level key is handled by a guarded `if key in patch:` block. The progression branch follows the same pattern; do not refactor the surrounding code.
- **`_emit()` for reactive UI** — `CharacterStatsChanged` is already emitted for HP changes. Emit it again after a level-up so the party-status panel refreshes. Use the same `self._emit(CharacterStatsChanged(self))` call site pattern.
- **Silent skip on unknown characters** — the `character_updates` branch skips characters not in `self.characters` without raising. Progression patches must do the same: if a character name in a progression patch does not match any character, skip it silently.
- **HP recalculation on level-up** — `character.py` already has `model_post_init` with `hp_by_class`. For a level-up, increment `char.level` and then recalculate `max_hp` using the same formula: `hp_by_class.get(char.char_class, 8) * char.level`. Set `char.hp = char.max_hp` (full heal on level-up, consistent with genre pack expectation of implicit restoration).
- **Incremental progress syntax** — affinity progress patches use `"+N"` string format (e.g., `"+1"`, `"+3"`) for incremental changes and bare integers for absolute assignment. Parse the string: if it starts with `+`, treat as delta; otherwise treat as absolute. Reject values that are neither a `+N` string nor a castable integer — log a warning and skip.
- **`lore_established` dedup pattern** — milestone appends follow the same dedup approach used for `lore_established`: only append if the string is not already present.

### What NOT to touch

- `apply_combat_patch()` — separate method for `CombatPatch` typed objects; unrelated.
- `sidequest/game/progression.py` — this new module (added in a later story) will call threshold-check helpers. Do NOT add threshold logic to `apply_patch()` itself; that belongs in `progression.py`. Story 24-3's job is raw mutation only.
- `sidequest/game/character.py` models — if `ProgressionState` or `AffinityState` need schema changes to support this story's patches, raise in review rather than changing the model here. 24-1 owns the model.
- The reactive message types in `sidequest/ui/messages.py` — use existing `CharacterStatsChanged`; do not add new message types in this story.

## Scope Boundaries

**In scope:**

- Add a `progression` key handler to `apply_patch()` that routes to three sub-handlers:
  - `progression.affinities` — per-affinity `progress` increments or absolute sets, keyed by affinity name (e.g., `{"Shadow": {"progress": "+1"}}`)
  - `progression.milestones_add` — list of milestone strings to append to `ProgressionState.milestones` (dedup, increment `milestone_count`)
  - `progression.level_up` — boolean flag; when `true`, increment `Character.level`, recalculate `max_hp` and `hp`, emit `CharacterStatsChanged`
- Handle the named-character routing: progression patches may be under a character name key (e.g., `{"progression": {"character": "Thorn", "affinities": {...}}}`) or applied to the first character as a simplification — confirm the exact shape from the epic context diagram and 24-1's model before committing
- Graceful failure: malformed progress values, missing affinity names, and unknown character names are silently skipped (log at DEBUG level if a logger is available; do not raise)
- Persistence: patched `ProgressionState` survives `save()` / `load()` round-trips automatically via Pydantic — no extra serialisation work needed, but a save/load test should confirm it

**Out of scope:**

- Threshold checking (does progress cross a tier boundary?) — that is `progression.check_affinity_thresholds()` in `sidequest/game/progression.py`, owned by 24-5
- Milestone level-up threshold checking — owned by 24-4
- Item evolution patches (`item_evolve` key) — owned by 24-7
- Wealth descriptor patches — owned by 24-8
- Narration events from tier-ups or level-ups — owned by 24-4 and 24-5
- Adding `ProgressionState` or `AffinityState` to the `Character` model — owned by 24-1
- Any UI changes to display progression data

## AC Context

### AC1: Affinity progress patches increment or set `AffinityState.progress`

**What:** `apply_patch({"progression": {"affinities": {"Shadow": {"progress": "+1"}}}})` finds the `Shadow` affinity on the target character and increments its `progress` field by 1.

**Testable detail:**
- `"+1"` increments by 1; `"+3"` increments by 3
- A bare integer (e.g., `5`) sets `progress` to 5 absolutely
- If the affinity name does not exist on `ProgressionState.affinities`, the patch is silently skipped — no `KeyError`
- Multiple affinity updates in one patch are each applied: `{"Shadow": {"progress": "+1"}, "Iron": {"progress": "+2"}}` updates both
- A malformed value (e.g., `"bad"`, `None`) is skipped without raising

**Edge cases:**
- Progress cannot go below 0 — clamp if a future absolute-set would produce a negative value
- If `ProgressionState` is not present on the character (pre-24-1 save data), skip the entire `progression` branch without raising

### AC2: Milestone patches append to `ProgressionState.milestones` and increment `milestone_count`

**What:** `apply_patch({"progression": {"milestones_add": ["Survived the bridge ambush"]}})` appends the string to the character's `milestones` list and increments `milestone_count` by 1.

**Testable detail:**
- `milestones_add` accepts a list of strings; each non-duplicate string is appended
- `milestone_count` reflects the total number of milestones ever added (not just the current session)
- Duplicate milestone strings are silently ignored (same dedup guard as `lore_established`)
- An empty `milestones_add: []` is a no-op

**Edge cases:**
- `milestones_add` with a non-list value (e.g., a bare string) should be skipped with a debug log, not raise
- `milestone_count` must stay consistent with `len(milestones)` after any patch sequence

### AC3: Level-up patch increments level and recalculates HP

**What:** `apply_patch({"progression": {"level_up": true}})` increments `Character.level` by 1, recalculates `max_hp` using `hp_by_class`, and sets `hp = max_hp`.

**Testable detail:**
- A Fighter at level 1 (HP 10) who receives `level_up: true` becomes level 2 with `max_hp = 20`, `hp = 20`
- A Wizard at level 2 (HP 12) who levels up becomes level 3 with `max_hp = 18`, `hp = 18`
- `CharacterStatsChanged` is emitted after the HP update (test via `on_message` callback capture)
- `level_up: false` is a no-op — no level increment, no emission
- Level-up respects the `hp_by_class` dict already present in `character.py`; the same formula used in `model_post_init` is the source of truth

**Edge cases:**
- A character class not in `hp_by_class` defaults to 8 HP per level (consistent with existing `model_post_init` behaviour)
- Multiple level-ups in a single patch (e.g., `level_up: 2` meaning "level up twice") are out of scope for this story — only boolean `true/false` is required

### AC4: Malformed and partial patches fail gracefully

**What:** No well-formed patch key can cause `apply_patch()` to raise an unhandled exception. Malformed progression data is skipped silently.

**Testable detail:**
- `{"progression": "not-a-dict"}` — skip the whole progression branch, no raise
- `{"progression": {"affinities": "not-a-dict"}}` — skip affinities sub-branch, no raise
- `{"progression": {"level_up": "yes"}}` — non-boolean value for `level_up` is treated as falsy (no level-up)
- `{"progression": {"milestones_add": "a-bare-string"}}` — non-list value skipped, no raise
- Unknown keys within `progression` (e.g., `{"progression": {"future_key": 1}}`) are ignored without error — forward compatibility

### AC5: Progression state persists across save/load

**What:** `ProgressionState` mutations applied via `apply_patch()` survive a `GameState.save()` / `GameState.load()` round-trip.

**Testable detail:**
- Apply an affinity progress patch, save to a temp file, load back — `AffinityState.progress` is unchanged
- Apply a milestone patch, save, load — `milestones` list and `milestone_count` are preserved
- Apply a level-up patch, save, load — `Character.level`, `max_hp`, and `hp` are all preserved
- Pydantic handles serialisation automatically; this AC confirms no field is accidentally `exclude=True` or otherwise lost in the model definition (a 24-1 concern surfaced here)

### AC6: Multi-character games route progression patches to the correct character

**What:** When `GameState.characters` contains multiple characters, a progression patch with a `character` key routes to the named character only; other characters are unaffected.

**Testable detail:**
- `{"progression": {"character": "Thorn", "affinities": {"Shadow": {"progress": "+1"}}}}` increments Shadow on Thorn only
- A second character in the same state has their progression unchanged
- An unknown character name in the `character` key is silently skipped
- If no `character` key is present in the patch, apply to the first character (same simplification used by the top-level `inventory_add` / `inventory_remove` keys)

## Assumptions

- **24-1 has shipped before work begins.** `ProgressionState` and `AffinityState` are already on `Character`. If 24-1 is not merged, this story cannot start.
- **Affinity names are case-sensitive strings.** `"Shadow"` and `"shadow"` are different. Agents are responsible for using the correct case from the genre pack definition.
- **`milestone_count` is a plain integer, not derived.** It is stored on `ProgressionState` and must be incremented by patch code; it is not recalculated from `len(milestones)` at read time.
- **Full HP on level-up.** The genre pack does not specify partial HP restoration on level-up; treating it as full restore is the simplest correct behaviour and consistent with the epic's "invisible mechanic" design goal.
- **No threshold checks here.** This story handles raw mutation. Threshold logic (does the new progress value cross a tier boundary?) is strictly owned by `sidequest/game/progression.py` added in 24-4 and 24-5.
