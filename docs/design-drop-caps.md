# Design Spec: Illuminated Drop Capitals

**Status:** Draft
**Date:** 2026-03-23
**Related:** adr-illustrated-book-tui.md, design-dinkus-ornaments.md

## Overview

Pre-generated decorative initial letters displayed at the start of dramatic
narration moments. Each genre pack ships a full alphabet (A-Z) in its own
visual style. Directory structure supports multiple variants per letter;
V1 ships one variant each.

Drop caps are **diamonds** — reserved for moments of narrative weight. If every
paragraph gets one, they become wallpaper and lose all impact.

## Genre Visual Language

| Genre | Style | Art Direction |
|-------|-------|--------------|
| **low_fantasy** | Illuminated manuscript | Gold leaf borders, vine tendrils, parchment texture |
| **elemental_harmony** | Brush-stroke calligraphy | Ink wash, cherry blossom accents, washi paper texture |
| **neon_dystopia** | Glitch-art neon | Scanline artifacts, chromatic aberration, holographic glow |
| **mutant_wasteland** | Weathered stencil | Spray paint on concrete, rust stains, radiation motifs |

## Asset Structure

```
genre_packs/{genre}/assets/drop_caps/
  A.png        # 200x200px, transparent PNG
  A_2.png      # optional variant (V2+)
  A_3.png      # optional variant (V2+)
  B.png
  ...
  Z.png

genre_packs/{genre}/worlds/{world}/assets/drop_caps/
  A.png        # world-level override (optional)
```

- **200x200px**, transparent background, optimized for dark surfaces
- V1: 26 images per genre (one per letter)
- Resolver picks randomly if multiple variants exist, falls back to single

## Triggers (Diamond Moments Only)

| Trigger | Why It's a Diamond |
|---------|-------------------|
| **Session open** | First narration of a game session — "Once upon a time" |
| **New location** | SceneInterpreter `_LOCATION_PATTERNS` fires — player crossed a threshold |
| **Combat initiation** | `_COMBAT_PATTERNS` fires for the first time in a sequence |
| **Major NPC introduction** | First portrait render of a named NPC |

**Cooldown:** Minimum 5 narration blocks between drop caps. Non-negotiable.

**Mutual exclusion with dinkus:** If a drop cap fires, no dinkus on that block.
Drop cap always wins.

## Rendering

```
┌──────────────────────────────────┐
│ ┌─────┐                         │
│ │     │ he forest opened before  │
│ │  T  │ them like a wound in     │
│ │     │ the earth, dark and      │
│ └─────┘ breathing. Ancient oaks  │
│ pressed their canopy low...      │
└──────────────────────────────────┘
```

### CSS

```css
.drop-cap-block img {
  float: left;
  width: 80px;
  height: 80px;
  margin: 0 12px 4px 0;
}
```

Uses the same float-left pattern as `scene-image.float-left` in NarrativeView.

### HTML (injected by NarrativeView)

```html
<div class="narration-block drop-cap-block">
  <img src="file:///path/to/genre_packs/low_fantasy/assets/drop_caps/T.png"
       alt="T" />
  <p><span class="visually-hidden">T</span>he forest opened before them...</p>
</div>
```

The first letter is visually hidden (not removed) so copy-paste and screen
readers get the full text.

## Data Flow

```
Narrator output
    |
SceneInterpreter (existing — classifies moment type)
    |
DropCapResolver (new)
    |- Is this a diamond moment? (trigger match)
    |- Cooldown passed? (>= 5 blocks since last)
    |- What's the first letter?
    |- Does the genre pack have this letter asset?
    |
NarrationSegment.tags.add("drop_cap:T")
    |
NarrativeView.appendMarkdown()
    |- Checks for drop_cap tag
    |- Injects float-left <img>
    |- Visually hides first letter of text
```

## Configuration

In `theme.yaml` per genre pack:

```yaml
drop_caps:
  enabled: true
  cooldown: 5
  triggers:
    - session_open
    - location_change
    - combat_start
    - major_npc
```

## Integration Points

- **NarrationSegment.tags** (`set[str]`): Already exists. Add `drop_cap:T`. Zero model changes.
- **SceneInterpreter**: Already classifies location changes, combat, portraits.
- **GenreTheme** (`extra="allow"`): Accepts `drop_caps` config without model changes.
- **NarrativeView**: Extend `appendMarkdown()` to check for tag and inject image.
- **Asset resolution**: Check world → genre → skip (no fallback — drop caps either
  exist or they don't. No ASCII substitution.)

## Accessibility

- Drop cap images: `alt="T"` (just the letter)
- First letter in text: visually hidden via CSS, present in DOM
- Copy-paste: full text preserved
- Screen readers: read the alt, then the full text naturally

## Generation

Batch-generated with Flux using genre `VisualStyle.positive_suffix` for style
consistency.

```bash
just generate-book-assets {genre}   # generates drop caps + dinkuses
```

26 drop cap letters + 3 dinkus weights = 29 assets per genre.

## Not in Scope

- Runtime generation of letters (defeats pre-gen intent)
- Animated drop caps (cognitive overload)
- Drop caps in whisper blocks (whispers have their own visual identity)
- Multiple variants per letter (V1 — structure supports it, generate later)
