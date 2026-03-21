# ADR: Attention-Aware Prompt Assembly Zones

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

LLMs have uneven attention across long prompts. Research shows a "lost in the middle" effect — content at the beginning and end of a prompt gets more attention than content in the middle (the "attention valley"). A system prompt with 2000+ tokens of game state, lore, rules, and character data will inevitably have some content in the valley.

The question is: which content lands in the valley? If critical rules end up there, agents may violate them. If irrelevant lore ends up at the edges, we're wasting high-attention positions.

## Decision

**The `GamePromptComposer` assigns every prompt section to one of three zones: EARLY, VALLEY, or LATE. Sections are assembled in zone order, placing the most important content where attention is highest.**

### Zone Definitions

| Zone | Position | Attention | Content Type |
|------|----------|-----------|-------------|
| **EARLY** | Top of prompt | High | Identity, SOUL principles, critical rules |
| **VALLEY** | Middle | Low | Lore, game state, character details, context |
| **LATE** | End of prompt | High | Self-check, before-you-respond, user input |

### Section Model

```python
class PromptSection:
    name: str                    # e.g., "soul_principles", "lore", "game_state"
    category: SectionCategory    # SOUL, GENRE, GAME_STATE, etc.
    zone: SectionZone            # EARLY, VALLEY, LATE
    content: str                 # The actual text
    source: str                  # Where it came from (for debugging)
```

### Assembly Order

```
[EARLY ZONE — high attention]
  1. Agent identity / role
  2. SOUL.md principles
  3. Critical rules
  4. Firm rules
  5. Genre tone / prompts

[VALLEY ZONE — low attention]
  6. Lore content (static or RAG-retrieved)
  7. Game state (location, NPCs, quests)
  8. Character context (stats, inventory)
  9. Coherence rules

[LATE ZONE — high attention]
  10. Before-you-respond self-check
  11. THE TEST (agency verification)
  12. User input / player action
```

### Why This Ordering

- **SOUL principles in EARLY**: These are the behavioral constitution. Every response should be shaped by them.
- **Lore in VALLEY**: Lore is reference material — agents consult it when relevant but don't need it front-of-mind. RAG retrieval (see ADR: RAG Lore Retrieval) further reduces valley content to only relevant fragments.
- **THE TEST in LATE**: The final instruction before generation. "If your response includes the player character DOING something they didn't ask to do, it's WRONG." This is the last thing the model reads before writing.
- **User input at LATE**: The model generates immediately after reading the player's action, keeping it maximally salient.

### Configurable Prompt Weighting

Genre packs can adjust section weights via `prompts.yaml`:

```yaml
prompt_weights:
  soul_principles: 1.0
  lore: 0.8
  game_state: 1.0
```

This allows packs to signal relative importance of sections, which the composer uses for ordering within zones and for RAG token budget allocation.

## Consequences

**Positive:**
- Critical behavioral rules get maximum attention
- Lore and state fill the valley where lower attention is acceptable
- THE TEST as the final pre-generation instruction maximizes agency compliance
- Quantifiable — the heatmap tool can visualize token attention across zones
- Composable — new sections (RAG fragments, trope context, topology) slot into the right zone

**Negative:**
- Assumes the "lost in the middle" effect applies to Claude — research was primarily on other models. Empirically, it does seem to help.
- Zone assignment is a judgment call — not all content has an obvious zone
- Adding more EARLY content pushes the valley start further in, potentially reducing high-attention space
