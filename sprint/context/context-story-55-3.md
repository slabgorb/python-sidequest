---
parent: context-epic-55.md
workflow: trivial
---

# Story 55-3: Genre typography — web fonts per genre pack via GenreTheme

## Business Context

Typography is the single highest-impact change for making the narrative feel like a book. Every word on screen is rendered in the current font — changing it transforms the entire reading experience without adding a single decorative element. Low fantasy should feel like a printed novel. Elemental harmony should evoke brush-stroke calligraphy. Neon dystopia should feel like a terminal readout. The `GenreTheme` model already supports `web_font_family` as an extra field — this story wires it through to the client.

## Technical Guardrails

### Key Files to Modify/Extend

| File | Change |
|------|--------|
| `sidequest/ui/theme.py` | Read `web_font_family` from GenreTheme, inject `@font-face` and `font-family` into generated CSS |
| `sidequest/client/narrative_view.py` | Ensure `_BASE_HTML` font-family is overridable by genre theme CSS |
| `genre_packs/*/theme.yaml` | Add `web_font_family` value and ship font files |
| `genre_packs/*/assets/fonts/` | New directory with .woff2 font files |

### Patterns to Follow

- **GenreTheme extra="allow"** — `web_font_family` is already accepted, no model changes
- **Local font files** — fonts load from genre pack `assets/fonts/` via `file://` URL, same as images. No external CDN.
- **`generate_web_theme_css()`** — this function already generates CSS from GenreTheme fields. Extend it, don't create a parallel path.

### What NOT to Touch

- `_BASE_HTML` default font stack (Georgia, Times New Roman) stays as fallback
- No font loading for UI elements outside the narrative panel — this is narration-only

## Scope Boundaries

**In scope:**
- Wire `web_font_family` from GenreTheme through to narrative panel CSS
- `@font-face` declaration generation pointing to local font files
- Font files for at least 2 genre packs (low_fantasy, elemental_harmony)
- Fallback to default Georgia/serif stack when no genre font specified

**Out of scope:**
- Font weight variants (bold, italic) — use browser synthesis for V1
- Heading-specific fonts (h1/h2/h3 different from body) — future enhancement
- Font selection UI — genre pack author decides

## AC Context

### AC1: Genre font renders in narrative panel

When a genre pack's `theme.yaml` includes `web_font_family` and ships a corresponding font file in `assets/fonts/`, the narrative panel renders all narration text in that font.

**Test:** Load a genre pack with `web_font_family: "Crimson Text"` and `assets/fonts/CrimsonText-Regular.woff2`. Verify the generated CSS contains `@font-face` with correct `src` and `font-family` applied to the narrative body.

### AC2: Graceful fallback when no font specified

When `web_font_family` is absent from theme.yaml, the narrative panel uses the default font stack (Georgia, Times New Roman, serif).

**Test:** Load a genre pack without `web_font_family`. Verify CSS does not contain `@font-face` and body uses the base font stack.

### AC3: Font file loaded from genre pack assets

Font files are loaded via `file://` from the genre pack's `assets/fonts/` directory. No external network requests.

**Test:** Verify `@font-face src` uses `file://` URL pointing to the genre pack's asset directory.

## Assumptions

- .woff2 is supported by QWebEngineView's Chromium engine (it is — woff2 has universal browser support)
- Genre pack authors will source appropriately licensed fonts (OFL/Apache)
- One font weight (regular) is sufficient for V1 — browser synthesizes bold/italic
