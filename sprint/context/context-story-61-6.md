---
parent: context-epic-61.md
workflow: trivial
---

# Story 61-6: Faction agendas for mutant_wasteland worlds

## Business Context

The faction agenda schema exists (61-4). This story populates mutant_wasteland world YAML files with concrete agendas — things factions are actively doing that the narrator can drop into scenes.

## Technical Guardrails

- **Key files to modify:**
  - `genre_packs/mutant_wasteland/worlds/*/world.yaml` — add `agendas` to each faction definition

- **Content guidelines:**
  - Each faction should have 2-4 agendas spanning visibility tiers
  - Agendas should be specific and sensory — "Syndicate couriers moving sealed crates" not "Syndicate is active"
  - Mix frequencies: some recurring (ambient faction presence), some one-time (specific events)
  - Tie at least one agenda per faction to an existing trope or faction conflict from world.yaml
  - Use conlang names per project conventions where NPCs are referenced

- **Do NOT touch:**
  - Existing faction descriptions or dispositions
  - `FactionAgenda` model (61-4)

## Acceptance Criteria

- [ ] Each faction in mutant_wasteland worlds has 2-4 agendas
- [ ] Agendas span multiple visibility tiers (background through direct)
- [ ] At least one agenda per faction ties to faction conflicts described in world.yaml
- [ ] Agendas are specific, sensory, and narratable
- [ ] World YAML loads without error after additions
