---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-11: Static asset serving — React build and genre pack files from game server

## Business Context

The React client (built by Vite) needs to be served to browsers. Genre pack assets (CSS, fonts, images, audio tracks, SFX) need to be accessible over HTTP. This story adds static file routes to the existing aiohttp game server so it serves both the React application and genre pack assets.

After this story, a player opens `http://localhost:8080` and gets the React app. Genre CSS loads as real `<link>` tags from `/genre/client_theme.css`. Music tracks fetch from `/genre/music/tense_01.mp3`. No separate web server needed — the game server handles everything.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/server/app.py` | Add static routes for React build and genre pack directory |

### Static Routes

Add to `GameServer.create_app()`:

```python
def create_app(self) -> web.Application:
    app = web.Application()
    app.router.add_get("/ws", self.handle_ws)

    # Existing: serve rendered images
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    app.router.add_static("/renders", RENDERS_DIR, show_index=False)

    # NEW: serve React client build
    client_dist = Path(__file__).parent.parent.parent / "client" / "dist"
    if client_dist.is_dir():
        # Serve index.html for all non-API routes (SPA fallback)
        app.router.add_get("/", self._serve_index)
        app.router.add_static("/assets", client_dist / "assets", show_index=False)

    # Genre pack files route added after orchestrator init (already exists)
    # The existing on_startup hook adds /genre route from pack_dir

    return app
```

### SPA Fallback

React apps use client-side routing. Any URL that is not `/ws`, `/renders/*`, `/genre/*`, or `/assets/*` should serve `index.html`:

```python
async def _serve_index(self, request: web.Request) -> web.FileResponse:
    """Serve the React app's index.html for SPA routing."""
    client_dist = Path(__file__).parent.parent.parent / "client" / "dist"
    index = client_dist / "index.html"
    if index.exists():
        return web.FileResponse(index)
    raise web.HTTPNotFound()
```

For a simple SPA, serving `index.html` at `/` is sufficient since all React routes can be defined with hash routing or the app only uses `/`.

### Genre Pack Static Route

The game server already has an `on_startup` hook that adds `/genre` serving from the genre pack directory:

```python
# Already exists in create_app():
async def _add_audio_route(app: web.Application) -> None:
    if self._genre_pack is not None:
        pack_dir = getattr(self._genre_pack, "pack_dir", None)
        if pack_dir is not None:
            audio_dir = Path(pack_dir)
            if audio_dir.is_dir():
                app.router.add_static("/genre", audio_dir, show_index=False)
```

This already serves `client_theme.css`, font files, music tracks, SFX, and images from the genre pack directory. No changes needed to this route — just verify it works with the React client's fetch patterns.

### MIME Types

aiohttp's `add_static()` serves files with correct MIME types by extension. Verify these work:
- `.css` → `text/css`
- `.js` → `application/javascript`
- `.mp3` → `audio/mpeg`
- `.ogg` → `audio/ogg`
- `.woff2` → `font/woff2`
- `.png` / `.jpg` → `image/png` / `image/jpeg`

### Theme URL Update

After this story, `_send_theme_css()` can optionally send a URL instead of (or in addition to) inline CSS:

```python
async def _send_theme_css(self, ws: web.WebSocketResponse) -> None:
    # Existing: send inline CSS
    # NEW: also send theme URL for <link> tag approach
    await self._send_ws(ws, MessageType.SESSION_EVENT, {
        "event": "theme_url",
        "url": "/genre/client_theme.css",
    })
```

This enables the `<link>` approach in 57-4 while keeping the inline CSS approach as a fallback.

### Build Integration

The React client is built separately (`cd client && npm run build`) and the output goes to `client/dist/`. The game server serves from that directory. No bundling into the Python package — the directory is referenced at runtime.

A `justfile` recipe can automate this:

```
build-client:
    cd client && npm run build
```

### What NOT to Touch

- `sidequest/server/app.py` WebSocket handler — unchanged
- Genre pack loader — unchanged
- Orchestrator — unchanged
- The existing `/genre` route logic — verify it, don't rewrite it
- React client code (57-1 through 57-4)

## Scope Boundaries

**In scope:**
- Static route for `client/dist/` serving the React build
- SPA fallback: `/` serves `index.html`
- Verify `/genre` route serves CSS, fonts, audio, images with correct MIME types
- Optional `theme_url` SESSION_EVENT for `<link>` tag approach
- `justfile` recipe for building the React client
- Tests: static routes return 200 for existing files, 404 for missing files, correct MIME types, SPA fallback serves index.html

**Out of scope:**
- React client code (built separately, served as static files)
- Gzip/brotli compression (future optimization)
- Cache headers (future optimization)
- CDN or reverse proxy (single server setup)
- HTTPS (development is HTTP; HTTPS is deployment concern)

## Integration Point

**Where does this get called?** The static routes are registered in `GameServer.create_app()` in `sidequest/server/app.py`. When a browser navigates to `http://localhost:8080`, aiohttp serves `client/dist/index.html`. The React app loads its JS/CSS bundles from `/assets/*`. Genre assets are fetched from `/genre/*` — the same route the existing `_add_audio_route()` hook already creates. The `theme_url` event flows through `_send_theme_css()` to the React client's `useGenreTheme` hook (57-4).

## AC Context

### AC-1: React build served at root URL

**What:** Navigating to `http://localhost:8080/` serves the React app's `index.html`.

**Verify:** Build the React client (`npm run build`). Start the game server. GET `/`. Assert response is 200 with content-type `text/html`. Assert body contains the React app's root div.

### AC-2: Static JS/CSS assets served with correct MIME types

**What:** Vite-built assets in `client/dist/assets/` are served with correct MIME types.

**Verify:** GET `/assets/index-xxxxx.js`. Assert content-type is `application/javascript`. GET `/assets/index-xxxxx.css`. Assert content-type is `text/css`.

### AC-3: Genre pack CSS served at /genre/client_theme.css

**What:** The genre pack's `client_theme.css` is accessible at `/genre/client_theme.css`.

**Verify:** Start server with low_fantasy genre. GET `/genre/client_theme.css`. Assert response is 200 with content-type `text/css`. Assert body contains CSS content.

### AC-4: Genre pack audio files served

**What:** Music and SFX files in the genre pack directory are accessible via `/genre/music/` and `/genre/sfx/` paths.

**Verify:** Start server with a genre pack that has audio files. GET a known audio file path. Assert response is 200. Assert content-type matches the file extension.

### AC-5: WebSocket endpoint unaffected

**What:** The `/ws` WebSocket endpoint continues to work alongside static file routes.

**Verify:** Start server with static routes. Connect WebSocket to `/ws`. Assert connection succeeds. Send a SESSION_EVENT connect message. Assert server responds normally.

### AC-6: Missing files return 404

**What:** Requests for non-existent files return 404, not the SPA fallback.

**Verify:** GET `/genre/nonexistent.mp3`. Assert 404. GET `/assets/nonexistent.js`. Assert 404.
