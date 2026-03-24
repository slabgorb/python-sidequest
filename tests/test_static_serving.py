"""Tests for static asset serving — client build, genre images, SPA fallback.

Story 57-11: Static asset serving
RED phase — all tests should FAIL until implementation is written.

Acceptance criteria:
  AC1: Serves client build index.html at /
  AC2: Serves JS/CSS bundles with correct MIME types
  AC3: Serves genre pack images from /genre/{genre}/images/
  AC4: SPA fallback — non-API, non-asset routes return index.html
  AC5: WebSocket route /ws not affected by static serving
  AC6: Actual asset paths that don't exist return 404 (not SPA fallback)
  AC7: Cache headers for immutable hashed assets
"""

from __future__ import annotations

from pathlib import Path

import aiohttp
import aiohttp.test_utils
import aiohttp.web
import pytest

from sidequest.server.static import setup_static_routes


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def client_build(tmp_path):
    """Create a minimal client build directory with index.html and assets."""
    build_dir = tmp_path / "client" / "dist"
    build_dir.mkdir(parents=True)

    # index.html
    (build_dir / "index.html").write_text(
        "<!DOCTYPE html><html><body><div id='root'></div></body></html>"
    )

    # JS and CSS bundles (simulating Vite output with hash)
    assets_dir = build_dir / "assets"
    assets_dir.mkdir()
    (assets_dir / "main.a1b2c3.js").write_text("console.log('app');")
    (assets_dir / "style.d4e5f6.css").write_text("body { margin: 0; }")

    return build_dir


@pytest.fixture
def genre_packs(tmp_path):
    """Create a minimal genre_packs directory with images."""
    packs_dir = tmp_path / "genre_packs"
    packs_dir.mkdir()

    # low_fantasy genre pack with an image
    lf_dir = packs_dir / "low_fantasy"
    lf_dir.mkdir()
    img_dir = lf_dir / "images"
    img_dir.mkdir()

    # Minimal valid PNG (1x1 white pixel)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde"
        b"\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05"
        b"\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    (img_dir / "banner.png").write_bytes(png_bytes)

    return packs_dir


@pytest.fixture
def static_app(client_build, genre_packs):
    """Create an aiohttp app with static routes configured."""
    app = aiohttp.web.Application()

    # Add a dummy /ws route to ensure static serving doesn't clobber it
    async def ws_handler(request):
        ws = aiohttp.web.WebSocketResponse()
        await ws.prepare(request)
        async for msg in ws:
            if msg.type == aiohttp.WSMsgType.TEXT:
                await ws.send_str(f"echo:{msg.data}")
        return ws

    app.router.add_get("/ws", ws_handler)

    # Configure static routes — this is the function under test
    setup_static_routes(app, client_dir=client_build, genre_packs_dir=genre_packs)

    return app


# ---------------------------------------------------------------------------
# AC1: Serves index.html at /
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_root_serves_index_html(static_app, aiohttp_client):
    """GET / should return the client build index.html."""
    client = await aiohttp_client(static_app)
    resp = await client.get("/")
    assert resp.status == 200
    text = await resp.text()
    assert "<div id='root'></div>" in text
    assert resp.content_type == "text/html"


# ---------------------------------------------------------------------------
# AC2: Serves JS/CSS with correct MIME types
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_js_bundle_served_with_correct_mime(static_app, aiohttp_client):
    """GET /assets/main.a1b2c3.js should return JS with application/javascript."""
    client = await aiohttp_client(static_app)
    resp = await client.get("/assets/main.a1b2c3.js")
    assert resp.status == 200
    text = await resp.text()
    assert "console.log" in text
    assert "javascript" in resp.content_type


@pytest.mark.asyncio
async def test_css_bundle_served_with_correct_mime(static_app, aiohttp_client):
    """GET /assets/style.d4e5f6.css should return CSS with text/css."""
    client = await aiohttp_client(static_app)
    resp = await client.get("/assets/style.d4e5f6.css")
    assert resp.status == 200
    text = await resp.text()
    assert "margin" in text
    assert resp.content_type == "text/css"


# ---------------------------------------------------------------------------
# AC3: Serves genre pack images
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_genre_image_served(static_app, aiohttp_client):
    """GET /genre/low_fantasy/images/banner.png serves the genre pack image."""
    client = await aiohttp_client(static_app)
    resp = await client.get("/genre/low_fantasy/images/banner.png")
    assert resp.status == 200
    data = await resp.read()
    # Verify it's a PNG (starts with PNG signature)
    assert data[:4] == b"\x89PNG"
    assert "image/png" in resp.content_type


# ---------------------------------------------------------------------------
# AC4: SPA fallback — non-API routes return index.html
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_spa_fallback_returns_index(static_app, aiohttp_client):
    """GET /some-client-route should return index.html (SPA fallback)."""
    client = await aiohttp_client(static_app)
    resp = await client.get("/some-client-route")
    assert resp.status == 200
    text = await resp.text()
    assert "<div id='root'></div>" in text
    assert resp.content_type == "text/html"


@pytest.mark.asyncio
async def test_spa_fallback_nested_route(static_app, aiohttp_client):
    """GET /game/session/123 should also return index.html."""
    client = await aiohttp_client(static_app)
    resp = await client.get("/game/session/123")
    assert resp.status == 200
    text = await resp.text()
    assert "<div id='root'></div>" in text


# ---------------------------------------------------------------------------
# AC5: WebSocket route not affected
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_websocket_still_works(static_app, aiohttp_client):
    """WebSocket at /ws should still function despite static routes."""
    client = await aiohttp_client(static_app)
    async with client.ws_connect("/ws") as ws:
        await ws.send_str("hello")
        msg = await ws.receive()
        assert msg.type == aiohttp.WSMsgType.TEXT
        assert msg.data == "echo:hello"


# ---------------------------------------------------------------------------
# AC6: Missing assets return 404, not SPA fallback
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_missing_js_returns_404(static_app, aiohttp_client):
    """GET /assets/nonexistent.js should return 404, not index.html."""
    client = await aiohttp_client(static_app)
    resp = await client.get("/assets/nonexistent.js")
    assert resp.status == 404


@pytest.mark.asyncio
async def test_missing_css_returns_404(static_app, aiohttp_client):
    """GET /assets/nonexistent.css should return 404, not index.html."""
    client = await aiohttp_client(static_app)
    resp = await client.get("/assets/nonexistent.css")
    assert resp.status == 404


@pytest.mark.asyncio
async def test_missing_genre_image_returns_404(static_app, aiohttp_client):
    """GET /genre/low_fantasy/images/missing.png should return 404."""
    client = await aiohttp_client(static_app)
    resp = await client.get("/genre/low_fantasy/images/missing.png")
    assert resp.status == 404


# ---------------------------------------------------------------------------
# AC7: Cache headers for immutable hashed assets
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_hashed_asset_has_cache_headers(static_app, aiohttp_client):
    """Hashed JS/CSS bundles should have long-lived cache headers."""
    client = await aiohttp_client(static_app)
    resp = await client.get("/assets/main.a1b2c3.js")
    assert resp.status == 200
    cache_control = resp.headers.get("Cache-Control", "")
    # Should include immutable or max-age for hashed assets
    assert "max-age" in cache_control or "immutable" in cache_control
