# Design Spec: Genre-Themed Dinkus Ornaments

**Status:** Draft
**Date:** 2026-03-23
**Related:** adr-illustrated-book-tui.md, design-drop-caps.md (forthcoming)

## Overview

Pre-generated decorative scene-break ornaments ("dinkuses") displayed between
narration blocks at narrative transition points. Each genre pack ships its own
visual set, with world-level overrides. Three weight tiers convey the magnitude
of the transition.

Dinkuses are **coal, not diamonds** — more frequent than drop caps, but still
gated. They mark scene shifts, not every paragraph. A dinkus and a drop cap
never appear together; the drop cap outranks.

## Weight Tiers

| Weight | Purpose | Visual Intensity |
|--------|---------|-----------------|
| **light** | Brief pause, same scene — time skip, mood shift | Subtle, minimal |
| **medium** | Standard scene break — new location or POV | Clear but not loud |
| **heavy** | Major transition — act break, revelation aftermath | A seal of authority |

## Genre Visual Direction

### low_fantasy
- **Light:** Simple horizontal ink flourish, single quill stroke
- **Medium:** Intertwined vine with oak leaf or acorn at center, ink on parchment
- **Heavy:** Wax seal with a house crest — cracked, aged, stamped with authority

### elemental_harmony
- **Light:** Single flowing sumi-e brushstroke, barely there
- **Medium:** Ink brushstroke flourish with trailing cherry blossom petals
- **Heavy:** Imperial hanko seal — red stamp, formal, a decree between scenes

### neon_dystopia
- **Light:** Faint circuit trace, barely glowing
- **Medium:** Full circuit board trace with glowing geometric center node
- **Heavy:** Corporate holographic logo/seal — official, cold, authoritative

### mutant_wasteland
- **Light:** A single hairline crack across scorched earth
- **Medium:** Cracked ground with bioluminescent mushroom pushing through
- **Heavy:** Hot-branded faction mark seared into rusted metal

## World Overrides

Worlds can override any weight. burning_peace (elemental_harmony) might use
ukiyo-e wave ornaments and a shogunate mon seal instead of the genre defaults.

## Asset Structure

```
genre_packs/{genre}/assets/dinkus/
  light.png       # ~600x40px, transparent
  medium.png      # ~600x60px, transparent
  heavy.png       # ~600x80px, transparent (seal/stamp can be taller)

genre_packs/{genre}/worlds/{world}/assets/dinkus/
  heavy.png       # override only what differs
```

All transparent PNG, optimized for dark backgrounds.

Heavy-weight images (seals/stamps) can be taller and more square — up to
~200x200px — since they function as emblems, not just lines.

## Configuration

In `theme.yaml` per genre pack:

```yaml
dinkus:
  enabled: true
  default_weight: "medium"
  opacity: 0.5        # recede, don't compete with text
  spacing: 24          # px above and below
```

## Triggers

Dinkuses fire when the narrative transitions but a drop cap does NOT fire.
The DropCapResolver runs first; if it claims the moment, no dinkus.

| Trigger | Weight |
|---------|--------|
| Location change (no drop cap) | medium |
| Time skip within scene | light |
| POV shift between characters | light |
| Mood transition (tension <-> calm) | light |
| Major plot beat / act break | heavy |
| Narrator outputs `---` or `***` | medium (replace the markdown rule) |

**Cooldown:** Minimum 2 narration blocks between dinkuses. Lighter than drop
cap cooldown (5) because dinkuses are meant to be more frequent.

## Rendering

### CSS

```css
.dinkus {
  text-align: center;
  margin: 24px 0;
  opacity: 0.5;
  user-select: none;
}
.dinkus img {
  max-width: 60%;
  height: auto;
}
```

### HTML (injected by NarrativeView)

```html
<div class="dinkus">
  <img src="file:///path/to/genre_packs/low_fantasy/assets/dinkus/medium.png"
       alt="scene break" />
</div>
```

## Fallback Chain

1. World-specific asset (`worlds/{world}/assets/dinkus/{weight}.png`)
2. Genre-level asset (`assets/dinkus/{weight}.png`)
3. Unicode glyph from `theme.yaml → dinkus.glyph` (e.g., `"-- * --"`)
4. Default: `— * —` in accent color

Every genre gets something. Art-equipped packs get the full experience.

## Integration Points

- **NarrationSegment.tags:** Add `dinkus:medium` (or light/heavy). Zero model changes.
- **SceneInterpreter:** Already detects location changes, combat starts. Extend with
  a `DinkusResolver` that runs after `DropCapResolver`.
- **NarrativeView.appendMarkdown():** Check for dinkus tag, inject `<div class="dinkus">`
  before the narration block.
- **Asset resolution:** Same loader pattern as drop caps — check world, then genre,
  then fallback.

## Generation

Batch-generated alongside drop caps using Flux with genre `VisualStyle.positive_suffix`
for style consistency.

```bash
just generate-book-assets {genre}   # generates drop caps + dinkuses
```

Per genre: 3 dinkus images + 26 drop cap letters = 29 total assets.

## Relationship to Drop Caps

| | Drop Cap | Dinkus |
|---|---------|--------|
| **Frequency** | Rare (cooldown 5) | Moderate (cooldown 2) |
| **Purpose** | Open a scene | Close/transition a scene |
| **Visual weight** | Heavy — first thing you see | Light — recedes into rhythm |
| **Mutual exclusion** | Drop cap wins | Dinkus yields |
| **Opacity** | 1.0 (full) | 0.5 (subdued) |

They are rhythm section and soloist. The dinkus closes, the drop cap opens.
Together they create the feeling of turning a page.

## Not in Scope

- Animated dinkuses (no motion — these are print-inspired)
- Per-NPC or per-faction dinkuses (faction seals are tempting but scope creep)
- Dinkuses in whisper blocks (whispers have their own visual identity)
