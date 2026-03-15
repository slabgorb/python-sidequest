---
story_id: "3-2"
jira_key: null
epic: "3"
workflow: "tdd"
---
# Story 3-2: SceneInterpreter — rules-based narrative to StageCue extraction

## Story Details
- **ID:** 3-2
- **Jira Key:** (not available)
- **Epic:** 3 - Art Director
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 3
- **Priority:** p1

## Story Context

SceneInterpreter is the second component in Epic 3's Theatre Model foundation. It extracts narrative stage directions into structured StageCue objects that the Renderer can consume.

**Context:** Story 3-1 (Renderer abstraction) is complete. The foundational models and game loop are ready:
- Renderer ABC with render() method
- StageCue and RenderResult Pydantic models
- RenderQueue for async rendering
- NullRenderer for testing
- GameLoop integration

**Acceptance Criteria:**
1. SceneInterpreter class in sidequest/scene_interpreter.py
2. Rules-based extraction: map narrative text + character state → StageCue objects
3. Support location, characters, mood, props, special effects, camera directions
4. Handle variable substitution from character/world state
5. Comprehensive test suite with fixture-based scenarios

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15 | - | - |

## Delivery Findings

No upstream findings.

## Design Deviations

No deviations logged yet.
