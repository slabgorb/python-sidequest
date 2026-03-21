# ADR: Multi-Track Progression — Milestones, Affinities, and Item Evolution

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Traditional RPG progression (kill monsters → gain XP → level up) doesn't fit a narrative-first game. SideQuest rewards storytelling, exploration, and character development — not grinding. The progression system needs to:

1. Reward narrative engagement, not combat farming
2. Feel genre-appropriate (configurable per genre pack)
3. Track multiple dimensions of growth (not just "level")
4. Connect to the Diamonds and Coal principle (items evolve with the story)

## Decision

**Progression uses four independent tracks, all defined in the genre pack's `progression.yaml`. Each track advances through different mechanisms and produces different rewards.**

### Track 1: Milestone-Based Leveling

Milestones are narrative events that advance the character toward level-up:

```python
def record_milestone(character, category, justification, genre_pack):
    # Validates category against genre_pack.milestone_categories
    # Appends "category:justification" to character.progression.milestones
    # Increments milestone_count
```

When `milestone_count >= genre_pack.milestones_per_level`, the character levels up:
- Level increments
- `max_hp` scales (genre pack defines scaling formula)
- Milestone count resets (with rollover)

**Milestone categories** are genre-defined:
```yaml
milestone_categories:
  - combat        # Survived a significant battle
  - discovery     # Found something important
  - social        # Changed an NPC relationship
  - quest         # Completed a quest objective
  - lore          # Uncovered world secrets
```

The world_state agent decides when to record milestones based on narrative significance. This is subjective by design — the AI judges what's milestone-worthy, just like a human DM would.

### Track 2: Affinity Tiers

Affinities represent growing mastery in specific areas, independent of level:

```yaml
affinities:
  - name: "Blade"
    description: "Mastery of edged weapons"
    triggers: ["sword", "dagger", "cut", "slash"]
    tier_thresholds: [5, 15, 30]    # Progress needed per tier
    tier_narration_hints:
      - "Your strikes have a raw, untrained ferocity"
      - "Your blade work shows disciplined form"
      - "Your sword is an extension of your will"
```

Tiers: `Unawakened (0) → Novice (1) → Adept (2) → Master (3)`

Affinities progress when the game detects relevant activity (keywords in narrative, combat actions). Tier-up events produce narrative flavor from `tier_narration_hints`.

### Track 3: Item Evolution (Coal → Diamond → Named)

Items evolve based on their `narrative_weight`:

| Phase | Trigger | Effect |
|-------|---------|--------|
| **Naming** | `narrative_weight >= naming_threshold` | Item gains a proper name, lore entry |
| **Power-up** | `narrative_weight >= power_up_threshold` | `power_level` increments, new lore |

```yaml
item_evolution:
  naming_threshold: 0.5     # Items above this get named
  power_up_threshold: 0.7   # Items above this gain power
```

A wooden sword that becomes important to the story gradually transforms into "Splinter, the blade that bit a troll." This is the Diamonds and Coal principle applied to progression — items earn detail through narrative engagement.

### Track 4: Wealth Tiers

```yaml
wealth_tiers:
  - max_gold: 10
    label: "Penniless"
  - max_gold: 50
    label: "Of modest means"
  - max_gold: 200
    label: "Comfortable"
  - max_gold: null    # Uncapped
    label: "Wealthy"
```

The `wealth_descriptor()` function converts raw gold into a narrative label that agents use instead of exact numbers.

### Journey Summary

At session end, `generate_journey_summary()` produces a deterministic recap:

```
During this session:
- Your Blade affinity grew to Adept tier
- You earned a milestone: discovery — the hidden shrine
- Splinter gained power, crackling with faint energy
- You reached level 4!
```

This summary is human-readable and can be injected into the "Previously On..." recap for the next session.

## Consequences

**Positive:**
- Progression rewards narrative engagement, not grinding
- Four independent tracks provide varied sense of growth
- All configurable per genre pack — each genre defines what matters
- Item evolution connects progression to Diamonds and Coal
- Wealth tiers give agents narrative labels, not numbers
- Journey summary provides session-end satisfaction

**Negative:**
- Milestone recording depends on world_state agent judgment — subjective and potentially inconsistent
- Affinity triggers via keywords are crude — "I cut the rope" might advance Blade affinity incorrectly
- Four tracks means four things to balance per genre pack
- Item evolution thresholds are somewhat arbitrary
- No mechanism for de-leveling or power loss (may be needed for some genres)
