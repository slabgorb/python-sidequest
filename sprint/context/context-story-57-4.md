---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-4: Genre CSS theming — real stylesheets, CSS variables, genre fonts

## Business Context

Genre packs already ship `client_theme.css` files with CSS variables, custom fonts, texture backgrounds, pull quote styling, dinkus separators, and drop caps. In the PySide6 client, these were injected through `runJavaScript()` bridges into QWebEngineView — a workaround that caused style inheritance leaks and scoping issues.

In a real browser, these work as designed. This story loads genre CSS as actual `<link>` tags — real cascade, real DevTools inspection, real hot reload. The five existing genre pack stylesheets (`low_fantasy`, `pulp_noir`, `mutant_wasteland`, `elemental_harmony`, `space_opera`) require zero modification.

## Technical Guardrails

### Key Files to Create/Modify

| File | Purpose |
|------|---------|
| `client/src/theme/GenreTheme.ts` | CSS variable injection, stylesheet loading |
| `client/src/components/NarrativeView.tsx` | Ensure CSS class hooks match genre stylesheet selectors |

### Genre Theme Loading

The server already sends genre theme CSS on connect via `SESSION_EVENT` with `event: "theme_css"`. Two approaches are available:

**Approach A: Inline CSS injection (current server behavior)**
The server sends the CSS content as a string. The client injects it via a `<style>` tag:

```typescript
function useGenreTheme(css: string | null) {
  useEffect(() => {
    if (!css) return;
    const style = document.createElement('style');
    style.textContent = css;
    style.id = 'genre-theme';
    // Remove previous theme if switching genres
    document.getElementById('genre-theme')?.remove();
    document.head.appendChild(style);
    return () => style.remove();
  }, [css]);
}
```

**Approach B: Stylesheet `<link>` tag (requires 57-11 static serving)**
The server sends a URL. The client loads it as a real external stylesheet:

```typescript
function useGenreTheme(themeUrl: string | null) {
  useEffect(() => {
    if (!themeUrl) return;
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = themeUrl;
    link.id = 'genre-theme';
    document.getElementById('genre-theme')?.remove();
    document.head.appendChild(link);
    return () => link.remove();
  }, [themeUrl]);
}
```

Approach A works immediately with the existing server. Approach B requires 57-11 (static serving). **Implement both** — use inline CSS on connect, upgrade to `<link>` when a theme URL is available from the static asset route.

### CSS Variable Contract

Genre pack `client_theme.css` files use these CSS custom properties (among others):

```css
:root {
  --primary: ...;
  --accent: ...;
  --background: ...;
  --surface: ...;
  --text: ...;
  --text-muted: ...;
  --font-narrative: ...;
  --font-heading: ...;
  --border-radius: ...;
}
```

The NarrativeView and other components must use these variables for all visual properties. Base styles in `client/src/index.css` reference variables with sensible defaults:

```css
.narrative-block {
  font-family: var(--font-narrative, Georgia, serif);
  color: var(--text, #e0d6c8);
  background: var(--background, #1a1a2e);
}
```

### Genre-Specific Features

The existing `client_theme.css` files include:
- **Pull quotes** — accent-bordered blockquotes with genre-appropriate fonts
- **Drop caps** — first letter styling on scene-opening paragraphs
- **Dinkus separators** — unicode glyph scene breaks
- **Texture backgrounds** — repeating patterns (parchment, paper, etc.)
- **Custom fonts** — `@font-face` declarations loading from genre pack directories

The React components must use the same CSS classes these stylesheets target. Inspect existing `client_theme.css` files to confirm class names.

### What NOT to Touch

- `client_theme.css` files in genre packs — they work as-is, do not modify
- Server-side `_send_theme_css()` — it already sends CSS content
- `sidequest/ui/theme.py` — the CSS generation logic is unchanged
- Audio or voice functionality

## Scope Boundaries

**In scope:**
- `GenreTheme.ts` hook for CSS injection (inline `<style>` and `<link>` approaches)
- Base CSS in `client/src/index.css` using CSS variables with defaults
- Ensure NarrativeView CSS classes match genre stylesheet selectors
- Genre theme switching (remove old, apply new) on reconnect or genre change
- Verify all 5 genre pack stylesheets load without errors in a real browser

**Out of scope:**
- Modifying existing `client_theme.css` files
- Static file serving from game server (57-11, prerequisite for `<link>` approach)
- Custom font loading optimization (future polish)
- Dark/light mode toggle (existing genre packs handle this)

## Integration Point

**Where does this get called?** `useGenreTheme` is called by `App.tsx` with the CSS content received from `SESSION_EVENT` `event: "theme_css"` in `sidequest/server/app.py` → `_send_theme_css()`. After 57-11 is done, the theme URL (`/genre/client_theme.css`) can be used instead for the `<link>` approach.

## AC Context

### AC-1: Genre CSS loads and applies to narrative

**What:** When the server sends `theme_css` in a SESSION_EVENT, the CSS is injected into the page and NarrativeView blocks reflect genre-specific styling.

**Verify:** Connect to a low_fantasy game. Assert a `<style id="genre-theme">` element exists in `<head>`. Assert NarrativeView blocks use the genre's font family and colors.

### AC-2: CSS variables cascade correctly

**What:** Genre CSS variables (`--primary`, `--accent`, `--font-narrative`, etc.) override base defaults in all components.

**Verify:** Inspect computed styles on a narration block. Assert font-family matches the genre pack's `--font-narrative` value, not the base default.

### AC-3: Genre switching replaces the old theme

**What:** If a player reconnects to a different genre, the old theme CSS is removed and the new one applied. No style accumulation.

**Verify:** Connect to low_fantasy (note styles). Disconnect. Connect to pulp_noir. Assert only pulp_noir styles are active. Assert no low_fantasy CSS remains in `<head>`.

### AC-4: Pull quotes, drop caps, and dinkus render correctly

**What:** Genre-specific typographic features (pull quotes with accent borders, drop caps on scene openings, dinkus separators) render correctly when narration contains the appropriate HTML/class markup.

**Verify:** Send narration containing a pull quote, a scene-opening paragraph, and a dinkus separator. Assert each renders with genre-appropriate styling (borders, font sizes, glyph characters).

### AC-5: Base styles provide sensible defaults without genre CSS

**What:** If no genre CSS is loaded (server sends no theme), the UI renders with readable default styles — not broken or unstyled.

**Verify:** Connect without triggering theme_css. Assert narration text is readable (has font, color, background). Assert no broken layout or invisible text.
