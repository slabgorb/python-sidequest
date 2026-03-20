---
parent: context-epic-24.md
workflow: tdd
---

# Story 24-4: Milestone tracking — AI adjudication, milestone detection, level-up flow

## Business Context

Characters in SideQuest currently never level up. `Character.level` is set at character creation and never mutates. For an AI DM that promises to pay attention to what players do, this is the most conspicuous gap in the experience — players take meaningful actions, survive harrowing escapes, forge alliances, and nothing about their character changes mechanically. The Sunday 2026-03-22 live session is the forcing function: players need to feel growth during play.

This story implements the milestone-driven half of the leveling system. It sits directly on the patch integration from 24-3 and provides the core loop that all future progression stories depend on: the AI recognises when something significant has happened, records a typed milestone event, and triggers a level-up when the genre pack's threshold is crossed. The AI narrates everything; no numbers appear on screen.

The system is invisible by design. A player who rescues prisoners from a mine sees their character described differently by the narrator in future scenes — not a level-up popup. The milestone is the narrative recognition; the level-up is the mechanical consequence. The AI adjudicates both.

## Technical Guardrails

### Key files to modify

| File | Role |
|------|------|
| `sidequest/game/progression.py` | New module — create this file; all milestone and level-up logic lives here |
| `sidequest/game/state.py` | Extend `apply_patch()` with `progression.milestones_add` and `progression.level_up` branches |
| `sidequest/agents/world_state.py` | Add milestone adjudication instructions and milestone category list to world state system prompt |
| `sidequest/orchestrator.py` | Inject progression context (milestone count, milestones_per_level) into agent context at runtime |

### Key files to read (not modify)

| File | Why |
|------|-----|
| `sidequest/game/character.py` | `Character.level`, `hp_by_class` dict — level-up HP recalculation reuses this; `ProgressionState.milestone_count` (added by 24-1) lives here |
| `sidequest/game/state.py:175-364` | `apply_patch()` in full — understand the existing patch branch pattern before adding new ones |
| `sidequest/genre/models.py` | `ProgressionConfig` (added by 24-2) — `milestones_per_level`, `max_level`, `milestone_categories` are the source of truth |
| `sidequest/agents/world_state.py` | `WORLD_STATE_SYSTEM_PROMPT` and `compose_prompt()` — milestone adjudication instructions go here |
| `sprint/context/context-epic-24.md` | Full data flow and component map for the epic |

### Patterns to preserve

- **`apply_patch()` branch pattern** — every new patch key follows the same guard-then-mutate pattern used by `hp_changes`, `quest_updates`, `character_updates`, etc. Add `progression` as a top-level key; handle sub-keys within it.
- **`hp_by_class` dict in `character.py`** — level-up HP calculation must use the same dict and formula already in `model_post_init`. Do not duplicate or reimplement; import and call from `progression.py`.
- **No numbers in narration** — milestone detection produces narrative descriptors (e.g., `"survival:Escaped the Irongate dungeon"`), not numerical values. Descriptor strings are stored in `ProgressionState.milestones`; the narrator receives them as context hooks, not as stats.
- **`compose_prompt()` signature** — `compose_prompt(base: str, genre_extension: str) -> str` must remain unchanged. Milestone category injection goes into the genre extension string assembled at init, not as a new parameter.
- **Reactive message emission** — `apply_patch()` calls `self._emit()` for changed subsystems. A level-up must emit `CharacterStatsChanged` since `hp` and `level` change.

### What NOT to touch

- `sidequest/game/character.py:model_post_init` — do not change the HP calculation logic there; `progression.py` will call the same dict directly.
- `sidequest/agents/narrator.py` — the narrator does not produce milestone patches; it only consumes milestone context in narration. No changes needed here for this story.
- Affinity tracking (`AffinityState`, `check_affinity_thresholds`) — that is story 24-5. This story is milestone + level-up only.
- Item evolution (`item_evolve` patch key) — story 24-7. Out of scope here.
- Session-end ceremony — story 24-6. `generate_journey_summary()` stub may be created but should not be wired.

## Scope Boundaries

**In scope:**

- Create `sidequest/game/progression.py` with:
  - `check_milestone_level_up(char: Character, genre_pack: GenrePack) -> bool` — returns `True` if `milestone_count >= milestones_per_level`; mutates `char.level`, recalculates HP, resets `milestone_count`; respects `max_level` cap
  - `record_milestone(char: Character, category: str, justification: str) -> None` — appends a `"category:justification"` string to `ProgressionState.milestones`, increments `milestone_count`
  - `narrative_descriptor_for_level(char: Character, genre_pack: GenrePack) -> str | None` — returns a genre-appropriate descriptor string for the new level, or `None` if no evolution text is defined for the level; used by narrator for invisible narration
- Extend `apply_patch()` in `state.py` to handle:
  - `patch["progression"]["milestones_add"]` — list of `"category:justification"` strings; calls `record_milestone` and then `check_milestone_level_up` for each character named in the patch (or all characters if no character is specified)
  - `patch["progression"]["level_up"]` — boolean; if `True`, directly triggers level-up for all characters (emergency override path, not the normal AI-driven path)
- Add milestone adjudication instructions to `WORLD_STATE_SYSTEM_PROMPT` in `world_state.py`:
  - Explain what a milestone is and what qualifies
  - Show the `milestones_add` patch format with a concrete example
  - List the milestone categories from the genre pack (injected via `compose_prompt` genre extension)
- Wire `check_milestone_level_up()` into the `apply_patch` progression branch so that every milestone append automatically checks whether a level-up is due
- Emit `CharacterStatsChanged` from `apply_patch()` when a level-up fires
- Tests (TDD) covering:
  - `record_milestone` appends correctly and increments count
  - `check_milestone_level_up` fires at threshold, not before; respects `max_level`
  - HP recalculates correctly on level-up using `hp_by_class`
  - `milestone_count` resets to 0 after level-up
  - `apply_patch` with `milestones_add` updates state and triggers level-up when due
  - Descriptor function returns genre-appropriate strings

**Out of scope:**

- Affinity tracking (story 24-5)
- Item evolution (story 24-7)
- Session-end ceremony (story 24-6)
- Narrator prompt changes for milestone narration — the narrator receives `ProgressionState` in context (from 24-3's context formatter) and uses it naturally; no extra prompt wiring is needed here
- Multi-character milestone routing — for now, `milestones_add` applies to the first/only character; multi-player milestone attribution is deferred

## AC Context

### AC1: `progression.py` — `record_milestone` records and increments

**What:** Calling `record_milestone(char, category, justification)` appends a formatted string to `char.progression.milestones` and increments `char.progression.milestone_count`.

**Testable detail:**
- After `record_milestone(char, "survival", "Escaped the Irongate dungeon")`, `char.progression.milestones[-1]` equals `"survival:Escaped the Irongate dungeon"`
- `char.progression.milestone_count` increments by exactly 1 per call
- Calling with an empty `justification` should still record the entry as `"survival:"` (no silent drop)
- `category` is validated against `genre_pack.progression.milestone_categories`; an unknown category raises `ValueError` with a message listing valid categories

**Edge cases:**
- `milestone_count` starts at 0; first call produces count 1
- Calling `record_milestone` when `char.level >= genre_pack.progression.max_level` should record the milestone but skip the level-up check (character is already at max level)

### AC2: `progression.py` — `check_milestone_level_up` fires at threshold

**What:** `check_milestone_level_up` mutates `char.level`, recalculates HP, and resets `milestone_count` when the milestone count reaches the genre pack's threshold.

**Testable detail:**
- With `milestones_per_level = 3`: returns `False` at count 1 and 2; returns `True` at count 3
- After a level-up: `char.level` increments by 1, `char.milestone_count` resets to 0
- HP recalculation: `char.max_hp` becomes `hp_by_class[char.char_class] * char.level`; `char.hp` gains the delta (new max minus old max), clamped to the new max
- A Fighter at level 1 (hp 10) leveling to 2 gains 10 HP (max_hp goes 10 → 20; hp goes 10 → 20)
- Returns `False` and does not mutate when `char.level >= genre_pack.progression.max_level`

**Edge cases:**
- Class not in `hp_by_class` defaults to base 8 (matches existing `model_post_init` logic)
- A character with current HP below max (e.g., 6/10) leveling up: new max is 20, hp becomes 16 (gains the delta of 10, not healed to full)

### AC3: `apply_patch()` — `progression.milestones_add` branch

**What:** `GameState.apply_patch()` handles the `progression.milestones_add` patch key by recording milestones and triggering level-up checks.

**Testable detail:**
- A patch `{"progression": {"milestones_add": ["survival:Escaped the dungeon"]}}` calls `record_milestone` on the first character and then `check_milestone_level_up`
- If the level-up fires, `CharacterStatsChanged` is emitted via `self._emit()`
- If no level-up fires, no message is emitted (milestone recording alone is silent)
- Multiple entries in `milestones_add` are processed in order; after the last one, a single level-up check fires (not one check per entry — avoid double level-up on a single patch)

**Edge cases:**
- `milestones_add` present but empty list (`[]`) — no-op, no emit
- `progression` key present but no recognised sub-keys — no-op, no error
- Patch with both `milestones_add` and `level_up: true` — `milestones_add` processes first, then `level_up` override applies if count has not already triggered

### AC4: `apply_patch()` — `progression.level_up` override

**What:** A direct `level_up: true` in the progression patch forces a level-up regardless of milestone count.

**Testable detail:**
- A patch `{"progression": {"level_up": true}}` triggers level-up for all characters even with `milestone_count == 0`
- Does not reset `milestone_count` (it stays at whatever it was — the override bypasses the threshold, not the count)
- Emits `CharacterStatsChanged`
- If character is at `max_level`, the override is silently ignored (still no mutation)

**Edge cases:**
- `level_up: false` — no-op (only `true` triggers)
- `level_up` present alongside `milestones_add` that itself triggers a level-up — character should only level up once per patch; guard against double increment

### AC5: World state prompt — milestone adjudication instructions

**What:** The world state agent receives instructions explaining what qualifies as a milestone and the correct patch format, with genre-specific categories injected via `compose_prompt`.

**Testable detail:**
- `WORLD_STATE_SYSTEM_PROMPT` contains a `[MILESTONE ADJUDICATION]` section explaining: what a milestone is (a significant narrative achievement worthy of long-term growth), the `milestones_add` patch format with an example, and placeholder text indicating that milestone categories will be injected by the genre pack
- The genre extension assembled for the world state agent (in the orchestrator or `compose_prompt`) includes the `milestone_categories` list from `genre_pack.progression` as a formatted list
- A concrete example in the prompt: `"survival:Escaped the Irongate dungeon"`, `"connection:Earned the trust of the Thornwall refugees"`, `"discovery:Uncovered the truth behind the Ashen Compact"`
- The instructions state the threshold for what qualifies: moments the player will remember at session end, not routine successes

**Edge cases:**
- If `genre_pack.progression` is `None` (pack predates 24-2), the milestone categories block is omitted from the extension rather than crashing
- The `[MILESTONE ADJUDICATION]` section must appear after `[TROPE AWARENESS]` in the prompt to maintain logical flow (world observation → trope tracking → milestone adjudication → output)

### AC6: Tests cover regression against existing patch branches

**What:** Adding the progression branch to `apply_patch()` must not break any existing patch key handling.

**Testable detail:**
- All existing `apply_patch` tests remain green after this story ships
- A patch containing both `progression.milestones_add` and `quest_updates` processes both correctly
- A patch containing `progression.milestones_add` and `character_updates` (e.g., emotional state change) processes both without interference
- The `CharacterStatsChanged` emit from a level-up does not suppress the `QuestLogChanged` emit that would fire from `quest_updates` in the same patch
