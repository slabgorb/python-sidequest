---
parent: context-epic-55.md
workflow: tdd
---

# Story 55-1: Illuminated drop caps — pre-generated decorated initials per genre pack

## Business Context

The narrative panel currently treats every text block identically. Scene openings, session starts, and dramatic reveals look the same as routine narration. Illuminated drop capitals — large, decorative initial letters floated left of the opening paragraph — are a centuries-old book convention that instantly signals "something new begins." Pre-generating these per genre pack gives each genre a distinct visual identity (manuscript illumination for low fantasy, brush calligraphy for elemental harmony, glitch-neon for cyberpunk) at zero runtime cost.

This is the "diamond" half of the illustrated book polish — rare, high-impact moments that make players feel like they're in a living storybook.

## Technical Guardrails

### Key Files to Modify/Extend

| File | Change |
|------|--------|
| `sidequest/scene_interpreter.py` | Add `DropCapResolver` — checks trigger + cooldown, adds `drop_cap:X` to NarrationSegment.tags |
| `sidequest/client/narrative_view.py` | Extend `appendMarkdown()` to detect `drop_cap:` tag, inject float-left `<img>`, visually hide first letter |
| `sidequest/ui/theme.py` | Add `.drop-cap-block img` CSS rules to generated stylesheet |
| `genre_packs/*/theme.yaml` | Add `drop_caps:` configuration block (enabled, cooldown, triggers) |
| `genre_packs/*/assets/drop_caps/` | New directory with A-Z PNG assets |

### Patterns to Follow

- **Float-left image pattern:** Already proven in NarrativeView for `scene-image.float-left` — reuse the same CSS approach
- **NarrationSegment.tags:** Use existing `tags: set[str]` field. Tag format: `"drop_cap:T"` where T is the letter. No model changes needed.
- **GenreTheme extra="allow":** The `drop_caps` config block in theme.yaml is accepted without model changes
- **Asset resolution:** Check world-level override first (`worlds/{world}/assets/drop_caps/`), then genre-level. No fallback — drop caps either exist or don't fire.

### What NOT to Touch

- `NarrationSegment` model — no field additions, use existing `tags`
- `GenreTheme` / `VisualStyle` Pydantic models — no new fields, rely on `extra="allow"`
- Whisper blocks — drop caps never appear in whisper/private narration

## Scope Boundaries

**In scope:**
- `DropCapResolver` class with trigger detection and cooldown logic
- NarrativeView extension to render drop caps from tags
- CSS for float-left drop cap images
- `theme.yaml` config schema for drop caps (enabled, cooldown, triggers)
- Asset directory structure supporting future variants (`A.png`, `A_2.png`)
- Asset loading/resolution (world override → genre fallback)
- At least one genre pack with generated drop cap assets for testing

**Out of scope:**
- Multiple variant generation (structure supports it, V1 ships one per letter)
- Dinkus ornaments (story 55-2)
- `just generate-book-assets` recipe (shared pipeline, could be either story)
- Drop caps in Discord mode (Discord is not a target)

## AC Context

### AC1: DropCapResolver triggers on diamond moments only

The resolver must fire when SceneInterpreter detects:
- Session open (first narration of a game session)
- Location change (`_LOCATION_PATTERNS` match)
- Combat initiation (first `_COMBAT_PATTERNS` match in a sequence)
- Major NPC introduction (first portrait render of a named NPC)

**Test:** Given a narration segment classified as location_change by SceneInterpreter, DropCapResolver adds `drop_cap:{first_letter}` to segment tags.

**Test:** Given a narration segment NOT matching any trigger, no drop_cap tag is added.

### AC2: Cooldown prevents inflation

Minimum 5 narration blocks between drop caps. Even if triggers fire within the cooldown window, no drop cap is emitted.

**Test:** Fire two location_change triggers 3 blocks apart. Only the first gets a drop_cap tag.

**Test:** Fire two location_change triggers 6 blocks apart. Both get drop_cap tags.

### AC3: NarrativeView renders drop cap from tag

When a NarrationSegment has a `drop_cap:X` tag and the genre pack has `assets/drop_caps/X.png`:
- Float-left `<img>` injected at start of narration block
- First letter of text visually hidden (CSS) but present in DOM
- `alt="X"` on the image

**Test:** Inject a segment with `drop_cap:T` tag → verify rendered HTML contains `<img>` with correct src and `alt="T"`, and the first letter is wrapped in `visually-hidden` span.

### AC4: Asset resolution follows fallback chain

1. World-specific: `genre_packs/{genre}/worlds/{world}/assets/drop_caps/X.png`
2. Genre-level: `genre_packs/{genre}/assets/drop_caps/X.png`
3. No asset → no drop cap (silent skip, no error)

**Test:** With world override present, world asset is used. Without, genre asset is used. With neither, tag is ignored gracefully.

### AC5: Variant support (structure only)

If multiple files exist for a letter (`T.png`, `T_2.png`, `T_3.png`), resolver picks one randomly. V1 ships only one per letter, but the resolver must handle N files.

**Test:** With `T.png` and `T_2.png` present, resolver returns one of them (non-deterministic, but always valid).

## Assumptions

- SceneInterpreter already classifies location changes, combat starts, and portrait triggers — DropCapResolver can query these classifications without re-parsing narration text
- Genre packs can have new `assets/` subdirectories added without loader changes
- The PySide6 QWebEngineView can load local file:// images from genre pack asset directories (already works for scene illustrations)
- Flux can generate acceptable 200×200 transparent PNG letters with genre-appropriate styling via positive_suffix prompts

## Accessibility Requirements

- Drop cap images: `alt="X"` where X is the letter
- First letter in narration text: present in DOM via `<span class="visually-hidden">X</span>` — not removed
- Copy-paste: full text preserved (visually-hidden span is still selectable)
- Screen readers: read alt text, then full paragraph naturally

## Visual Constraints

- Drop cap image: 80×80px display size (200×200 source for retina)
- Float: left, with `margin: 0 12px 4px 0`
- No border-radius — the art defines its own shape via transparency
- Opacity: 1.0 (full — these are diamonds, not background elements)
