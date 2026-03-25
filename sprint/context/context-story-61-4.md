---
parent: context-epic-61.md
workflow: tdd
---

# Story 61-4: Faction agenda schema — FactionAgenda model and world YAML support

## Business Context

World YAML defines factions with prose descriptions and dispositions, but no structured data about what factions are *actively doing*. The narrator can reference "the Dome Syndicate is plotting" but there's nothing concrete about *what* they're doing *right now*. Faction agendas add structured actions — things factions are doing that the narrator can drop into scenes.

## Technical Guardrails

- **Key files to modify:**
  - `sidequest/genre/models.py` — add `FactionAgenda` Pydantic model; extend existing faction model (likely `FactionConfig` or equivalent) with `agendas: list[FactionAgenda]` field

- **FactionAgenda model:**
  ```python
  class FactionAgenda(BaseModel):
      action: str          # "Syndicate couriers moving sealed crates through market after dark"
      visibility: str      # "background" | "ambient" | "nearby" | "direct"
      related_trope: str | None = None  # Optional tie to trope escalation
      frequency: str = "recurring"       # "one-time" | "recurring" | "escalating"
  ```

- **World YAML format:**
  ```yaml
  factions:
    - name: Dome Syndicate
      description: "..."
      disposition: "..."
      agendas:
        - action: "Syndicate couriers are moving sealed crates through the market district after dark"
          visibility: ambient
          frequency: recurring
        - action: "A Syndicate enforcer is interrogating a Greenfolk trader about root shipments"
          visibility: nearby
          frequency: one-time
  ```

- **Backward compatibility:** `agendas` field defaults to empty list. Existing world YAML without agendas continues to work unchanged.

- **Check current faction model:** Grep for how factions are defined in `models.py` — the world YAML faction structure may be a dict parsed by the world loader, not a typed Pydantic model yet. If so, create the typed model.

- **Do NOT touch:**
  - `format_scene_directive()` — wiring agendas into the directive is story 61-5
  - World state agent — agenda management is narrator-side, not state-side
  - Existing world YAML files — content stories 61-6 and 61-7 add agendas

## Scope Boundaries

**In scope:**
- `FactionAgenda` Pydantic model
- Faction model extension with `agendas` field
- Genre pack loader handles new schema (Pydantic should handle this automatically)
- Tests: model validation, backward compat with empty agendas, YAML round-trip

**Out of scope:**
- Scene directive integration (61-5)
- World YAML content (61-6, 61-7)
- Engagement-based visibility filtering (61-5)

## Acceptance Criteria

- [ ] `FactionAgenda` model validates action, visibility, related_trope, frequency
- [ ] Visibility validates to one of: background, ambient, nearby, direct
- [ ] Frequency validates to one of: one-time, recurring, escalating
- [ ] Faction model gains `agendas: list[FactionAgenda]` with default empty list
- [ ] Existing world YAML without agendas loads without error
- [ ] World YAML with agendas parses correctly into typed models
