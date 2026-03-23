---
story_id: "32-12"
jira_key: null
epic: "32"
workflow: "trivial"
---
# Story 32-12: Add typed GenrePack.achievements field — resolve getattr workaround

## Story Details
- **ID:** 32-12
- **Jira Key:** N/A (personal project)
- **Workflow:** trivial
- **Type:** refactor
- **Points:** 1
- **Priority:** p3
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** trivial
**Phase:** finish
**Phase Started:** 2026-03-23T07:26:56Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

- **Used AchievementDef model instead of direct Achievement import**: Spec implied adding `list[Achievement]` to GenrePack, but `Achievement` lives in `game.achievements` which imports `game.state` which imports `genre.models` — circular import. Created `AchievementDef` in `genre/models.py` with identical fields; orchestrator converts at init time.

## Dev Assessment

**Verdict:** COMPLETE

### Changes Made
1. **`sidequest/genre/models.py`**: Added `AchievementDef` model (id, name, description, trope_id, trigger_status, emoji) and `achievements: list[AchievementDef] = []` field on `GenrePack`
2. **`sidequest/orchestrator.py`**: Replaced `getattr(genre_pack, "achievements", None) or []` with `genre_pack.achievements if genre_pack else []` and converts `AchievementDef` → `Achievement` via `model_dump()`
3. **`tests/test_orchestrator_achievement_wiring.py`**: Updated test helper to use `AchievementDef` and pass achievements via constructor instead of dynamic `setattr`
4. **`tests/genre/test_genre_pack_achievements_field.py`**: New test file (6 tests) for the typed field

### Test Results
- 63/63 achievement-related tests pass
- No regressions in broader test suite (pre-existing failures unrelated)

## Reviewer Assessment

**Verdict:** APPROVED

### Review Notes
- Circular import avoided cleanly via `AchievementDef` — same fields as `Achievement`, converted at runtime boundary
- `GenrePack.achievements` defaults to `[]`, backward compatible with all existing genre packs (none define achievements in YAML yet)
- `extra="allow"` on `AchievementDef` matches GenrePack convention for forward compatibility
- Orchestrator conversion is explicit: `Achievement(**d.model_dump())` — no silent coercion
- Test coverage adequate: field existence, serialization roundtrip, integration with orchestrator