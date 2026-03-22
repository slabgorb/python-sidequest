---
parent: 41-context.md
workflow: tdd
---
# Story 41-5: Image delivery via HTTP static file serving

## Business Context

Scene illustrations are central to the illustrated-book experience. When the `RenderQueue` finishes generating an image, each player's client needs to receive it and display it inline in the narrative flow.

This story wires the server side: images are served via HTTP static files, and when a render completes, the server sends an `IMAGE` message to the appropriate client(s) containing the HTTP URL. The client (`QWebEngineView`) fetches the image by URL and renders it — no binary transfer over WebSocket.

## Technical Guardrails

- **Modify:** `sidequest/server/app.py` — add HTTP static route and `on_image_ready()` callback
- **HTTP route:** `web.static("/images", static_dir)` where `static_dir` is a configurable directory (e.g., `~/.sidequest/renders/`)
- **Callback registration:** After constructing the Orchestrator, register `server.on_image_ready` as a callback on `RenderQueue`. Verify the current `RenderQueue` interface first — if no callback hook exists, add one with minimal surface area (a `on_complete: Callable | None = None` field is sufficient).
- **on_image_ready signature:** `async def on_image_ready(self, image_path: Path, player_ids: list[str], description: str)` — copies or symlinks `image_path` to `static_dir`, constructs the HTTP URL (`http://localhost:{port}/images/{filename}`), sends `IMAGE` message to each player in `player_ids`
- **IMAGE message payload:** `{"url": str, "description": str}` — matches the ADR spec
- **For shared illustrations** (visible to all players): pass all connected `player_ids`. For per-player illustrations (future — perception-altered): pass only the specific player's ID. For MVP, always broadcast to all connected clients.
- **Static dir is separate from save dir:** Do not serve game saves as static files.
- **Tunnel URL awareness:** The HTTP URL sent in `IMAGE` messages should use the tunnel URL if available, not `localhost`, so remote clients can fetch the image. Pass the resolved base URL into `GameServer` at construction time.

## Scope Boundaries

**In scope:**
- HTTP `/images/` static route in aiohttp app
- `on_image_ready()` callback method on `GameServer`
- Registration of callback on `RenderQueue`
- `IMAGE` message dispatch to correct client(s)
- URL construction using configured base URL (tunnel or local)
- Minimal `RenderQueue` hook if one doesn't exist (add `on_complete` callback field only)

**Out of scope:**
- Per-player image variants (perception-altered illustrations — future work)
- Image caching or deduplication
- Client-side image rendering (E43)
- Audio file serving (different story, different pipeline)
- Serving genre pack assets (separate mechanism)

## AC Context

1. **Static route responds:** `GET /images/test.png` returns a 200 with the file contents when a file named `test.png` exists in the static directory.

2. **IMAGE message sent:** When `on_image_ready(path, ["p1", "p2"], "A foggy tavern")` is called, both `p1` and `p2` receive `GameMessage(type=IMAGE, payload={"url": "...", "description": "A foggy tavern"})`.

3. **URL is accessible:** The URL in the `IMAGE` payload returns a 200 when fetched via HTTP (not just a local path string).

4. **Tunnel URL used when available:** When the server was started with a tunnel URL `https://foo.trycloudflare.com`, the IMAGE payload contains `https://foo.trycloudflare.com/images/...`, not `http://localhost:8765/images/...`.

5. **Missing client handled:** If a `player_id` in the delivery list is not in `self.clients` (player disconnected), skip that client and log a warning — do not raise.

6. **RenderQueue callback wired:** The existing `RenderQueue` test suite still passes. If a callback hook was added to `RenderQueue`, it is optional (`None` by default) and existing instantiations without it are unaffected.

## Assumptions

- `RenderQueue` is accessible from the Orchestrator instance passed to `GameServer`
- Images are PNG or JPEG files on disk (not in-memory buffers)
- The static directory is created at server startup if it doesn't exist
- For MVP, all illustrations are shared across all players (no per-player variants yet)
