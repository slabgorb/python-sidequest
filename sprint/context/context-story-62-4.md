---
parent: context-epic-62.md
workflow: trivial
---

# Story 62-4: Ability experience content for mutant_wasteland

## Business Context

Mutant_wasteland doesn't have a progression.yaml — abilities may come from class definitions or a standalone system. This story creates an abilities definition file for mutant_wasteland with experiential descriptions for each class's abilities.

## Technical Guardrails

- **Key files to create/modify:**
  - `genre_packs/mutant_wasteland/abilities.yaml` (new) — or extend the genre pack's rules/progression as appropriate
  - Check how mutant_wasteland abilities are currently defined — may need loader support

- **Content guidelines:**
  - Same as 62-3: experience + limits, sensory, first-person
  - Mutant wasteland tone: gonzo-sincere, bodily, visceral. Mutations feel like your body becoming something new. Tech feels like metal against teeth.
  - Class-specific abilities per `rules.yaml` classes: Scavenger, Mutant, Pureblood, Synth, Beastkin, Tinker
  - Cross-reference `power_tiers.yaml` for visual progression — abilities should feel consistent with the power tier descriptions
  - Use conlang names where referencing specific mutations or tech per project conventions

- **Do NOT touch:**
  - `rules.yaml` class definitions
  - `power_tiers.yaml` descriptions
  - AbilityDefinition model (62-1)

## Acceptance Criteria

- [ ] Mutant_wasteland has ability definitions with experience and limits per class
- [ ] Descriptions are sensory: mutations feel bodily, tech feels metallic
- [ ] Tone matches gonzo-sincere: matter-of-fact about extraordinary bodies
- [ ] Abilities consistent with existing power tier visual descriptions
- [ ] YAML loads correctly
