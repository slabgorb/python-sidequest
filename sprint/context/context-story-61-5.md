---
parent: context-epic-61.md
workflow: tdd
---

# Story 61-5: Wire faction agendas into scene directive

## Business Context

Story 61-1 creates the scene directive from trope escalation beats. Story 61-4 creates the faction agenda model. This story wires them together: `format_scene_directive()` pulls from both trope beats AND faction agendas, filtered by the engagement multiplier's visibility threshold.

## Technical Guardrails

- **Key files to modify:**
  - `sidequest/agents/narrator.py` — extend `format_scene_directive()` to accept faction agendas and engagement multiplier; filter agendas by visibility tier based on engagement level
  - `sidequest/prompt_builder.py` — pass faction agendas from genre pack and engagement multiplier to `format_scene_directive()`

- **Visibility filtering logic:**
  ```python
  def _visibility_threshold(engagement_multiplier: float) -> list[str]:
      """Determine which visibility tiers to include based on engagement."""
      # High multiplier (3.0 = low engagement) → include everything
      # Low multiplier (0.5 = high engagement) → background only
      if engagement_multiplier >= 2.5:
          return ["background", "ambient", "nearby", "direct"]
      elif engagement_multiplier >= 1.5:
          return ["background", "ambient", "nearby"]
      elif engagement_multiplier >= 1.0:
          return ["background", "ambient"]
      else:
          return ["background"]
  ```

- **Scene directive format with agendas:**
  ```
  <!-- SCENE DIRECTIVE -->
  ESCALATION: [from trope beats, as before]

  FACTION ACTIVITY:
  - [Dome Syndicate]: Couriers moving sealed crates through the market after dark
  - [Greenfolk]: A root-tender is arguing with a settlement guard about water access

  AMBIENT: [narrative hints, as before]
  STAKES: [active_stakes, as before]
  <!-- END SCENE DIRECTIVE -->
  ```

- **Do NOT touch:**
  - `FactionAgenda` model (61-4)
  - `compute_engagement_multiplier()` (61-3)
  - Trope-related parts of `format_scene_directive()` (61-1) — extend, don't rewrite

## Scope Boundaries

**In scope:**
- Faction agenda section in scene directive
- Visibility filtering by engagement multiplier
- Integration in prompt_builder
- Tests: agendas filtered by visibility, empty when no agendas, combined with trope beats

**Out of scope:**
- Agenda content authoring (61-6, 61-7)
- One-time agenda consumption tracking (future — track which one-time agendas have been used)

## Acceptance Criteria

- [ ] `format_scene_directive()` includes faction agendas when available
- [ ] Agendas filtered by visibility tier based on engagement multiplier
- [ ] At multiplier 3.0 (low engagement), all visibility tiers included
- [ ] At multiplier 0.5 (high engagement), only background tiers included
- [ ] Agendas formatted with faction name attribution
- [ ] Combined directive contains both trope beats and faction agendas
