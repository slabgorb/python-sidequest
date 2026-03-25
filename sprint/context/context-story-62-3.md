---
parent: context-epic-62.md
workflow: trivial
---

# Story 62-3: Ability experience content for low_fantasy progression

## Business Context

The AbilityDefinition model exists (62-1). This story writes experiential descriptions and limits for all abilities in the low_fantasy progression.yaml. The narrator will use these to describe abilities as perception lenses, not inventory items.

## Technical Guardrails

- **Key file to modify:**
  - `genre_packs/low_fantasy/progression.yaml` — convert plain ability strings to rich dicts with name/experience/limits

- **Content guidelines:**
  - **Experience** describes how the ability FEELS to use — first-person, sensory, bodily
  - **Limits** describes what happens when you push too hard or try beyond range — physical consequences, not rule citations
  - Low fantasy tone: grounded, weighty, costly. Magic is ancient and expensive. Martial skill is earned through pain.
  - ~50-80 words per experience field, ~30-50 words per limits field
  - Examples from architecture doc:
    - Shield Bash: "The weight of the shield becomes an extension of your arm. When you drive it forward, you feel the impact travel through your shoulder like a bell being struck."
    - Riposte: "Time slows when someone swings at you. The counterstrike comes from the same place as breathing."

- **Do NOT touch:**
  - Tier thresholds, triggers, or affinity structure
  - AbilityDefinition model (62-1)

## Acceptance Criteria

- [ ] All abilities in low_fantasy progression.yaml have experience and limits descriptions
- [ ] Descriptions are sensory and first-person (how it FEELS, not what it DOES mechanically)
- [ ] Limits describe physical/experiential consequences, not rule citations
- [ ] Tone matches low fantasy: grounded, weighty, earned
- [ ] YAML loads correctly with new format
