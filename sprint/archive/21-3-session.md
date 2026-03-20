---
story_id: "21-3"
jira_key: ""
epic: "21"
workflow: "tdd"
---
# Story 21-3: CharacterBuilder hook extraction from freeform input

## Story Details
- **ID:** 21-3
- **Epic:** 21 (Character Creation Depth — Narrative Hooks as Authorized Material)
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p1
- **Type:** feature
- **Stack Parent:** 21-2 (completed — hook extraction from structured choices)

## Story Description

When a player types freeform text during character creation, create a hook with type inferred from the scene's semantic category. Add `hook_type` field to `CharCreationScene` model so genre packs declare what kind of hook each scene produces. Freeform text is stored verbatim as hook text — the player's own words are the strongest form of authorization.

## Acceptance Criteria

1. **Scene hook_type field**: Add optional `hook_type: str | None` field to `CharCreationScene` model in `sidequest/genre/models.py`
   - When set, declares what kind of `HookType` this scene produces for freeform input
   - When `None`, freeform input produces no hook (backward compatible default)
   - Must accept valid `HookType` string values (origin, wound, relationship, goal, trait, debt, secret, possession)

2. **Freeform hook extraction**: `apply_freeform()` in `CharacterBuilder` creates a `NarrativeHook` when the current scene has a `hook_type` set
   - Hook `type` comes from `scene.hook_type` (resolved to `HookType` enum)
   - Hook `text` is the freeform input verbatim (player's own words)
   - Hook `source_scene` is `scene.id`
   - Hook `mechanical_key` is `"freeform"` (distinguishes from structured choice hooks)
   - `_scene_hook_counts` updated correctly (1 instead of 0 when hook is created)

3. **Backward compatibility**: Scenes without `hook_type` behave exactly as before
   - `apply_freeform()` still appends 0 to `_scene_hook_counts` when no hook_type
   - Existing genre pack YAML files continue to load without changes
   - Existing tests remain green

4. **Serialization**: Freeform hooks round-trip through `to_dict()` / `from_dict()`
   - Same serialization path as structured hooks (already implemented in 21-2)
   - No new serialization code needed if hooks list handles it generically

5. **Revert support**: `revert_last_scene()` correctly removes freeform hooks
   - Already works via `_scene_hook_counts` mechanism from 21-2
   - Just needs correct count (1 vs 0) when freeform hook is created

## Technical Context

### What 21-2 Already Implemented
- `self.hooks: list[NarrativeHook]` on `CharacterBuilder` (line 64)
- `self._scene_hook_counts: list[int]` for revert support (line 65)
- `_EFFECT_KEY_TO_HOOK_TYPE` mapping dict (lines 16-23)
- `_extract_hooks()` method for structured choices (lines 119-159)
- Serialization in `to_dict()` / `from_dict()` (lines 372-411)
- `build()` passes `hooks=list(self.hooks)` to Character (line 366)
- `apply_freeform()` appends 0 to `_scene_hook_counts` (line 259) -- the fix from reviewer feedback

### What 21-3 Needs to Add
1. **`sidequest/genre/models.py`**: Add `hook_type: str | None = None` field to `CharCreationScene` (line 195-202)
2. **`sidequest/game/character_builder.py`**: Modify `apply_freeform()` (lines 244-262) to:
   - Check `scene.hook_type`
   - If set, create a `NarrativeHook` with that type, freeform text as `text`, `"freeform"` as `mechanical_key`
   - Append 1 to `_scene_hook_counts` instead of 0
   - If not set, keep existing behavior (append 0)

### Code Reference Points

| File | Lines | What |
|------|-------|------|
| `sidequest/genre/models.py` | 195-202 | `CharCreationScene` model -- add `hook_type` here |
| `sidequest/game/character_builder.py` | 11 | Import of `HookType, NarrativeHook` |
| `sidequest/game/character_builder.py` | 16-23 | `_EFFECT_KEY_TO_HOOK_TYPE` mapping |
| `sidequest/game/character_builder.py` | 64 | `self.hooks: list[NarrativeHook] = []` |
| `sidequest/game/character_builder.py` | 65 | `self._scene_hook_counts: list[int] = []` |
| `sidequest/game/character_builder.py` | 119-159 | `_extract_hooks()` for structured choices |
| `sidequest/game/character_builder.py` | 244-262 | `apply_freeform()` -- modify this method |
| `sidequest/game/character_builder.py` | 186-191 | Revert hook logic (already works with correct counts) |
| `sidequest/game/character.py` | - | `NarrativeHook` model, `HookType` enum |
| `tests/test_builder_hooks.py` | - | Existing 38 hook tests from 21-2 |

### Import Paths
```python
from sidequest.game.character import NarrativeHook, HookType
from sidequest.genre.models import CharCreationScene, GenrePack
```

### HookType Enum Values (from character.py)
`ORIGIN`, `WOUND`, `RELATIONSHIP`, `GOAL`, `TRAIT`, `DEBT`, `SECRET`, `POSSESSION`

## Workflow Tracking
**Workflow:** tdd
**Phase:** approved
**Phase Started:** 2026-03-20T01:34:56Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T00:00:00Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

Agents log spec deviations as they happen -- not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/genre/models.py` — Added `hook_type: str | None = None` field to `CharCreationScene`
- `sidequest/game/character_builder.py` — Modified `apply_freeform()` to create `NarrativeHook` when scene has `hook_type`

**Tests:** 68/68 passing (GREEN) — 30 new freeform hook tests + 38 existing structured hook tests, 0 regressions
**Branch:** feat/21-3-characterbuilder-hook-extraction-freeform (pushed)

**Handoff:** To Igor (TEA) for verify phase

## TEA Assessment

**Tests Required:** Yes
**Reason:** 3-point TDD story with 5 ACs requiring freeform hook extraction logic

**Test Files:**
- `tests/test_freeform_hooks.py` — 30 tests covering all 5 ACs

**Tests Written:** 30 tests covering 5 ACs
**Status:** RED (20 failing, 10 pass — ready for Dev)

### Test Coverage by AC

| AC | Tests | Description |
|----|-------|-------------|
| AC1 Scene hook_type field | 5 tests | accepts string, defaults None, all HookType values, serializes in pack, existing YAML compat |
| AC2 Freeform hook extraction | 8 tests | creates hook, correct type, player text verbatim, source_scene, mechanical_key=freeform, NarrativeHook instance, scene_hook_counts=1, different types across scenes |
| AC3 Backward compatibility | 4 tests | no hook without hook_type, counts=0, existing genre pack loads, still stores text/backstory |
| AC4 Serialization | 3 tests | freeform hook in to_dict, roundtrip restore, scene_hook_counts roundtrip |
| AC5 Revert support | 4 tests | revert removes freeform hook, revert without hook preserves earlier, revert+re-apply, structured hooks survive freeform reverts |
| Build integration | 2 tests | build includes freeform hooks, preserves text |
| Edge cases | 3 tests | whitespace text, mixed choice+freeform coexist, all HookType values as scene hook_type |
| Rule coverage | 1 test | hook_type not shared across instances |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #2 mutable defaults | `test_hook_type_field_not_shared_across_scenes` | failing (tests model, not builder) |
| #3 type annotations | Covered by AC1 tests (Pydantic validates types) | passing |
| #6 test quality | Self-checked — all assertions are meaningful, no vacuous `assert True` | n/a |

**Rules checked:** 3 of 13 applicable lang-review rules have test coverage
**Self-check:** 10 vacuously-passing tests identified — all are backward compat tests that correctly pass without new implementation

**Handoff:** To Ponder Stibbons (Dev) for implementation

## Reviewer Assessment

**Verdict:** APPROVE
**Tests:** 68/68 passing (5333 full suite green, 0 regressions)
**Security:** Clean
**Rule violations:** 0

**Diff scope:** 1 field addition (`hook_type: str | None = None` on `CharCreationScene`) + 12-line conditional in `apply_freeform()`. Minimal, correct, well-tested.

**Non-blocking observations (future stories):**
- `hook_type` is stringly-typed — could validate against `HookType` enum at model construction
- `model_dump()` call without explicit `mode` is fine for current usage

**Handoff:** To Captain Carrot (SM) for finish
