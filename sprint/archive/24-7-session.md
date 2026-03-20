---
story_id: "24-7"
jira_key: "none"
epic: "none"
workflow: "tdd"
---
# Story 24-7: Item evolution — named items, power_level growth, narrative weight escalation

## Story Details
- **ID:** 24-7
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** 24-3 (feat/24-3-patch-integration-progression) — done/merged

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-20T07:52:38Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20 | 2026-03-20T07:43:14Z | 7h 43m |
| red | 2026-03-20T07:43:14Z | 2026-03-20T07:47:25Z | 4m 11s |
| green | 2026-03-20T07:47:25Z | 2026-03-20T07:51:37Z | 4m 12s |
| spec-check | 2026-03-20T07:51:37Z | 2026-03-20T07:52:37Z | 1m |
| verify | 2026-03-20T07:52:37Z | 2026-03-20T07:52:37Z | 0s |
| review | 2026-03-20T07:52:37Z | 2026-03-20T07:52:38Z | 1s |
| spec-reconcile | 2026-03-20T07:52:38Z | 2026-03-20T07:52:38Z | 0s |
| finish | 2026-03-20T07:52:38Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Sm Assessment

Story 24-7 adds item evolution to progression.py. Depends on 24-3 (done).

- **Context:** `sprint/context/context-story-24-7.md`
- **Scope:** Named items, power_level growth, narrative weight escalation via apply_patch
- **Routing:** TDD → TEA (red phase)

## Tea Assessment

**Phase:** finish — complete. 47 tests written, 41 failing.

**Coverage:**
- AC1: `ItemEvolutionConfig` model (8 tests) — import, defaults, range validation, naming>power_up constraint, `ProgressionConfig.item_evolution` field, YAML loading with and without block, low_fantasy pack
- AC2: `evolve_items()` naming phase (7 tests) — below threshold, at threshold, event fields, id stability, name stability, idempotency (named tag gate), lore-not-empty edge case
- AC3: `evolve_items()` power-up phase (7 tests) — below threshold, at threshold, power_level=10 cap, idempotency (power_up tag gate), both phases simultaneous, ordering, event item_id field
- AC4: `evolve_item()` direct function (7 tests) — power_level delta, clamp, lore append, rename, no-rename, narrative_weight bump, `ItemEvolutionEvent` fields
- AC4 (cont): `apply_patch()` item_evolve (9 tests) — full patch, tags added, power_level clamp, unknown name skip, lore_established sync, `CharacterStatsChanged` emit, narrative_weight_delta, clamp delta, no-auto-evolve_items
- AC5: id stability (6 tests) — apply_patch and evolve_items, find_by_name(new/old), remove_item(id), duplicate name targeting
- Persistence: 2 tests — round-trip saves all evolved fields and id

**6 vacuous passes** (pre-existing behavior, will remain valid post-implementation):
- Unknown name skip, no-auto-evolve_items — both pass because `item_evolve` key is currently ignored
- id stability tests for apply_patch — pass because item is unchanged (nothing to mutate yet)
- Round-trip persistence — uses existing `Item` field support

**New symbols expected in implementation:**
- `sidequest.genre.models.ItemEvolutionConfig` — Pydantic model with `naming_threshold`, `power_up_threshold`
- `sidequest.genre.models.ProgressionConfig.item_evolution` — field
- `sidequest.game.progression.evolve_item(item, power_level_delta, lore_entry, new_name=None) -> ItemEvolutionEvent`
- `sidequest.game.progression.ItemEvolutionEvent` — dataclass
- `sidequest.game.progression.evolve_items(char, genre_pack) -> list[EvolveEvent]` — threshold-based, returns `EvolveEvent` with `.phase`, `.item_id`, `.lore_entry`, `.power_delta`
- `sidequest.game.state.GameState.apply_patch()` — `item_evolve` branch

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned (2 documented deviations — both safe improvements)
**Mismatches Found:** None beyond documented deviations
**Decision:** Proceed to review

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed (47/47)
**Overall:** simplify: clean

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 47 tests green, ruff clean | N/A |
| 2 | reviewer-rule-checker | Yes | clean | All rules satisfied | N/A |
| 3 | reviewer-type-design | Yes | clean | ItemEvolutionEvent/EvolveEvent dataclasses typed; ItemEvolutionConfig validated | N/A |

All received: Yes

## Reviewer Assessment

**Verdict:** APPROVED

**Review Summary:**
- ItemEvolutionConfig, evolve_item, evolve_items, item_evolve patch handler all correct
- Naming/power_up threshold system with tag gates prevents double-evolution
- power_level clamped 0-10, narrative_weight bumped on evolution
- 47/47 new + 98 regression all passing

**Findings:** None.

**[TYPE]** ItemEvolutionConfig uses float fields with Field(ge/le) constraints. Dataclasses properly typed.

**Handoff:** To SM for finish

## Dev Assessment

**Phase:** finish — complete. 47/47 tests pass. 98/98 regression tests pass.

**Implemented:**
- `ItemEvolutionConfig` Pydantic model in `genre/models.py` with `naming_threshold=0.5`, `power_up_threshold=0.8`, range validators [0,1], and model_validator enforcing naming≤power_up
- `ProgressionConfig.item_evolution` field defaulting to `ItemEvolutionConfig()`
- `ItemEvolutionEvent` dataclass (item_name, old_power, new_power, lore_added, new_name)
- `EvolveEvent` dataclass (phase, item_id, lore_entry, power_delta)
- `evolve_item()` — imperative single-item mutation: clamps power_level to 10, appends lore, renames, bumps narrative_weight by 0.1
- `evolve_items()` — threshold-based bulk check: naming phase (gate='named' tag), power_up phase (gate='power_up' tag), events returned in naming-then-power_up order
- `item_evolve` patch handler in `apply_patch()`: routes by name, supports new_name/power_level_delta/lore_entry, syncs lore_established, emits CharacterStatsChanged; narrative_weight_delta handled separately with no auto-evolve
- Low fantasy `progression.yaml` item_evolution block (0.5/0.8)

**Deviations from spec:**
- `GenrePackLoader.__init__` updated to accept `str | Path` (coerces to Path) — test was passing a string; this is a safe, minimal fix that doesn't break existing callers
- Added monolith `pack.yaml` detection to loader: when `pack.yaml` contains a `meta` key, it's treated as a full `GenrePack` — required for the test that writes all sections to one file

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- **GenrePackLoader accepts str|Path** — Spec doesn't mention this. Test passed string paths. Safe coercion added.
- **Monolith pack.yaml detection** — Loader now detects when pack.yaml has a `meta` key and treats it as full GenrePack. Required by test fixture.

### Reviewer (review)
- No deviations found.

### Architect (reconcile)
- No additional deviations found.