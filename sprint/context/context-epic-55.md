# Epic 55: Illustrated Book Polish

## Overview

Pre-generated decorative assets that transform narrative output from "chat app" to "illustrated storybook." Two complementary features — illuminated drop capitals for dramatic scene openers, and genre-themed dinkus ornaments for scene breaks — ship as static assets in genre packs, not generated at runtime. Governed by the diamonds-and-coal principle: drop caps are diamonds (rare, high-impact), dinkuses are structured coal (more frequent but still gated).

**Priority:** P2
**Repo:** sq-2
**Stories:** 2 (8 points)

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **design-drop-caps.md** (`docs/design-drop-caps.md`) | Full design spec — asset format, triggers, rendering, data flow, CSS |
| **design-dinkus-ornaments.md** (`docs/design-dinkus-ornaments.md`) | Full design spec — weight tiers, genre visuals, seals, fallback chain |
| **ADR: Illustrated Book TUI** (`docs/adr-illustrated-book-tui.md`) | Foundational decision — images inline with narrative, float patterns |
| **ADR: Diamonds and Coal** (`docs/adr-diamonds-and-coal.md`) | Guiding principle — detail signals importance, match visual weight to narrative weight |
| **ADR: Scene Interpreter** (`docs/adr-scene-interpreter.md`) | SceneInterpreter pattern-matching rules that feed trigger detection |
| **SOUL.md** (`SOUL.md`) | Diamonds and Coal principle, Cut the Dull Bits |

## Background

### The Problem

The game's narrative output currently renders as uniform text blocks in the PySide6 NarrativeView. Scene illustrations float inline (per ADR: Illustrated Book TUI), but the text itself has no typographic hierarchy. Every scene opening, every transition, every quiet moment looks identical. The result feels like a chat log, not a book.

### The Vision

Illustrated books use two key typographic devices to create rhythm: **decorated initials** (illuminated capitals at chapter/scene openings) and **ornamental dividers** (dinkuses between sections). These are centuries-old conventions that readers instinctively understand — the drop cap says "something new begins," the dinkus says "a breath between moments."

### Why Pre-Generated

The SOUL.md principle "Cost Scales with Drama" applies to asset generation too. Drop caps and dinkuses are decorative — they don't carry narrative information. Generating them at runtime would add latency for zero narrative value. Pre-generating them as genre pack assets means:

1. Zero runtime cost (file read, not Flux inference)
2. Consistent quality (curated, not random)
3. Genre identity (each pack has its own visual language)
4. Instant display (no shimmer placeholder needed)

### Why Gated

SOUL.md's "Diamonds and Coal" principle: detail signals importance. If every paragraph gets a drop cap, players stop noticing them. The SceneInterpreter already classifies narrative moments — we piggyback on that classification to decide when a moment deserves visual emphasis.

## Technical Architecture

### Component Flow

```
Narrator output
    │
    ▼
SceneInterpreter (existing — classifies moment type)
    │
    ▼
DropCapResolver (new) ──── fires on diamond moments, cooldown 5
    │                      adds tag: "drop_cap:T"
    │
    ▼
DinkusResolver (new) ──── fires on scene breaks NOT claimed by drop cap
    │                      adds tag: "dinkus:medium"
    │                      cooldown 2
    ▼
NarrationSegment.tags (existing field — set[str])
    │
    ▼
NarrativeView.appendMarkdown() (existing — extend to check tags)
    ├── drop_cap tag → inject float-left <img>, hide first letter
    └── dinkus tag → inject centered <div class="dinkus"> before block
```

### Key Files

| File | Role | Change Type |
|------|------|-------------|
| `sidequest/scene_interpreter.py` | Existing moment classifier | Extend with resolver calls |
| `sidequest/client/narrative_view.py` | HTML/CSS renderer | Extend appendMarkdown for tags |
| `sidequest/game/narration_segment.py` | NarrationSegment model | No changes (tags field exists) |
| `sidequest/genre/models.py` | GenreTheme, VisualStyle | No model changes (extra="allow") |
| `sidequest/ui/theme.py` | CSS generation | Add drop-cap and dinkus styles |
| `genre_packs/*/assets/drop_caps/` | Letter images | New directory, new assets |
| `genre_packs/*/assets/dinkus/` | Ornament images | New directory, new assets |
| `genre_packs/*/theme.yaml` | Genre config | Add drop_caps and dinkus blocks |

### Asset Pipeline

One batch generation recipe per genre:
- 26 drop cap PNGs (A-Z, 200×200px, transparent)
- 3 dinkus PNGs (light ~600×40, medium ~600×60, heavy up to ~200×200 for seals)
- Total: 29 assets per genre, generated via Flux with genre's `VisualStyle.positive_suffix`
- Directory structure supports multiple variants per letter (V1 ships one)

### Genre-Specific Heavy Dinkus (Seals)

The heavy-weight dinkus is not a divider — it's an emblem of authority:
- **low_fantasy:** Wax seal with house crest
- **elemental_harmony:** Imperial hanko stamp (red seal)
- **neon_dystopia:** Corporate holographic logo
- **mutant_wasteland:** Hot-branded faction mark on rusted metal

### Fallback Chains

**Drop caps:** World asset → Genre asset → skip (no fallback — either it exists or no drop cap)

**Dinkus:** World asset → Genre asset → Unicode glyph from theme.yaml → default `— ✦ —`

## Cross-Epic Dependencies

**Depends on:**
- Epic 35 (Scene Interpreter) — provides the moment classification that triggers both resolvers
- ADR: Illustrated Book TUI — establishes the float-left inline image pattern reused for drop caps

**Depended on by:**
- None currently — this is visual polish with no downstream dependencies
