---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-30: WIRING: Genre theme loaded on SESSION_EVENT join — server sends theme URL, client injects stylesheet

## Business Context

Story 57-4 built the `useGenreTheme` hook that can inject CSS from either inline content or a `<link>` tag URL. Story 57-11 built static serving so genre pack CSS is available at `/genre/client_theme.css`. This wiring story connects them: when the server sends a SESSION_EVENT on join, the client loads the genre theme stylesheet.

After this story, joining a game immediately applies the genre's visual identity — fonts, colors, textures, pull quotes. The Primer comes alive.

## Technical Guardrails

### Producer: `GameServer._handle_session_event()` → `_send_theme_css()` in `sidequest/server/app.py`

The server already sends genre CSS on connect. This story ensures it sends both inline CSS (for immediate application) and a theme URL (for the `<link>` tag approach):

```python
async def _send_theme_css(self, ws: web.WebSocketResponse) -> None:
    # Existing: send inline CSS content
    if self._genre_css:
        await self._send_ws(ws, MessageType.SESSION_EVENT, {
            "event": "theme_css",
            "css": self._genre_css,
        })
    # NEW: also send theme URL for <link> tag
    await self._send_ws(ws, MessageType.SESSION_EVENT, {
        "event": "theme_url",
        "url": "/genre/client_theme.css",
    })
```

### Consumer: `useGenreTheme` in `client/src/theme/GenreTheme.ts`

The hook listens for SESSION_EVENT messages with `event: "theme_css"` and `event: "theme_url"`:

```typescript
function useGenreTheme(messages: GameMessage[]) {
  useEffect(() => {
    for (const msg of messages) {
      if (msg.type !== MessageType.SESSION_EVENT) continue;
      const { event, css, url } = msg.payload;

      if (event === 'theme_css' && css) {
        // Inline injection — immediate, no extra request
        injectInlineCSS(css);
      }
      if (event === 'theme_url' && url) {
        // <link> tag — proper caching, DevTools inspection
        injectLinkTag(url);
      }
    }
  }, [messages]);
}
```

### Message Types: `SESSION_EVENT` (existing, two sub-events)

```typescript
// Inline CSS (immediate)
{ type: "SESSION_EVENT", payload: { event: "theme_css", css: "/* full CSS content */" } }

// Theme URL (<link> tag)
{ type: "SESSION_EVENT", payload: { event: "theme_url", url: "/genre/client_theme.css" } }
```

### Precedence

Both may arrive. The inline CSS applies first (immediate visual). When the `<link>` tag loads (which may take a moment for the HTTP fetch), it overrides the inline styles because `<link>` tags come after `<style>` tags in cascade order. This provides instant theming with no flash of unstyled content.

### What NOT to Touch

- `client_theme.css` files — genre pack CSS is unchanged
- Genre CSS generation (`sidequest/ui/theme.py`) — unchanged
- useGenreTheme internal CSS injection logic (57-4) — just call it
- NarrativeView — CSS classes are already correct from 57-2

## Scope Boundaries

**In scope:**
- Server sends `theme_url` SESSION_EVENT alongside existing `theme_css`
- Client `useGenreTheme` handles both `theme_css` and `theme_url` events
- Inline CSS for immediate application, `<link>` tag for proper caching
- Theme replacement on reconnect to different genre
- Tests: both events processed, CSS applied, theme switching works

**Out of scope:**
- Genre CSS content changes
- Theme hot-reload in dev mode (Vite handles CSS HMR for client code, not server-served CSS)
- Font preloading optimization

## Dependencies

- **57-4** (Genre CSS theming) — provides useGenreTheme hook
- **57-11** (Static serving) — serves CSS at /genre/client_theme.css
- **57-1** (React shell) — WebSocket transport for SESSION_EVENT

## Integration Point

**Where does this get called?** The server calls `_send_theme_css()` in `GameServer._handle_session_event()` at `sidequest/server/app.py` ~line 503 during the connect flow. The client's `useGenreTheme` hook in `client/src/theme/GenreTheme.ts` is called by `App.tsx` and processes SESSION_EVENT messages from `useWebSocket`.

**Both ends:**
- **Server produces:** `GameServer._send_theme_css()` → sends `theme_css` and `theme_url` SESSION_EVENT messages in `sidequest/server/app.py`
- **Client consumes:** `useGenreTheme()` → `injectInlineCSS()` and `injectLinkTag()` in `client/src/theme/GenreTheme.ts`

## AC Context

### AC-1: Inline CSS applied on connect

**What:** On session connect, the genre CSS is injected as a `<style>` tag immediately.

**Verify:** Connect to a low_fantasy game. Assert `<style id="genre-theme">` exists in `<head>`. Assert NarrativeView uses the genre's font family.

### AC-2: Link tag added for caching

**What:** A `<link>` tag pointing to `/genre/client_theme.css` is added to `<head>`.

**Verify:** Connect to game. Assert `<link id="genre-theme-link" href="/genre/client_theme.css">` exists in `<head>`.

### AC-3: Theme replaced on genre switch

**What:** Reconnecting to a different genre replaces both inline CSS and link tag.

**Verify:** Connect to low_fantasy. Disconnect. Connect to pulp_noir. Assert only pulp_noir CSS is active. Assert no low_fantasy `<style>` or `<link>` remains.

### AC-4: No flash of unstyled content

**What:** The inline CSS applies before the `<link>` tag loads, preventing FOUC.

**Verify:** Connect to game. Assert genre styles are visible within the first render frame (inline CSS is synchronous).
