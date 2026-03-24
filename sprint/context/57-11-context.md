# Story 57-11: Static asset serving — server serves client build, genre images, and audio files

## Acceptance Criteria

1. Game server serves the client/ build output (index.html + JS/CSS bundles)
2. Genre pack images served from genre_packs/{genre}/images/
3. Audio files served from appropriate directories
4. Proper MIME types for all static assets
5. Cache headers for immutable assets (JS/CSS bundles with hashes)
6. Falls back to index.html for client-side routing (SPA fallback)
7. Tests verify routing and MIME types

## Technical Approach

### Stack
- aiohttp static file serving (existing server framework)
- Add static routes to sidequest/server/app.py

### Key Files
- `sidequest/server/static.py` — static asset route configuration
- `tests/test_static_serving.py` — tests

### Constraints
- Must not interfere with WebSocket routes
- SPA fallback: any non-API, non-WS, non-asset route returns index.html
- 2 points — straightforward server config
