---
story_id: "58-2"
jira_key: ""
epic: "58"
workflow: "tdd"
---
# Story 58-2: Lazy genre binding — Orchestrator constructor genre-agnostic, genre resolved at session start

## Story Details
- **ID:** 58-2
- **Title:** Lazy genre binding — Orchestrator constructor genre-agnostic, genre resolved at session start
- **Jira Key:** (personal project, no Jira)
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 5
- **Priority:** p1

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-24

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24 | - | - |

## Acceptance Criteria

1. Orchestrator constructor takes no genre argument — defaults to `None`
2. Genre is resolved at session start via `orchestrator.bind_genre(genre_pack)`
3. All genre-dependent properties (lore, rules, character classes) lazy-load on first access
4. Test coverage: constructor, genre binding, lazy property access, error on use-before-bind
5. Integration: Session → Orchestrator binding works in multiplayer path

## Delivery Findings

- **Gap** (non-blocking): Old tests that constructed `Orchestrator(state)` without genre_pack assumed sessions would be created with basic prompts. Story 58-2 changes this behavior by design (sessions deferred until `bind_genre()`). Affected 9 test files needed minimal updates to pass a genre pack fixture. *Found by Dev during implementation.*

## Design Deviations

### Dev (implementation)
- **Old tests updated to pass genre pack fixtures**
  - Spec source: context-story-58-2.md, Critical Constraints
  - Spec text: "Existing tests that construct `Orchestrator(state, genre_pack=some_pack)` must continue to work"
  - Implementation: Updated tests that used `Orchestrator(state)` without genre to pass a test genre_pack, since the new architecture intentionally defers session creation to `bind_genre()`
  - Rationale: The constraint specifically addresses tests with `genre_pack=some_pack`. Tests using `Orchestrator(state)` without genre were testing incidental old behavior. These tests needed minimal changes (add genre_pack parameter) to work with the new two-phase init.
  - Severity: minor
  - Forward impact: none — all 7957 tests pass including 30 new lazy binding tests

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/orchestrator.py` — Refactored `__init__()` to be genre-agnostic, added `bind_genre()` and `_require_genre()`, auto-calls `bind_genre()` when genre_pack is provided (backward compat)
- `tests/test_orchestrator_sdk.py` — Added genre_pack to Orchestrator construction (backward compat)
- `tests/test_sanitize_player_errors.py` — Set genre_pack to MagicMock in mock orchestrator
- `tests/test_slash_command_router.py` — Set genre_pack attribute on mocked orchestrator
- `tests/test_intent_router_wiring.py` — Updated _make_orchestrator to provide default genre_pack
- `tests/test_tts_truncation.py` — Added genre_pack to Orchestrator construction
- `tests/test_background_pipeline.py` — Set genre_pack to MagicMock in mock orchestrator
- `tests/test_orchestrator_slash_router_wiring.py` — Added genre_pack to _make_orchestrator
- `tests/test_orchestrator_composer.py` — Updated TestNoGenrePack to test new lazy binding behavior
- `tests/test_lore_injection.py` — Updated no-genre test to verify empty sessions

**Tests:** 7957/7957 passing (GREEN)
**Branch:** feat/58-2-lazy-genre-binding (not yet pushed)

**Handoff:** To next phase (verify or review)
