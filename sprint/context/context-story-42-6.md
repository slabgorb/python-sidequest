---
parent: 42-context.md
workflow: tdd
---
# Story 42-6: Genre pack CSS theme engine

## Business Context

The illustrated-book experience requires each genre pack to have its own visual identity. Low fantasy should feel like aged parchment — warm, earthy, serif. Mutant wasteland should feel harsh and industrial. Elemental harmony should feel airy and flowing.

This story adds `generate_web_theme_css()` to the existing `sidequest/ui/theme.py`, and wires the genre CSS into `NarrativeView` on connect. After this story, switching genre packs produces a visually distinct narrative panel with no other code changes.

## Technical Guardrails

- **Modify:** `sidequest/ui/theme.py` — add `generate_web_theme_css(theme: GenreTheme) -> str` alongside the existing `generate_theme_css()`. Do not modify `generate_theme_css()` in any way.
- **CSS output structure:**
  ```css
  :root {
      --primary: {theme.primary};
      --secondary: {theme.secondary};
      --accent: {theme.accent};
      --background: {theme.background};
      --surface: {theme.surface};
      --text: {theme.text};
  }
  body { background: var(--background); color: var(--text); font-family: 'Crimson Pro', Georgia, serif; max-width: 48em; margin: 0 auto; padding: 2em; line-height: 1.7; }
  .narration-block { margin-bottom: 1.5em; }
  .whisper { border-left: 3px solid var(--accent); padding-left: 1em; font-style: italic; }
  .scene-image { max-width: 100%; border-radius: 4px; margin: 1em 0; }
  ```
- **GenreTheme extensibility:** `GenreTheme` already has `extra="allow"` in its Pydantic config. Web-specific fields (e.g., `web_font_family`, `web_background_texture`) can be added to a genre pack's `theme.yaml` without model changes. In `generate_web_theme_css()`, check for these via `getattr(theme, "web_font_family", None)` and include them in the CSS if present.
- **custom CSS override:** Check for a `client_theme.css` file in the genre pack directory. If present, append it after the generated CSS (overrides take precedence). Look for the file at `genre_pack.pack_dir / "client_theme.css"`.
- **Wire to client:** After the `SESSION_EVENT player_joined` is received and genre pack info is available, call `narrative_view.set_genre_theme(css)`. The server should send genre pack theme data in the `SESSION_EVENT` payload or a separate `SESSION_EVENT {"event": "genre_loaded", "theme": {...}}` message.
- **Genre theme transport:** Add `"theme": theme.model_dump()` to the `SESSION_EVENT player_joined` payload from the server (modify 41-3 server-side code) so the client can apply CSS immediately on connect.

## Scope Boundaries

**In scope:**
- `generate_web_theme_css(theme: GenreTheme) -> str` in `sidequest/ui/theme.py`
- CSS custom properties for all `GenreTheme` fields
- Optional `client_theme.css` override file loading
- Wire: server sends theme in `SESSION_EVENT`, client applies CSS to `NarrativeView`
- Tests verifying CSS output contains correct color values

**Out of scope:**
- Web font loading (declare the font-family; actual font files are a separate concern)
- Per-component CSS overrides beyond what `GenreTheme.panel_overrides` already supports
- Texture/background image support (referenced in ADR as future; not in `GenreTheme` model yet)
- Changing the Textual TUI theme (`generate_theme_css()` is untouched)

## AC Context

1. **Function exists:** `from sidequest.ui.theme import generate_web_theme_css` does not raise `ImportError`.

2. **Colors in CSS output:** `generate_web_theme_css(GenreTheme(primary="#8B0000", background="#0a0a0a"))` returns a string containing `--primary: #8B0000` and `background: var(--background)`.

3. **generate_theme_css unaffected:** The existing `generate_theme_css()` function and its tests pass unchanged.

4. **CSS applied to NarrativeView:** After connecting to a server with a genre pack, the `NarrativeView` body background color matches the genre pack's `theme.background` value (verified via `page().runJavaScript("getComputedStyle(document.body).backgroundColor")`).

5. **client_theme.css appended when present:** When a genre pack directory contains `client_theme.css`, its contents appear after the generated CSS in the output of `generate_web_theme_css()`.

6. **Extra fields included:** A `GenreTheme` with an extra field `web_font_family = "Cinzel"` (from a genre pack with `extra="allow"`) results in CSS containing `font-family: 'Cinzel'` in the body rule.

## Assumptions

- Genre theme data is serializable to dict (Pydantic `model_dump()`) for JSON transport over WebSocket
- `GenreTheme` fields are valid CSS color strings (hex, rgb, named colors) — no validation needed beyond what the genre pack loader already does
- The `pack_dir` attribute is accessible on the loaded `GenrePack` object; verify before implementation
