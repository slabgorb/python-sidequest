---
parent: context-epic-55.md
workflow: tdd
---

# Story 55-2: Genre-themed dinkus ornaments — scene-break images with weight tiers

## Business Context

Scene transitions in the narrative panel currently have no visual marker — one paragraph ends, another begins, and the player has no cue that time, place, or mood shifted. Dinkus ornaments are decorative scene-break dividers placed between narration blocks at transition points. Three weight tiers (light, medium, heavy) convey the magnitude of the transition, with the heavy tier functioning as a genre-specific seal or emblem (imperial hanko, wax crest, corporate hologram, branded metal).

This is the "structured coal" half of the illustrated book polish — more frequent than drop caps, but still gated. Dinkuses create reading rhythm between the diamond moments.

## Technical Guardrails

### Key Files to Modify/Extend

| File | Change |
|------|--------|
| `sidequest/scene_interpreter.py` | Add `DinkusResolver` — runs after DropCapResolver, checks triggers + cooldown, adds `dinkus:{weight}` to tags |
| `sidequest/client/narrative_view.py` | Extend `appendMarkdown()` to detect `dinkus:` tag, inject centered `<div class="dinkus">` before narration block |
| `sidequest/ui/theme.py` | Add `.dinkus` and `.dinkus img` CSS rules |
| `genre_packs/*/theme.yaml` | Add `dinkus:` configuration block (enabled, default_weight, opacity, spacing, optional glyph fallback) |
| `genre_packs/*/assets/dinkus/` | New directory with light.png, medium.png, heavy.png |

### Patterns to Follow

- **Mutual exclusion with drop caps:** DinkusResolver runs AFTER DropCapResolver. If a drop cap already claimed the moment, no dinkus fires. Drop cap always wins.
- **NarrationSegment.tags:** Tag format: `"dinkus:medium"` (or light/heavy). Same pattern as drop caps.
- **Asset resolution with fallback chain:** World → Genre → Unicode glyph → default. Unlike drop caps, dinkuses always render *something* — the fallback chain guarantees it.
- **GenreTheme extra="allow":** The `dinkus` config block works without model changes.

### What NOT to Touch

- `NarrationSegment` model — use existing `tags` field
- `GenreTheme` / `VisualStyle` models — no new fields
- Whisper blocks — dinkuses never appear in whisper/private narration
- Drop cap logic (story 55-1) — dinkus resolver queries drop cap state but doesn't modify it

## Scope Boundaries

**In scope:**
- `DinkusResolver` class with trigger detection, weight selection, and cooldown logic
- NarrativeView extension to render dinkus dividers from tags
- CSS for centered dinkus images at configurable opacity/spacing
- `theme.yaml` config schema (enabled, default_weight, opacity, spacing, glyph)
- 4-tier fallback chain (world asset → genre asset → Unicode glyph → default)
- Asset directory structure for 3 weights per genre
- Narrator `---`/`***` markdown rule replacement (detect and convert to dinkus)
- At least one genre pack with generated dinkus assets for testing

**Out of scope:**
- Drop cap resolver (story 55-1 — but DinkusResolver depends on knowing if a drop cap fired)
- Animated dinkuses
- Per-NPC or per-faction dinkus variants
- `just generate-book-assets` recipe (shared with 55-1)

## AC Context

### AC1: DinkusResolver triggers on scene transitions

The resolver must fire on:
- Location change NOT claimed by a drop cap → medium weight
- Time skip within scene → light weight
- POV shift between characters → light weight
- Major plot beat / act break → heavy weight
- Narrator outputs `---` or `***` → medium weight (replace the markdown rule)

**Test:** Given a location_change narration where DropCapResolver did NOT fire (e.g., cooldown active), DinkusResolver adds `dinkus:medium` to tags.

**Test:** Given a location_change where DropCapResolver DID fire, no dinkus tag is added.

### AC2: Mutual exclusion with drop caps

If a `drop_cap:` tag is already present on the segment, DinkusResolver must not add a `dinkus:` tag. Drop cap always wins.

**Test:** Segment with `drop_cap:T` tag → DinkusResolver skips it → no `dinkus:` tag present.

### AC3: Cooldown prevents over-use

Minimum 2 narration blocks between dinkuses. Lighter cooldown than drop caps (5) because dinkuses are meant to be more frequent.

**Test:** Two transitions 1 block apart → only the first gets a dinkus tag.

**Test:** Two transitions 3 blocks apart → both get dinkus tags.

### AC4: Three weight tiers render correctly

Each weight (light, medium, heavy) loads the corresponding asset and renders with appropriate styling.

**Test:** `dinkus:light` → loads `assets/dinkus/light.png`, rendered centered with opacity 0.5.

**Test:** `dinkus:heavy` → loads `assets/dinkus/heavy.png` (seal/emblem), rendered centered. Heavy may be taller (up to 200×200 for seal-type images).

### AC5: Fallback chain guarantees rendering

When no image asset exists, the system falls through:
1. World asset → 2. Genre asset → 3. `theme.yaml` `dinkus.glyph` → 4. Default `— ✦ —`

**Test:** Remove all dinkus image assets → dinkus renders as Unicode glyph from theme.yaml.

**Test:** Remove glyph config too → dinkus renders as `— ✦ —` in accent color.

### AC6: Narrator markdown rules replaced

When narrator output contains `---` or `***` (standard markdown horizontal rules), these are intercepted and replaced with a medium dinkus instead of rendering as plain `<hr>`.

**Test:** Narration text containing `---` → rendered as `<div class="dinkus">` with medium asset, not `<hr>`.

### AC7: Genre-specific heavy dinkus as seal

The heavy-weight dinkus for each genre functions as an authoritative emblem:
- low_fantasy: wax seal with crest
- elemental_harmony: imperial hanko stamp
- neon_dystopia: corporate holographic logo
- mutant_wasteland: branded faction mark

**Test:** Visual verification — heavy dinkus asset for each genre matches the intended seal/emblem style (manual review during asset generation, not automated).

## Assumptions

- Story 55-1 (drop caps) ships first or concurrently — DinkusResolver needs to query whether a drop cap already claimed the current segment
- SceneInterpreter provides sufficient classification for dinkus triggers (location change is already detected; time skip and POV shift may need new heuristics)
- The PySide6 QWebEngineView renders centered `<div>` with `<img>` correctly (standard HTML, low risk)
- Flux can generate acceptable horizontal ornamental assets and seal/emblem imagery

## Visual Constraints

- Light/medium dinkus: max-width 60% of narrative panel, centered
- Heavy dinkus (seal): up to 200×200px, centered — more square, emblem-like
- Opacity: 0.5 (configurable via theme.yaml) — dinkuses recede, don't compete
- Spacing: 24px above and below (configurable)
- `user-select: none` — dinkuses are decorative, not selectable text
- `alt="scene break"` on all dinkus images
