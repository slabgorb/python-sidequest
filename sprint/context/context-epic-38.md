# Epic 38: Render Pipeline Fixes

## Overview

Art routing, beat filter, and image timing bugs surfaced during the Discord debug session on 2026-03-22. The render pipeline was producing images that were too aggressive (rendering when it shouldn't), mis-timed (appearing after narration instead of alongside it), genre-biased (genre prefix overwhelming character descriptions), and poorly distilled (narrative prose passed raw to Flux instead of visual descriptions).

Stories 38-1 through 38-5, 38-7, and 38-9 are complete. Two remain: tactical map quality (38-6, P3) and scene interpreter distillation (38-8, P1).

**Priority:** P1 (38-8), P3 (38-6)
**Repo:** sidequest
**Stories remaining:** 2 (6 points)

## Background

### The Problem

The render pipeline — SceneInterpreter → PromptComposer → RenderQueue → FluxWorker — was built correctly in isolation but produced poor results when wired to live narrator output. Three root causes:

1. **Genre art style bleeding:** `VisualStyle.positive_suffix` (e.g., "gritty low-fantasy medieval art") was prepended to ALL tiers, including Flux tactical maps and portraits. The genre atmosphere overwhelmed character-specific details. Fixed in 38-1 and 38-5.

2. **Beat filter too permissive:** Default-allow meant images fired on inventory checks, meta actions, and dialogue-heavy turns. Fixed in 38-2 with explicit allow patterns.

3. **Scene interpreter passes prose, not visuals:** The core remaining issue. SceneInterpreter extracts a subject sentence from narrator output, but that sentence still contains dialogue fragments, literary abstractions, and emotional language that Flux cannot render. The `SubjectExtractor` (LLM-based) exists but is optional and not always invoked. When it IS invoked, the result is cleaner but still not purely visual. Story 38-8 addresses this.

### What's Been Fixed

| Story | Fix | Status |
|-------|-----|--------|
| 38-1 | Stop prepending genre prefix to Flux/tactical tiers | Done |
| 38-2 | Beat filter default-deny with explicit allow patterns | Done |
| 38-3 | TEXT_OVERLAY tier for documents and notices | Done |
| 38-4 | Render with narration not after; clear stale images | Done |
| 38-5 | Genre art style bias — character descriptions overwhelmed | Done |
| 38-7 | Visual map rendering — fog of war, world slug cartography | Done |
| 38-9 | Flip render priority to Flux-first for all tiers | Done |

## Technical Architecture

### Render Pipeline Data Flow

```
Narrator output (3-8 sentences of prose + dialogue)
    │
    ▼
[Beat Filter] — should_generate(text) → SKIP if unworthy
    │
    ▼
[SceneInterpreter] — interpret(narrative, state)
    │ ├── Pattern matching: location, combat, portrait, atmosphere, magic, document
    │ ├── Subject extraction: regex-based cleanup (strip mechanics, extract noun phrases)
    │ └── Optional: SubjectExtractor (LLM via claude -p, Sonnet)
    │
    ▼
StageCue {tier, subject, mood, location, characters, tags}
    │
    ▼
[PromptComposer] — compose(cue, style)
    │ ├── Token budget: 512 tokens (T5-XXL limit)
    │ ├── Tier prefix (e.g., "top-down tactical map...")
    │ └── Genre style suffix from visual_style.positive_suffix
    │
    ▼
[RenderQueue] — async background processing, stale cue filtering
    │
    ▼
[FluxWorker] — subprocess, JSON-line protocol, tier-specific configs
    │
    ▼
Image PNG → TUI inline display
```

### Key Files

| File | Role |
|------|------|
| `sidequest/scene_interpreter.py` | Narrative → StageCue pattern matching |
| `sidequest/media/subject_extractor.py` | LLM-based visual distillation |
| `sidequest/media/prompt_composer.py` | Token-aware prompt assembly |
| `sidequest/media/workers/flux_worker.py` | Flux subprocess worker |
| `sidequest/renderer/queue.py` | Async render queue + stale filtering |
| `sidequest/renderer/beat_filter.py` | Render gating heuristics |
| `sidequest/renderer/models.py` | RenderTier, StageCue, RenderResult |

### Tier Configurations

| Tier | Model | Steps | Resolution | Use |
|------|-------|-------|-----------|-----|
| TACTICAL_SKETCH | schnell | 4 | 768×768 | Combat maps |
| TEXT_OVERLAY | schnell | 4 | 768×512 | Documents, notices |
| LANDSCAPE | dev | 28 | 1024×1024 | Scenic establishing shots |
| PORTRAIT | dev | 28 | 1024×1024 | Character portraits |
| CARTOGRAPHY | dev | 28 | 1024×1024 | World/region maps |

## Cross-Epic Dependencies

**Depends on:**
- Epic 35 (Scene Interpreter foundation) — provides pattern matching infrastructure
- ADR: Background-First Pipeline — async render queue architecture

**Depended on by:**
- Epic 55 (Illustrated Book Polish) — DropCapResolver piggybacks on SceneInterpreter classifications
