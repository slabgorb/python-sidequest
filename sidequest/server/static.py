"""Static asset serving — serves client build, genre images, SPA fallback.

Story 57-11: Static asset serving
"""

from __future__ import annotations

import re
from pathlib import Path

from aiohttp import web


# Regex matching Vite-style hashed filenames: name.HASH.ext
_HASHED_ASSET_RE = re.compile(r"\.[a-f0-9]{6,}\.\w+$")

# Cache header for immutable hashed bundles (1 year)
_IMMUTABLE_CACHE = "public, max-age=31536000, immutable"


def setup_static_routes(
    app: web.Application,
    client_dir: Path | str | None = None,
    genre_packs_dir: Path | str | None = None,
) -> None:
    """Configure static asset routes on the aiohttp app.

    Args:
        app: aiohttp.web.Application
        client_dir: Path to client build output (contains index.html)
        genre_packs_dir: Path to genre_packs/ directory
    """
    client_path = Path(client_dir) if client_dir else None
    packs_path = Path(genre_packs_dir) if genre_packs_dir else None

    # Serve client build assets (/assets/*)
    if client_path and (client_path / "assets").is_dir():
        app.router.add_static("/assets", client_path / "assets", show_index=False)

    # Serve genre pack images (/genre/{genre}/images/*)
    if packs_path and packs_path.is_dir():
        app.router.add_static("/genre", packs_path, show_index=False)

    # SPA fallback + index.html at root — must be last (catch-all)
    if client_path:
        index_html = client_path / "index.html"

        async def _spa_handler(request: web.Request) -> web.Response:
            """Serve index.html for root and SPA client-side routes."""
            return web.FileResponse(index_html)

        app.router.add_get("/", _spa_handler)
        app.router.add_route("GET", "/{path:.*}", _spa_handler)

    # Middleware: add cache headers for hashed assets
    @web.middleware
    async def _cache_middleware(
        request: web.Request, handler: web.RequestHandler
    ) -> web.StreamResponse:
        resp = await handler(request)
        if _HASHED_ASSET_RE.search(request.path):
            resp.headers["Cache-Control"] = _IMMUTABLE_CACHE
        return resp

    app.middlewares.append(_cache_middleware)
