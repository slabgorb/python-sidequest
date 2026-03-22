# ADR: Beat Filter — Heuristic Image Generation Gating

**Status:** Accepted
**Date:** 2026-03-21 (retrospective)

## Context

Not every narrative beat deserves an image. "You check your inventory" doesn't need a rendering. "A massive dragon crashes through the cathedral ceiling" does. Generating images for every turn wastes GPU time and floods the TUI with irrelevant pictures — violating the Diamonds and Coal principle.

The scene interpreter (see `adr-scene-interpreter.md`) determines WHAT to render. The beat filter determines WHETHER to render at all.

## Decision

**A `should_generate()` function uses heuristics to gate image generation. It runs before the scene interpreter and short-circuits the entire render pipeline for unworthy beats.**

### Rules

| Condition | Decision | Rationale |
|-----------|----------|-----------|
| Location change | Always generate | New environment = new visual context |
| Combat initiation | Always generate | Combat is visually dramatic |
| Significant NPC introduction | Generate | New character = visual identity needed |
| Inventory/mundane action | Skip | No visual interest |
| Dialogue-heavy (>50% quoted speech) | Skip | Talking heads don't benefit from images |

### Why Heuristics, Not LLM

Same reasoning as the scene interpreter: speed and determinism. The beat filter runs on every single turn. It must be <1ms. An LLM call to ask "should I draw this?" would cost more than just drawing it.

### Why 50% Dialogue Threshold

Playtesting showed that scenes with significant dialogue mixed with action (e.g., "The king stood and pointed his sword at you. 'You dare enter my throne room?'") benefit from images. Pure dialogue scenes ("'How much?' 'Ten gold.' 'Five.' 'Eight.' 'Done.'") do not. 50% is the empirical sweet spot.

## SOUL.md Alignment

> **Diamonds and Coal.** Detail signals importance. If the AI lavishes description on a minor character, players will treat them as significant.

Images are the strongest signal of importance. The beat filter ensures we only "lavish" images on moments that deserve them.

## Implementation

`sidequest/renderer/beat_filter.py` — `should_generate()` function
