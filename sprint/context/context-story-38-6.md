---
parent: context-epic-38.md
workflow: tdd
---
# Story 38-6: Tactical map quality — clearer position labels, readable layouts, legend

## Business Context

Tactical maps render during combat via the `TACTICAL_SKETCH` tier — Flux schnell at 4 steps, 768×768. The results are fast but low quality: position labels are illegible, character tokens blur together, and there's no legend to identify who is where. For a game where combat positioning matters, unreadable maps undermine the tactical experience.

This is a P3 polish story — combat works without it, but clearer maps make the tactical layer feel real rather than decorative.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/media/prompt_composer.py` | Revise `_TIER_PROMPT_PREFIX[TACTICAL_SKETCH]` for clarity and labeling |
| `sidequest/media/workers/flux_worker.py` | Consider upgrading TACTICAL_SKETCH to Flux dev (28 steps) for quality |
| `sidequest/media/flux_config.py` | Update tier config if model/steps change |
| `sidequest/scene_interpreter.py` | Improve `_extract_combat_subject()` to capture combatant names + positions explicitly |

### Current State

The tactical map prompt prefix is:
```
"simple top-down tactical map on grid paper, flat minimalist style, labeled position markers, square grid, token markers for characters, clean line art, boardgame diagram, no perspective, no shading, no detail"
```

Flux schnell at 4 steps produces a vague grid with illegible labels. The subject extraction for combat pulls action verbs and character names but doesn't structure them as positional data.

### Patterns to Follow

- **Tier config pattern:** Modify `TIER_CONFIGS["tactical_sketch"]` in flux_worker.py — model, steps, guidance, resolution
- **Prompt prefix pattern:** Keep prefix under token budget (512 total). Be specific about what Flux should render: grid lines, labeled tokens, directional indicators
- **Negative prompt:** Already includes "cluttered, messy composition" — consider adding "illegible text, blurry labels"

### What NOT to Touch

- `RenderQueue` or `BeatFilter` — rendering frequency is correct, only quality matters
- `StageCue` model — no field additions needed
- Other tiers — this is TACTICAL_SKETCH only

## Scope Boundaries

**In scope:**
- Revised tactical map prompt prefix for legibility
- Model/steps upgrade evaluation (schnell → dev trade-off: quality vs latency)
- Subject extraction improvement for combat positioning
- Negative prompt additions for text clarity
- Before/after comparison tests (visual, not automated)

**Out of scope:**
- Post-processing overlays (text rendered on top of image)
- HTML/SVG tactical maps (would bypass Flux entirely — different story)
- Fog of war (done in 38-7)
- Real-time map updates during combat rounds

## AC Context

1. **Revised prompt prefix produces readable maps:** Given a combat scene with 3 combatants, the TACTICAL_SKETCH render produces an image where distinct tokens are visible and spatially separated. Visual inspection — not an automated assertion.

2. **Subject extraction includes combatant names:** Given narrator text "Grimskar lunges at the kobold scout while Thalia prepares a spell," `_extract_combat_subject()` produces a subject containing both character names and their relative positions/actions.

3. **Negative prompt rejects illegible text:** The composed negative prompt for TACTICAL_SKETCH includes terms that discourage Flux from rendering blurry or unreadable text labels.

4. **Latency trade-off documented:** If upgrading from schnell (4 steps) to dev (28 steps), measure and document the latency increase on M3 Max. Combat maps need to appear within the narration flow — if dev takes >5 seconds, consider a middle ground (schnell at 8 steps, or dev with fewer steps).

5. **Legend or label convention:** Maps should use a consistent labeling convention — either initial letters (G for Grimskar, K for Kobold) or numbered tokens with a text legend below the image.

## Assumptions

- Flux dev produces meaningfully better tactical maps than schnell at 4 steps (needs validation)
- The 512-token T5-XXL budget is sufficient for an improved prompt prefix + combat subject + style suffix
- Players accept a latency increase (from ~1s to ~4s) if the map quality is substantially better
- Post-processing text overlays are out of scope — if Flux can't render readable labels natively, this story documents that limitation for a future HTML-overlay story
