"""Tests for HTTP image delivery — static file serving for rendered images.

Story 50-5: Image delivery via HTTP static file serving
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: HTTP static file route — GET /images/{image_id}.png serves rendered images
  AC2: Image caching — stable filenames (scene ID + genre pack hash)
  AC3: GameMessage payload — image_url field added; clients receive URL
  AC4: Fallback handling — missing images return 404, path traversal blocked
"""

import asyncio
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import aiohttp.web
import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def image_dir(tmp_path):
    """Temporary directory for cached images."""
    d = tmp_path / "images"
    d.mkdir()
    return d


@pytest.fixture
def sample_png(image_dir):
    """Create a minimal valid PNG file in the image dir."""
    # Minimal 1x1 white PNG
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"  # PNG signature
        b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde"
        b"\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05"
        b"\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    path = image_dir / "scene-001.png"
    path.write_bytes(png_bytes)
    return path


# ---------------------------------------------------------------------------
# AC1: HTTP static file route serves images
# ---------------------------------------------------------------------------


class TestImageRouteImport:
    """GameServer image serving infrastructure exists."""

    def test_server_module_importable(self):
        """sidequest.server.app module can be imported."""
        import sidequest.server.app  # noqa: F401

    def test_game_server_class_exists(self):
        """GameServer class exists in sidequest.server.app."""
        from sidequest.server.app import GameServer

        assert GameServer is not None

    def test_game_server_accepts_image_dir(self):
        """GameServer can be configured with an image directory."""
        from sidequest.server.app import GameServer

        server = GameServer(image_dir=Path("/tmp/images"))
        assert server.image_dir == Path("/tmp/images")


class TestImageRouteServing:
    """GET /images/{filename} serves image files from disk."""

    async def test_get_image_returns_200(self, image_dir, sample_png):
        """GET /images/scene-001.png returns 200 with image bytes."""
        from sidequest.server.app import GameServer

        server = GameServer(image_dir=image_dir)
        app = server.create_app()

        async with aiohttp.test_utils.TestServer(app) as srv:
            async with aiohttp.ClientSession() as session:
                resp = await session.get(
                    srv.make_url("/images/scene-001.png")
                )
                assert resp.status == 200
                body = await resp.read()
                assert body == sample_png.read_bytes()

    async def test_get_image_content_type_png(self, image_dir, sample_png):
        """Response has Content-Type: image/png."""
        from sidequest.server.app import GameServer

        server = GameServer(image_dir=image_dir)
        app = server.create_app()

        async with aiohttp.test_utils.TestServer(app) as srv:
            async with aiohttp.ClientSession() as session:
                resp = await session.get(
                    srv.make_url("/images/scene-001.png")
                )
                assert resp.content_type == "image/png"

    async def test_missing_image_returns_404(self, image_dir):
        """GET /images/nonexistent.png returns 404."""
        from sidequest.server.app import GameServer

        server = GameServer(image_dir=image_dir)
        app = server.create_app()

        async with aiohttp.test_utils.TestServer(app) as srv:
            async with aiohttp.ClientSession() as session:
                resp = await session.get(
                    srv.make_url("/images/nonexistent.png")
                )
                assert resp.status == 404

    async def test_path_traversal_blocked(self, image_dir):
        """Path traversal attempts (../../etc/passwd) return 404."""
        from sidequest.server.app import GameServer

        server = GameServer(image_dir=image_dir)
        app = server.create_app()

        async with aiohttp.test_utils.TestServer(app) as srv:
            async with aiohttp.ClientSession() as session:
                resp = await session.get(
                    srv.make_url("/images/../../etc/passwd")
                )
                assert resp.status == 404

    async def test_path_traversal_encoded_blocked(self, image_dir):
        """URL-encoded path traversal (..%2F) returns 404."""
        from sidequest.server.app import GameServer

        server = GameServer(image_dir=image_dir)
        app = server.create_app()

        async with aiohttp.test_utils.TestServer(app) as srv:
            async with aiohttp.ClientSession() as session:
                resp = await session.get(
                    srv.make_url("/images/..%2F..%2Fetc%2Fpasswd")
                )
                assert resp.status == 404

    async def test_only_png_files_served(self, image_dir):
        """Non-PNG file extensions return 404 even if file exists."""
        from sidequest.server.app import GameServer

        (image_dir / "secret.txt").write_text("not an image")
        server = GameServer(image_dir=image_dir)
        app = server.create_app()

        async with aiohttp.test_utils.TestServer(app) as srv:
            async with aiohttp.ClientSession() as session:
                resp = await session.get(
                    srv.make_url("/images/secret.txt")
                )
                assert resp.status == 404


# ---------------------------------------------------------------------------
# AC2: Image cache key generation
# ---------------------------------------------------------------------------


class TestImageCacheKey:
    """Image cache produces stable filenames from scene ID + genre hash."""

    def test_image_cache_key_function_exists(self):
        """image_cache_key function exists in sidequest.server.app."""
        from sidequest.server.app import image_cache_key

        assert callable(image_cache_key)

    def test_cache_key_deterministic(self):
        """Same inputs produce the same cache key."""
        from sidequest.server.app import image_cache_key

        key1 = image_cache_key(scene_id="tavern-entrance", genre_hash="abc123")
        key2 = image_cache_key(scene_id="tavern-entrance", genre_hash="abc123")
        assert key1 == key2

    def test_cache_key_varies_by_scene(self):
        """Different scene IDs produce different keys."""
        from sidequest.server.app import image_cache_key

        key1 = image_cache_key(scene_id="tavern-entrance", genre_hash="abc123")
        key2 = image_cache_key(scene_id="forest-clearing", genre_hash="abc123")
        assert key1 != key2

    def test_cache_key_varies_by_genre(self):
        """Different genre hashes produce different keys."""
        from sidequest.server.app import image_cache_key

        key1 = image_cache_key(scene_id="tavern-entrance", genre_hash="abc123")
        key2 = image_cache_key(scene_id="tavern-entrance", genre_hash="def456")
        assert key1 != key2

    def test_cache_key_is_filename_safe(self):
        """Cache key contains only filename-safe characters."""
        from sidequest.server.app import image_cache_key

        key = image_cache_key(scene_id="tavern entrance!", genre_hash="abc/123")
        assert all(c.isalnum() or c in "-_" for c in key)


# ---------------------------------------------------------------------------
# AC3: GameMessage payload includes image_url
# ---------------------------------------------------------------------------


class TestGameMessageImageUrl:
    """GameMessage includes image_url field for image delivery."""

    def test_message_type_has_image(self):
        """MessageType enum includes IMAGE or SCENE_IMAGE."""
        from sidequest.server.protocol import MessageType

        assert hasattr(MessageType, "IMAGE") or hasattr(
            MessageType, "SCENE_IMAGE"
        )

    def test_game_message_has_image_url_field(self):
        """GameMessage accepts an image_url field."""
        from sidequest.server.protocol import GameMessage

        msg = GameMessage(
            type="narration",
            payload={"text": "The tavern glows warmly."},
            image_url="http://localhost:8080/images/scene-001.png",
        )
        assert msg.image_url == "http://localhost:8080/images/scene-001.png"

    def test_game_message_image_url_defaults_none(self):
        """GameMessage.image_url defaults to None when not provided."""
        from sidequest.server.protocol import GameMessage

        msg = GameMessage(
            type="narration",
            payload={"text": "A quiet room."},
        )
        assert msg.image_url is None

    def test_game_message_serializes_image_url(self):
        """GameMessage serialization includes image_url when present."""
        from sidequest.server.protocol import GameMessage

        msg = GameMessage(
            type="narration",
            payload={"text": "The gates open."},
            image_url="http://localhost:8080/images/scene-002.png",
        )
        # GameMessage should have a to_dict or similar serialization
        serialized = msg.to_dict()
        assert serialized["image_url"] == "http://localhost:8080/images/scene-002.png"

    def test_game_message_omits_image_url_when_none(self):
        """Serialized GameMessage omits image_url when it is None."""
        from sidequest.server.protocol import GameMessage

        msg = GameMessage(
            type="narration",
            payload={"text": "Silence."},
        )
        serialized = msg.to_dict()
        # Either absent or explicitly None — both acceptable
        assert serialized.get("image_url") is None


# ---------------------------------------------------------------------------
# AC3 + Integration: Image URL format
# ---------------------------------------------------------------------------


class TestImageUrlFormat:
    """Image URLs follow the expected format."""

    def test_image_url_includes_server_base(self):
        """image_url uses the server's base URL."""
        from sidequest.server.app import GameServer

        server = GameServer(image_dir=Path("/tmp/images"))
        url = server.image_url("scene-001")
        assert url.startswith("http")
        assert "/images/" in url

    def test_image_url_includes_filename(self):
        """image_url includes the image filename with .png extension."""
        from sidequest.server.app import GameServer

        server = GameServer(image_dir=Path("/tmp/images"))
        url = server.image_url("scene-001")
        assert url.endswith("scene-001.png")

    def test_image_url_uses_configured_host_port(self):
        """image_url uses the server's configured host and port."""
        from sidequest.server.app import GameServer

        server = GameServer(
            image_dir=Path("/tmp/images"), host="0.0.0.0", port=9090
        )
        url = server.image_url("scene-001")
        assert "9090" in url


# ---------------------------------------------------------------------------
# AC4: Fallback — server returns proper errors
# ---------------------------------------------------------------------------


class TestImageErrorHandling:
    """Server handles error cases gracefully."""

    async def test_empty_filename_returns_404(self, image_dir):
        """GET /images/ with no filename returns 404 or 405."""
        from sidequest.server.app import GameServer

        server = GameServer(image_dir=image_dir)
        app = server.create_app()

        async with aiohttp.test_utils.TestServer(app) as srv:
            async with aiohttp.ClientSession() as session:
                resp = await session.get(srv.make_url("/images/"))
                assert resp.status in (404, 405)

    async def test_image_dir_missing_returns_404(self, tmp_path):
        """If image_dir doesn't exist yet, requests return 404 gracefully."""
        from sidequest.server.app import GameServer

        nonexistent = tmp_path / "does_not_exist"
        server = GameServer(image_dir=nonexistent)
        app = server.create_app()

        async with aiohttp.test_utils.TestServer(app) as srv:
            async with aiohttp.ClientSession() as session:
                resp = await session.get(
                    srv.make_url("/images/anything.png")
                )
                assert resp.status == 404

    async def test_symlink_outside_dir_blocked(self, image_dir, tmp_path):
        """Symlinks pointing outside image_dir are blocked."""
        from sidequest.server.app import GameServer

        # Create a file outside image_dir
        outside = tmp_path / "outside_secret.png"
        outside.write_bytes(b"secret data")

        # Symlink from inside image_dir to outside
        link = image_dir / "sneaky.png"
        link.symlink_to(outside)

        server = GameServer(image_dir=image_dir)
        app = server.create_app()

        async with aiohttp.test_utils.TestServer(app) as srv:
            async with aiohttp.ClientSession() as session:
                resp = await session.get(
                    srv.make_url("/images/sneaky.png")
                )
                assert resp.status == 404
