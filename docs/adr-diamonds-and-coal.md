# ADR: Diamonds and Coal — Narrative Weight as a First-Class Mechanic

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

In tabletop RPGs, a good DM signals importance through description depth. A magic sword gets a paragraph; a wooden spoon gets a word. Players learn to read these signals — lavish description means "pay attention." But AI doesn't naturally do this. Without guidance, an LLM will describe a tavern barmaid with the same detail as a secret villain, creating false Chekhov's guns everywhere.

This principle needed to be operationalized across multiple systems: narrative text, inventory display, image generation, and audio intensity.

## Decision

**`narrative_weight` (0.0–1.0) is a first-class field that controls detail depth across all output systems.** Items, scenes, and moments carry a weight that scales the computational and descriptive effort spent on them.

### Item System: Dual Representation

The inventory uses a two-tier structure that embodies coal vs diamond:

```python
class Inventory(BaseModel):
    items: list[Item] = []       # Diamonds — structured, detailed
    unstructured: list[str] = [] # Coal — bare strings, minimal overhead
    gold: int = 0
```

**Coal items** are bare strings in `unstructured`: `"rope"`, `"rations"`, `"torch"`. They cost zero tokens to describe. They exist but don't matter narratively.

**Diamond items** are full `Item` objects with `narrative_weight`, description, lore, rarity, and mechanical effects. The narrator formats them proportionally:

| narrative_weight | Formatting |
|-----------------|------------|
| < 0.3 | Name only |
| ≥ 0.3 | Name, description, lore, rarity — full detail |

### Coal-to-Diamond Promotion

When players show genuine interest in a minor item ("I examine the wooden spoon more closely"), `promote_item()` moves it from `unstructured` to `items`:

```python
def promote_item(inventory, name, *, catalog=None, **kwargs):
    # Remove from unstructured list
    # Create structured Item with default narrative_weight=0.3
    # Optionally resolve from genre pack's ItemCatalog for richer detail
```

This implements the SOUL.md principle: "if players take genuine interest in a minor character, promote them. Give them a name, a motive, a thread."

### Render Pipeline: Cost Scales with Drama

The scene interpreter assigns `RenderTier` based on narrative weight of the moment:

| Dramatic Moment | RenderTier | SDXL Steps | Resolution | Approx Time |
|----------------|------------|------------|------------|-------------|
| Pure dialogue | *no render* | 0 | — | 0s |
| Atmospheric mood | SCENE_ILLUSTRATION | 12 | 768×768 | ~3s |
| Combat initiation | TACTICAL_SKETCH | 10 | 512×512 | ~2s |
| Character introduction | PORTRAIT | 25 | 1024×1024 | ~8s |
| Location arrival | LANDSCAPE | 25 | 1024×1024 | ~8s |
| Map generation | CARTOGRAPHY | 28 (Flux) | 1024×1024 | ~45s |

Quiet moments are cheap. Dramatic moments earn the expensive renders.

### Audio Pipeline: Intensity-Weighted Variation

The AudioInterpreter's `intensity` field (0.0–1.0) maps to which music variations are eligible:

| Intensity | Eligible Variations | Rationale |
|-----------|-------------------|-----------|
| 0.0–0.3 | ambient, sparse | Quiet — minimal audio footprint |
| 0.3–0.6 | ambient, sparse, full | Standard play |
| 0.6–0.8 | full, tension_build, overture | High drama — earn the big arrangements |
| 0.8–1.0 | All variations | Climax — full orchestral treatment |

### Prompt Composer: Detail-Weight Rule

A coherence rule in the prompt composer instructs every agent:

> "Match description depth to narrative significance. Important moments get rich detail; routine actions stay brief."

This is the textual instruction that complements the mechanical `narrative_weight` field.

## Consequences

**Positive:**
- Players learn to read the AI's signals — detail = importance, just like tabletop
- Token budget is spent where it matters narratively
- GPU time is spent where it matters experientially
- Coal-to-diamond promotion lets the world respond to player interest organically
- Genre pack authors control item importance via `narrative_weight` in `ItemCatalogEntry`

**Negative:**
- Dual inventory representation adds complexity to the character model
- Promotion logic needs to handle edge cases (item already promoted, item not found)
- The 0.3 threshold for "diamond" formatting is somewhat arbitrary — may need tuning per genre
- LLM compliance with the detail-weight rule is probabilistic, not guaranteed
