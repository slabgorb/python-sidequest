"""Tests for HTTP image delivery — static file serving for rendered images.

Story 50-5: Image delivery via HTTP static file serving
Rewritten to match actual implementation: GameServer serves images from
.sidequest/renders/ via /renders/ static route and broadcasts IMAGE messages
via _on_render_complete().

Acceptance criteria:
  AC1: HTTP static file route — GET /renders/{filename}.png serves rendered images
  AC2: IMAGE message broadcast — _on_render_complete copies file and broadcasts
  AC3: GameMessage/protocol — MessageType.IMAGE exists, payload has url/tier/description
  AC4: Fallback handling — missing images return 404, path traversal blocked
"""

import json
import shutil
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import aiohttp.test_utils
import aiohttp.web
import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def renders_dir(tmp_path):
    """Temporary directory for rendered images."""
    d = tmp_path / "renders"
    d.mkdir()
    return d


@pytest.fixture
def sample_png(renders_dir):
    """Create a minimal valid PNG file in the renders dir."""
    # Minimal 1x1 white PNG
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"  # PNG signature
        b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde"
        b"\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05"
        b"\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    path = renders_dir / "scene-001.png"
    path.write_bytes(png_bytes)
    return path


@pytest.fixture
def save_dir(tmp_path):
    """Temporary save directory for GameServer."""
    d = tmp_path / "save"
    d.mkdir()
    return d


# ---------------------------------------------------------------------------
# AC1: HTTP static file route serves rendered images via /renders/
# ---------------------------------------------------------------------------


class TestRendersRouteImport:
    """GameServer image serving infrastructure exists."""

    def test_server_module_importable(self):
        """sidequest.server.app module can be imported."""
        import sidequest.server.app  # noqa: F401

    def test_game_server_class_exists(self):
        """GameServer class exists in sidequest.server.app."""
        from sidequest.server.app import GameServer

        assert GameServer is not None

    def test_game_server_accepts_genre_and_save_dir(self, save_dir):
        """GameServer can be configured with genre and save_dir."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        assert server.genre == "low_fantasy"
        assert server.save_dir == save_dir


class TestRendersRouteServing:
    """GET /renders/{filename} serves image files from disk."""

    async def test_get_renders_returns_200(self, renders_dir, sample_png, save_dir):
        """GET /renders/scene-001.png returns 200 with image bytes."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        # Patch RENDERS_DIR to our temp dir
        with patch("sidequest.server.app.RENDERS_DIR", renders_dir):
            app = server.create_app()

            async with aiohttp.test_utils.TestServer(app) as srv:
                async with aiohttp.ClientSession() as session:
                    resp = await session.get(
                        srv.make_url("/renders/scene-001.png")
                    )
                    assert resp.status == 200
                    body = await resp.read()
                    assert body == sample_png.read_bytes()

    async def test_get_renders_content_type_png(self, renders_dir, sample_png, save_dir):
        """Response has Content-Type: image/png."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        with patch("sidequest.server.app.RENDERS_DIR", renders_dir):
            app = server.create_app()

            async with aiohttp.test_utils.TestServer(app) as srv:
                async with aiohttp.ClientSession() as session:
                    resp = await session.get(
                        srv.make_url("/renders/scene-001.png")
                    )
                    assert resp.content_type == "image/png"

    async def test_missing_renders_returns_404(self, renders_dir, save_dir):
        """GET /renders/nonexistent.png returns 404."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        with patch("sidequest.server.app.RENDERS_DIR", renders_dir):
            app = server.create_app()

            async with aiohttp.test_utils.TestServer(app) as srv:
                async with aiohttp.ClientSession() as session:
                    resp = await session.get(
                        srv.make_url("/renders/nonexistent.png")
                    )
                    assert resp.status == 404

    async def test_path_traversal_blocked(self, renders_dir, save_dir):
        """Path traversal attempts (../../etc/passwd) return 404."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        with patch("sidequest.server.app.RENDERS_DIR", renders_dir):
            app = server.create_app()

            async with aiohttp.test_utils.TestServer(app) as srv:
                async with aiohttp.ClientSession() as session:
                    resp = await session.get(
                        srv.make_url("/renders/../../etc/passwd")
                    )
                    assert resp.status == 404


# ---------------------------------------------------------------------------
# AC2: _on_render_complete broadcasts IMAGE message
# ---------------------------------------------------------------------------


class TestOnRenderComplete:
    """_on_render_complete copies image and broadcasts IMAGE message."""

    async def test_on_render_complete_broadcasts_image(self, tmp_path, save_dir):
        """_on_render_complete broadcasts an IMAGE message to all clients."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        server.broadcast = AsyncMock()

        # Create a rendered image file
        img_path = tmp_path / "render_output.png"
        img_path.write_bytes(b"\x89PNG fake")

        renders_dir = tmp_path / "renders_out"
        renders_dir.mkdir()

        result = {
            "image_path": str(img_path),
            "type": "scene",
            "description": "A dark forest",
        }

        with patch("sidequest.server.app.RENDERS_DIR", renders_dir):
            await server._on_render_complete(result)

        server.broadcast.assert_called_once()
        call_args = server.broadcast.call_args
        from sidequest.server.protocol import MessageType
        assert call_args[0][0] == MessageType.IMAGE
        payload = call_args[0][1]
        assert "url" in payload
        assert payload["url"].startswith("/renders/")
        assert payload["tier"] == "scene"
        assert payload["description"] == "A dark forest"

    async def test_on_render_complete_missing_image_no_broadcast(self, save_dir):
        """If image_path doesn't exist, no broadcast occurs."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        server.broadcast = AsyncMock()

        result = {
            "image_path": "/nonexistent/image.png",
            "type": "scene",
        }

        await server._on_render_complete(result)
        server.broadcast.assert_not_called()


# ---------------------------------------------------------------------------
# AC3: GameMessage/protocol — MessageType.IMAGE exists
# ---------------------------------------------------------------------------


class TestProtocolImageMessage:
    """Protocol supports IMAGE message type."""

    def test_message_type_has_image(self):
        """MessageType enum includes IMAGE."""
        from sidequest.server.protocol import MessageType

        assert hasattr(MessageType, "IMAGE")

    def test_game_message_to_dict_includes_type(self):
        """GameMessage serialization includes type field."""
        from sidequest.server.protocol import GameMessage, MessageType

        msg = GameMessage(
            type=MessageType.IMAGE,
            payload={
                "url": "/renders/scene-001.png",
                "tier": "scene",
                "description": "A tavern",
            },
        )
        serialized = msg.to_dict()
        assert serialized["type"] == "IMAGE"
        assert serialized["payload"]["url"] == "/renders/scene-001.png"
        assert serialized["payload"]["tier"] == "scene"
        assert serialized["payload"]["description"] == "A tavern"

    def test_game_message_from_dict_round_trip(self):
        """GameMessage round-trips through to_dict/from_dict."""
        from sidequest.server.protocol import GameMessage, MessageType

        original = GameMessage(
            type=MessageType.IMAGE,
            payload={
                "url": "/renders/test.png",
                "tier": "portrait",
                "description": "A hero",
                "render_id": "abc123",
            },
        )
        serialized = original.to_dict()
        restored = GameMessage.from_dict(serialized)
        assert restored.type == MessageType.IMAGE
        assert restored.payload["url"] == "/renders/test.png"
        assert restored.payload["render_id"] == "abc123"

    def test_game_message_narration_no_image_fields(self):
        """NARRATION messages work without image-related fields."""
        from sidequest.server.protocol import GameMessage, MessageType

        msg = GameMessage(
            type=MessageType.NARRATION,
            payload={"text": "Silence."},
        )
        serialized = msg.to_dict()
        assert "url" not in serialized["payload"]


# ---------------------------------------------------------------------------
# AC3 + Integration: IMAGE payload format
# ---------------------------------------------------------------------------


class TestImagePayloadFormat:
    """IMAGE payload follows the expected format."""

    async def test_image_payload_has_url_field(self, tmp_path, save_dir):
        """Broadcast IMAGE payload includes a url field."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        server.broadcast = AsyncMock()

        img_path = tmp_path / "output.png"
        img_path.write_bytes(b"\x89PNG fake")

        renders_dir = tmp_path / "test_renders"
        renders_dir.mkdir()

        with patch("sidequest.server.app.RENDERS_DIR", renders_dir):
            await server._on_render_complete({
                "image_path": str(img_path),
                "type": "scene",
                "description": "Test",
            })

        payload = server.broadcast.call_args[0][1]
        assert payload["url"].startswith("/renders/")
        assert payload["url"].endswith(".png")

    async def test_image_payload_has_tier_field(self, tmp_path, save_dir):
        """Broadcast IMAGE payload includes a tier field."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        server.broadcast = AsyncMock()

        img_path = tmp_path / "output.png"
        img_path.write_bytes(b"\x89PNG fake")

        renders_dir = tmp_path / "test_renders"
        renders_dir.mkdir()

        with patch("sidequest.server.app.RENDERS_DIR", renders_dir):
            await server._on_render_complete({
                "image_path": str(img_path),
                "type": "portrait",
                "description": "A hero",
            })

        payload = server.broadcast.call_args[0][1]
        assert payload["tier"] == "portrait"

    async def test_image_payload_has_render_id(self, tmp_path, save_dir):
        """Broadcast IMAGE payload includes render_id field."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        server.broadcast = AsyncMock()

        img_path = tmp_path / "output.png"
        img_path.write_bytes(b"\x89PNG fake")

        renders_dir = tmp_path / "test_renders"
        renders_dir.mkdir()

        with patch("sidequest.server.app.RENDERS_DIR", renders_dir):
            await server._on_render_complete({
                "image_path": str(img_path),
                "type": "scene",
                "description": "Test",
                "render_id": "render-42",
            })

        payload = server.broadcast.call_args[0][1]
        assert payload["render_id"] == "render-42"


# ---------------------------------------------------------------------------
# AC4: Fallback — server returns proper errors
# ---------------------------------------------------------------------------


class TestRendersErrorHandling:
    """Server handles error cases gracefully."""

    async def test_empty_filename_returns_404_or_403(self, renders_dir, save_dir):
        """GET /renders/ with no filename returns non-200."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        with patch("sidequest.server.app.RENDERS_DIR", renders_dir):
            app = server.create_app()

            async with aiohttp.test_utils.TestServer(app) as srv:
                async with aiohttp.ClientSession() as session:
                    resp = await session.get(srv.make_url("/renders/"))
                    # aiohttp static route returns 403 for directory listing
                    assert resp.status in (403, 404, 405)

    async def test_create_app_returns_application(self, save_dir):
        """create_app() returns a valid aiohttp Application."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=save_dir)
        app = server.create_app()
        assert isinstance(app, aiohttp.web.Application)
