---
parent: 42-context.md
workflow: tdd
---
# Story 42-2: QWebEngineView narrative panel with base HTML document

## Business Context

The narrative panel is the heart of the Primer — everything the game communicates to the player flows through this panel. This story creates `NarrativeView`: a `QWebEngineView` subclass that renders an HTML document, exposes `append_narration()` and `set_genre_theme()` methods, and auto-scrolls to new content.

After this story, narration text can be appended to the panel and styled with CSS. This is the rendering surface everything else in E42 and E43 builds on.

## Technical Guardrails

- **Create:** `sidequest/client/narrative_view.py` — `NarrativeView(QWebEngineView)`
- **Base HTML document:** Load as a string constant (not a file). Structure:
  ```html
  <!DOCTYPE html>
  <html>
  <head>
    <meta charset="utf-8">
    <style id="base-styles">/* base layout CSS */</style>
    <style id="genre-theme">/* genre CSS injected here */</style>
  </head>
  <body>
    <div id="narrative"></div>
  </body>
  </html>
  ```
- **Base layout CSS** (in `id="base-styles"`): `body` with `max-width: 48em; margin: 0 auto; padding: 2em; line-height: 1.7; font-family: Georgia, serif`. Background `#1a1a1a`, text `#d4c5a9` as defaults (overridden by genre theme).
- **`set_genre_theme(css: str)`:** Calls `self.page().runJavaScript(f"document.getElementById('genre-theme').textContent = {json.dumps(css)};")`. Use `json.dumps` for the CSS string to handle escaping correctly — not string interpolation.
- **`append_narration(html: str)`:** Creates a `div.narration-block`, appends to `#narrative`, smooth-scrolls to bottom. JavaScript:
  ```javascript
  const block = document.createElement('div');
  block.className = 'narration-block';
  block.innerHTML = {html_json};
  document.getElementById('narrative').appendChild(block);
  block.scrollIntoView({behavior: 'smooth'});
  ```
  Where `{html_json}` is `json.dumps(html)` to safely escape the content string.
- **`append_image(url: str, alt: str)`:** Appends `<img class="scene-image" src="{url}" alt="{alt}">` wrapped in a `div.image-block`. Used in E43.
- **HTML escape input:** `append_narration` receives plain text from the server (not pre-formatted HTML). Escape it with `html.escape()` before passing to `innerHTML`. Do not trust the server to send safe HTML.
- **Load base document:** Use `self.setHtml(BASE_HTML)` in `__init__`. Do not load from a file path.
- **Integrate into main window:** Add `NarrativeView` to `SidequestClientApp` layout, replacing the placeholder label from 42-1.

## Scope Boundaries

**In scope:**
- `NarrativeView` class with base HTML, `set_genre_theme()`, `append_narration()`, `append_image()` (stub — full use in E43)
- Integration into main window layout as the dominant panel (~70% horizontal space)
- HTML escaping of narration text
- Auto-scroll on new content

**Out of scope:**
- Actual genre CSS (Story 42-6 generates it; this story just accepts a CSS string)
- WebSocket connection (Story 42-3)
- Image loading from the server (E43)
- The sidebar panel (E43)

## AC Context

1. **NarrativeView renders:** `NarrativeView` displays in the main window without crashing. The panel is visible (non-zero size).

2. **append_narration adds content:** After `view.append_narration("The tavern smells of smoke.")`, the QWebEngineView contains a `div.narration-block` with the text. Verify via `page().runJavaScript("document.querySelectorAll('.narration-block').length", callback)`.

3. **HTML is escaped:** `view.append_narration("<script>alert(1)</script>")` does not execute JavaScript — the text appears literally as `<script>alert(1)</script>` in the rendered content.

4. **set_genre_theme applies CSS:** After `view.set_genre_theme("body { background: red; }")`, the body background becomes red (verify via JavaScript `getComputedStyle`).

5. **Multiple appends accumulate:** Calling `append_narration` three times results in three `div.narration-block` elements in `#narrative`.

6. **append_image creates img tag:** `view.append_image("http://localhost:8765/images/scene.png", "A foggy tavern")` adds an `<img class="scene-image">` element with the correct `src` and `alt` attributes.

## Assumptions

- `QWebEngineView.setHtml()` is called before any `runJavaScript()` calls; document must be loaded first
- `runJavaScript()` is fire-and-forget for append operations (no callback needed)
- The `setHtml()` call may be asynchronous on some platforms — use `loadFinished` signal if initial JS calls fail
- `json.dumps()` produces valid JavaScript string literals for all Unicode text
