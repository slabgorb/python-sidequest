# ADR: Drama-Aware Narrative Delivery — Three-Mode Text Reveal

**Status:** Accepted
**Date:** 2026-03-21 (retrospective)

## Context

Text appearing instantly on screen feels cheap during climactic moments. Text streaming word-by-word during mundane travel feels slow. A tabletop DM naturally adjusts delivery — pausing before a reveal, rushing through combat callouts, savoring a dramatic monologue. The TUI should do the same.

The `drama_weight` signal from the tension tracker (see `adr-dual-track-tension-model.md`) provides a continuous 0.0–1.0 measure of narrative intensity. This ADR defines how that signal controls text presentation.

## Decision

**`NarrativeDelivery` maps `drama_weight` to one of three delivery modes that control how narrator text appears in the TUI.**

### Mode Selection

| Mode | drama_weight | Behavior | Use Case |
|------|-------------|----------|----------|
| INSTANT | < 0.30 | Full text appears at once | Calm exploration, inventory, travel |
| SENTENCE | 0.30–0.70 | Text reveals sentence-by-sentence | Rising tension, NPC encounters, mystery |
| STREAMING | > 0.70 | Text streams word-by-word | Combat climax, boss reveals, death saves |

### Timing

| Mode | Delay |
|------|-------|
| SENTENCE | 0.4s between sentences |
| STREAMING | 0.03–0.07s between words (randomized for natural feel) |

The randomized streaming delay prevents the mechanical feel of fixed-interval typewriter effects. The variance is small enough to be subliminal but enough to feel organic.

## Alternatives Considered

**Always stream:** Tedious for routine turns. Players would skip text constantly.

**Player-controlled speed:** Adds UI complexity. The whole point is that the system mirrors a good DM's instinctive pacing.

**Two modes (instant/stream):** Tested during playtesting. The jump from instant to word-by-word was jarring. SENTENCE mode provides a middle ground that handles most encounters.

## SOUL.md Alignment

> **Cost Scales with Drama.** Computational effort should follow narrative weight.

Text delivery is the simplest embodiment of this principle — zero effort for quiet moments, maximum attention for dramatic ones.

## Implementation

`sidequest/ui/delivery.py` — `NarrativeDelivery` class
