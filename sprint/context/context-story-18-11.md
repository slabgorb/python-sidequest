---
parent: 18-context.md
workflow: tdd
---
# Story 18-11: Quick Start previews — mechanical transparency for menu choices

## Business Context

The current menu-driven character creation presents atmospheric scene text and numbered choices, but players don't know what they're choosing mechanically. "The Ironbound Pact — warriors who speak with steel" sounds cool, but does that make you a tank? A DPS? A healer? The frozen player needs to know that choosing the Ironbound Pact gives them high Strength, a shield ability, and a melee-focused build.

This story adds an optional `preview` field to scene choices that the client can display on request — hover, tooltip, expandable section, or a "?" option alongside each choice.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/genre/models.py` | Add optional `preview: str \| None` field to the choice model within `CharCreationScene` |
| `genre_packs/*/char_creation/*.yaml` | Add `preview` text to choices that have mechanical implications |
| Client display code | Show preview when player requests more info on a choice |

### Existing State

- `CharCreationScene` has `choices: list[dict]` with `text` and `mechanical_effects` per choice
- `mechanical_effects` contains keys like `class_hint`, `personality_trait`, `race_hint` — but these are internal, not player-facing
- No preview or explanation mechanism exists

### Preview Content Guidelines

- Keep previews factual and concise: "Melee-focused. High Strength and Constitution. Key ability: Shield Wall."
- Don't spoil narrative surprises — preview covers mechanical archetype, not story consequences
- Not every choice needs a preview — only mechanically significant ones (faction, origin, specialization)
- Previews are optional in the YAML — missing preview means no tooltip shown

### Patterns to Follow

- **Pydantic extra="allow":** If the choice model already uses `extra="allow"`, the `preview` field may not need a model change — just add it in YAML. Verify the model.
- **Genre pack authoring:** Each genre pack author writes their own preview text. Start with `low_fantasy` as reference.

### What NOT to Touch

- `CharacterBuilder` logic — this is purely a presentation feature
- `mechanical_effects` — previews describe effects in player-facing language, they don't change the effects
- Other creation modes — previews are Mode 1 (Quick Start) specific, but other modes can reference them if useful

## Scope Boundaries

**In scope:**
- `preview` field on scene choice model (or YAML-only if extra="allow")
- Preview text for `low_fantasy` genre pack choices (at minimum)
- Client display of preview text alongside choices
- Tests verifying preview field loads from YAML correctly

**Out of scope:**
- Preview text for all genre packs (low_fantasy is the reference, others follow)
- Dynamic preview generation from mechanical_effects (manual authoring for now)
- Preview for freeform or guided modes

## AC Context

1. **Preview field loads from YAML:** A `CharCreationScene` choice with a `preview` field in the YAML makes that preview accessible at `choice.preview` or `choice["preview"]`.

2. **Preview is optional:** Choices without a `preview` field return `None` — no error, no empty string display.

3. **Low fantasy has previews:** The `low_fantasy` genre pack's faction and origin scenes have preview text for all mechanically significant choices.

4. **Client displays preview:** When a player requests more info on a choice (mechanism TBD — ?, hover, expand), the preview text is shown without replacing the atmospheric text.

## Assumptions

- Manual authoring of preview text is acceptable — there are typically 3-5 choices per scene, 4-6 scenes per genre pack
- Preview text is static (authored once), not dynamically generated from mechanical_effects
- The choice model in `CharCreationScene` either has `extra="allow"` or can accept a new optional field without breaking existing YAML
