---
parent: 18-context.md
workflow: tdd
---
# Story 18-1: Visual identity feedback loop

## Business Context

When Flux renders a player character — a portrait, a combat scene, a dramatic moment — the visual details in that render should feed back into the character's description. Over multiple renders, the visual identity stabilizes: hair color, armor style, facial features become consistent because each render reinforces the description that feeds the next render.

Currently, character renders use whatever description exists in `Character.description` plus the narrator's prose. But the renders themselves produce visual details that aren't captured anywhere. A render might give a character striking silver hair — but the next render has no memory of that, so it might produce brown hair instead.

The feedback loop closes this gap: renders inform future renders.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/game/character.py` | Ensure `description` field can accumulate visual details; add `visual_description: str = ""` if not present |
| `sidequest/scene_interpreter.py` | After PORTRAIT render, extract visual details from the render prompt that produced the image |
| `sidequest/media/prompt_composer.py` | Include `visual_description` in PORTRAIT tier prompts |
| `sidequest/game/state.py` | Persist `visual_description` across sessions |

### Existing State

- `Character.description: str = ""` exists — currently set during character creation
- `PromptComposer` already includes character context in portrait prompts
- `StageCue` carries `characters: list[str]` for the party
- No feedback mechanism exists from render output back to character data

### Patterns to Follow

- **Append, don't replace:** Visual details accumulate. "Silver hair" from render 1 + "leather armor" from render 2 = combined description
- **Player override:** If a player corrects a visual detail ("she doesn't have red hair"), the correction takes priority. Store corrections separately from auto-captured details
- **Convergence goal:** After 3+ renders of the same character, visual descriptions should stabilize — same details reinforced, not contradicted

### What NOT to Touch

- `CharacterBuilder` — visual identity feedback happens post-creation, not during
- `FluxWorker` — the worker doesn't analyze its own output; extraction happens from the prompt/subject that produced the render
- Render pipeline timing — this is about data flow, not when images appear

## Scope Boundaries

**In scope:**
- `visual_description` field on Character (or use existing `description`)
- Visual detail extraction from PORTRAIT render prompts
- Visual description fed into future PromptComposer prompts for that character
- Player correction mechanism (text command to override a visual detail)
- Persistence of visual description across sessions

**Out of scope:**
- Image analysis (looking at the rendered PNG to extract details) — we extract from the prompt, not the image
- NPC visual identity (focus on player characters first)
- Visual description in non-PORTRAIT tiers (LANDSCAPE, TACTICAL_SKETCH don't need character detail feedback)

## AC Context

1. **Render prompts feed visual details back:** After a PORTRAIT render for character "Kael" with subject containing "silver-haired warrior in leather armor," the visual description "silver hair, leather armor" is appended to Kael's `visual_description`.

2. **Player corrections override:** After `visual_description` contains "red hair" from a render, a player correction "she doesn't have red hair, it's black" replaces "red hair" with "black hair" in the description.

3. **Visual description feeds future prompts:** When PromptComposer composes a PORTRAIT prompt for Kael, the composed prompt includes Kael's accumulated `visual_description` content.

4. **Convergence:** After 3+ PORTRAIT renders of the same character, the `visual_description` field contains a stable set of details that do not contradict each other. New renders add details but don't overwrite stable ones.

## Assumptions

- Visual detail extraction is text-based (from the render prompt/subject), not image-based (no vision model analyzing PNGs)
- The `description` field from character creation remains separate from the `visual_description` field accumulated from renders
- Player corrections are rare — most visual identity stabilizes naturally through render feedback
- The character save/load mechanism already handles arbitrary string fields on Character
