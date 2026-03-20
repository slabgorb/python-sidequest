# Epic 24: Character Progression System

## Overview

Add a fully invisible, AI-adjudicated progression system to SideQuest. Characters develop affinities through play actions, level up via narrative milestones, watch their gear earn names and grow in power, and receive a "Your Journey" ceremony at session end — all without a single number ever appearing on screen. The AI narrates everything. Players just play.

The scope covers four interlocking systems: usage-based affinity growth (5–8 fuzzy categories per genre pack), milestone-driven leveling (3 milestones per level, genre-configurable), item evolution (coal-to-diamond with naming and `power_level` bumps), and wealth descriptors (tier labels replacing raw gold values in narration). All eight stories ship as a single epic because the systems share one model (`ProgressionState`) and one patch pathway.

**Priority:** P1
**Repo:** sidequest
**Stories:** 8 stories, 17 points total

## Background

### The Problem

SideQuest characters are currently static after creation. `Character.level` is set at character creation and never changes. There is no concept of skill growth, item history, or session summary. For an AI DM that promises to "pay attention," this is the most conspicuous missing feature — and the #1 retention mechanic in RPGs.

### Current State

The data layer already has partial support for the pieces this epic needs:

- `Character.level` and the `hp_by_class` dict in `character.py` handle level-based HP calculation but level is never mutated after creation
- `Item.power_level` (0–10 int), `Item.narrative_weight` (0.0–1.0 float), and `Item.lore` exist on the model but are never written by game logic
- `Inventory.promote_unstructured()` implements the coal-to-diamond pattern — bare string items can be promoted to full `Item` objects — and this is already wired into `apply_patch()` via the `inventory_promote` key
- `NarrativeHook` on `Character` records typed, player-authored facts from character creation; progression events could generate new hooks
- `GameState.apply_patch()` handles all in-game state mutations and already processes `character_updates`, `inventory_promote`, HP changes, and relationship edits — progression patches will extend this same pathway

### What's Missing

There are no `ProgressionState` or `AffinityState` models on `Character`. There is no progression schema in `GenrePack` — `genre_packs/low_fantasy/pack.yaml` has only four keys (`name`, `version`, `description`, `min_sidequest_version`). `apply_patch()` has no progression branch. There is no `sidequest/game/progression.py` module. The session-end ceremony has no trigger point or generator.

## Technical Architecture

### Component Map

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Genre Pack YAML                             │
│  progression:                                                       │
│    affinities: [{name, description, triggers, tier_thresholds}]    │
│    milestones_per_level: 3                                          │
│    max_level: 10                                                    │
│    milestone_categories: [survival, discovery, connection, ...]    │
│    wealth_tiers: [{max_gold, label}]                               │
└────────────────────────────┬────────────────────────────────────────┘
                             │ loaded by GenrePackLoader
                             ▼
┌────────────────────────────────────────────────────────────────────┐
│                  genre/models.py  (GenrePack)                      │
│  + ProgressionConfig (new Pydantic model)                          │
│    AffinityDefinition, MilestoneConfig, WealthTier                 │
└────────────────────────────┬───────────────────────────────────────┘
                             │ read by agents + progression logic
                             ▼
┌────────────────────────────────────────────────────────────────────┐
│              game/character.py  (Character)                        │
│  + ProgressionState                                                │
│      affinities: list[AffinityState]                               │
│      milestones: list[str]                                         │
│      milestone_count: int                                          │
│  + AffinityState                                                   │
│      name: str                                                     │
│      tier: int  (0=Unawakened … 3=Master)                         │
│      progress: int  (actions toward next tier)                     │
└────────────────┬──────────────────────────────────────────────────┘
                 │ mutated via
                 ▼
┌────────────────────────────────────────────────────────────────────┐
│              game/state.py  (GameState.apply_patch)                │
│  New patch keys:                                                   │
│    progression.affinities.{name}.progress: "+N"                   │
│    progression.milestones_add: ["survival:Silvermine rescue"]      │
│    progression.level_up: true                                      │
│    item_evolve: [{name, power_level_delta, lore_entry, new_name}]  │
└────────────────┬──────────────────────────────────────────────────┘
                 │ patch produced by
                 ▼
┌────────────────────────────────────────────────────────────────────┐
│             game/progression.py  (new module)                      │
│  check_affinity_thresholds(char, genre_pack) → tier_up events      │
│  check_milestone_level_up(char, genre_pack) → level_up event       │
│  evolve_items(char, genre_pack) → naming / power_level bump        │
│  wealth_descriptor(gold, genre_pack) → str label                   │
│  generate_journey_summary(char, session_events, genre_pack) → str  │
└────────────────┬──────────────────────────────────────────────────┘
                 │ called at session end by
                 ▼
┌────────────────────────────────────────────────────────────────────┐
│                    Orchestrator / Session boundary                 │
│  session_end() triggers generate_journey_summary()                │
│  result sent to Discord channel as "Your Journey" block            │
└────────────────────────────────────────────────────────────────────┘
```

### Key Files

| File | Role in this epic |
|------|-------------------|
| `sidequest/game/character.py` | Add `AffinityState` and `ProgressionState` models; attach `progression: ProgressionState` field to `Character` |
| `sidequest/game/state.py` | Extend `apply_patch()` with progression branch (affinity progress, milestone append, level-up, item evolution) |
| `sidequest/game/item.py` | `Item.power_level`, `Item.narrative_weight`, `Item.lore` are already present; item evolution writes to them via patch |
| `sidequest/genre/models.py` | Add `ProgressionConfig`, `AffinityDefinition`, `MilestoneConfig`, `WealthTier`; attach to `GenrePack` |
| `genre_packs/low_fantasy/pack.yaml` | Add `progression:` block defining 8 affinities (Iron, Shadow, Lore, Wild, Faith, Silver Tongue, Craft, Vigil), thresholds, milestone categories, wealth tiers |
| `sidequest/game/progression.py` | New module — core logic: threshold checks, tier advancement, level-up grants, item naming, session-end summary |
| `sidequest/orchestrator.py` | Wire session-end ceremony; agents read `ProgressionState` for narration context |

### Data Flow: Affinity Tier-Up

1. Player performs a meaningful action (e.g., ambushes a guard)
2. Narrator/world-state agent includes a progression patch in its response: `{"progression": {"affinities": {"Shadow": {"progress": "+1"}}}}`
3. `apply_patch()` increments `AffinityState.progress` for the `Shadow` affinity on the relevant character
4. `progression.check_affinity_thresholds()` compares `progress` against `tier_thresholds` from the genre pack
5. If threshold crossed: `AffinityState.tier` increments, `progress` resets; a narration event is queued
6. Narrator weaves the tier-up into the next response: "Your time in the shadows has changed you. You move differently now."

### Data Flow: Milestone Level-Up

1. World-state agent detects a narrative milestone (e.g., completing a major quest) and patches: `{"progression": {"milestones_add": ["achievement:Silvermine rescue"]}}`
2. `apply_patch()` appends to `ProgressionState.milestones` and increments `milestone_count`
3. `progression.check_milestone_level_up()` compares `milestone_count` against `milestones_per_level` from genre pack
4. If threshold reached: `Character.level` increments, HP recalculated via existing `hp_by_class`, `milestone_count` resets
5. AI narrates level-up naturally; no popup, no announcement

### Existing Code Reused

- `Character.level` + `hp_by_class` dict — level-up HP calculation is already correct, just needs to be triggered
- `Item.power_level`, `Item.narrative_weight`, `Item.lore` — item evolution writes directly to these fields
- `Inventory.promote_unstructured()` — item naming flow: unstructured string promoted to named `Item` when narrative weight crosses threshold
- `GameState.apply_patch()` `inventory_promote` key — coal-to-diamond already wired; item evolution follows the same pattern
- `NarrativeHook` on `Character` — progression milestones and tier-ups can generate new hooks (typed narrative facts available to agents)
- `GenrePackLoader` — validation and YAML loading require no changes; adding `progression:` to the schema follows the established pattern

### Story Dependency Chain

```
24-1 (core models)
  ├── 24-2 (genre pack schema + low_fantasy defs)
  │     └── 24-8 (wealth descriptors)
  └── 24-3 (patch integration)
        ├── 24-4 (milestone tracking + level-up)
        │     └── 24-6 (session-end ceremony)
        ├── 24-5 (affinity tracking + narration)
        └── 24-7 (item evolution)
```

Stories 24-2 and 24-3 can run in parallel after 24-1 ships. Stories 24-4, 24-5, and 24-7 can run in parallel after 24-3. Story 24-8 requires only 24-2.

## Cross-Epic Dependencies

**Depends on:**
- Epic 17 (Inventory System) — `Item.power_level`, `Item.narrative_weight`, `Inventory.promote_unstructured()`, and the `inventory_promote` patch key are the foundation for story 24-7 (item evolution). The coal-to-diamond pattern from 17-10 is directly extended, not reimplemented.
- Epic 21 (Character Creation Depth) — `NarrativeHook` objects recorded during character creation feed into progression context; affinity triggers are calibrated against the character's established backstory and traits.

**Depended on by:**
- Future genre packs — the `progression:` schema block established here becomes a required contract for any pack that wants progression support.
- Sunday 2026-03-22 game session — milestone tracking and session-end ceremony are the highest-visibility player-facing features for the live session.
