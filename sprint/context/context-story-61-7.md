---
parent: context-epic-61.md
workflow: trivial
---

# Story 61-7: Faction agendas for low_fantasy worlds

## Business Context

Same as 61-6 but for low_fantasy genre pack. The low_fantasy trope system is the most developed (6 tropes with full escalation beats), so agendas should complement and reinforce existing trope narratives.

## Technical Guardrails

- **Key files to modify:**
  - `genre_packs/low_fantasy/worlds/*/world.yaml` — add `agendas` to each faction definition

- **Content guidelines:**
  - Same as 61-6: 2-4 agendas per faction, span visibility tiers, mix frequencies
  - Tie agendas to existing tropes where natural (Inquisition agendas tie to `inquisition_closes_in`, merchant agendas to `merchant_war`, etc.)
  - Low fantasy tone: grounded, consequential, no whimsy
  - Use conlang names per project conventions

## Acceptance Criteria

- [ ] Each faction in low_fantasy worlds has 2-4 agendas
- [ ] Agendas span multiple visibility tiers
- [ ] Agendas complement existing trope escalation narratives
- [ ] World YAML loads without error
