---
parent: context-epic-61.md
workflow: tdd
---

# Story 61-8: Scenario entrance schema — multiple openings per scenario

## Business Context

Scenarios (repeatable bottle episodes) should support multiple opening situations for replayability. Same world, same factions, different starting situation — a market riot, a quiet arrival at dawn, an in-media-res chase. The system selects one entrance, setting the initial scene directive, location, and pre-activated tropes.

This depends on the scenario pack concept (existing project idea) gaining a formal schema.

## Technical Guardrails

- **Key files to create/modify:**
  - Scenario pack schema (may need new file in `sidequest/scenario/` or extension to genre models)
  - `ScenarioEntrance` model: id, description, scene_directive, starting_location, initial_tropes, initial_stakes

- **Entrance schema:**
  ```python
  class ScenarioEntrance(BaseModel):
      id: str
      description: str          # "You arrive as the market erupts"
      scene_directive: str      # Pre-composed directive for session start
      starting_location: str    # Region or location ID
      initial_tropes: list[str] = []  # Tropes to pre-activate
      initial_stakes: str | None = None
  ```

- **Selection:** Random by default. Can be extended later with criteria (player level, previous plays).

- **Integration:** On session start, if a scenario pack is active and has entrances, select one and use its `scene_directive` as the opening scene directive (before the regular `format_scene_directive()` takes over for subsequent turns).

## Scope Boundaries

**In scope:**
- `ScenarioEntrance` model
- Scenario pack schema extension
- Entrance selection logic (random)
- Tests: model validation, random selection, initial trope activation

**Out of scope:**
- Full scenario pack system (deferred epic)
- Criteria-based entrance selection (future)
- Scenario pack content authoring

## Acceptance Criteria

- [ ] `ScenarioEntrance` model validates all fields
- [ ] Scenario pack schema accepts `entrances` list
- [ ] Random entrance selection works
- [ ] Selected entrance sets initial scene directive, location, and trope activations
- [ ] Session start integrates entrance directive
