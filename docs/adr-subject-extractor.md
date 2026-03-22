# ADR: Subject Extractor — LLM-Powered Narrative-to-Visual Prompt Filter

**Status:** Accepted
**Date:** 2026-03-21 (retrospective)

## Context

The narrator produces literary prose: "Aldric's heart hammered as the ancient door groaned open, revealing a cavern aglow with bioluminescent fungi." An image generator needs a painter's brief: "vast underground cavern, bioluminescent fungi on walls and ceiling, stone doorway in foreground, blue-green glow."

Direct use of narrative text as image prompts produces poor results — emotional language, metaphors, and character introspection confuse the diffusion model. A translation layer is needed.

## Decision

**A `SubjectExtractor` uses Claude CLI to translate narrative prose into concise visual descriptions suitable for image generation. It enforces length limits (~70 CLIP tokens), strips mechanical notation (HP, dice), and validates output against allowed tag/mood enums.**

### Pipeline Position

```
Narrator response (literary prose)
  → SubjectExtractor (claude -p, ~3-5s)
  → Visual prompt (painter's brief, <350 chars)
  → SceneCache key check
  → Renderer (SDXL/Flux)
```

### Why a Second LLM Call?

This adds 3-5s latency to the render pipeline. Three alternatives were considered:

1. **Regex extraction:** Too brittle for literary prose. Can't distinguish "the cave glowed" from "hope glowed in her eyes."
2. **Prompt engineering the narrator:** Asking the narrator to output both prose AND visual descriptions in one response degrades narrative quality. The narrator should focus on storytelling.
3. **CLIP-based extraction:** Would require a local CLIP model and produces embeddings, not text prompts. Adds model management complexity.

The LLM call is justified because image generation already takes 5-15s. The extraction adds 3-5s to a 5-15s pipeline — a 30% increase, not a 10x increase. And image generation runs in the background (see `adr-background-first-pipeline.md`), so the player never waits.

### Constraints

| Constraint | Value | Rationale |
|-----------|-------|-----------|
| Max subject length | 350 chars (~70 CLIP tokens) | SDXL's CLIP encoder truncates beyond this |
| Timeout | 30s | Generous — typical extraction is 3-5s |
| On failure | Return None | Caller skips image generation for this beat |

### System Prompt Rules

- Describe what a painter would see, not what a character feels
- No emotions, no metaphors, no abstract concepts
- Include lighting, composition, and spatial relationships
- Strip all game mechanics (HP values, dice rolls, skill checks)

## Implementation

`sidequest/media/subject_extractor.py` — `SubjectExtractor` class
