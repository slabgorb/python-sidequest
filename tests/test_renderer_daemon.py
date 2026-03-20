"""Tests for the renderer daemon and daemon client."""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from sidequest.media.daemon import SOCKET_PATH
from sidequest.media.daemon_client import DaemonClient
from sidequest.media.protocol import WorkerRequest, WorkerStatus
from sidequest.media.worker import WorkerCrashedError, WorkerNotReady


def _short_sock() -> Path:
    """Create a short socket path in /tmp (macOS AF_UNIX limit is 104 bytes)."""
    return Path(f"/tmp/sq-test-{uuid.uuid4().hex[:8]}.sock")


async def _echo_handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Generic test handler: responds to every request with {"status": "ok"}."""
    try:
        while True:
            line = await reader.readline()
            if not line:
                break
            req = json.loads(line.decode())
            resp = {"id": req["id"], "result": {"status": "ok"}}
            writer.write((json.dumps(resp) + "\n").encode())
            await writer.drain()
    except (ConnectionResetError, BrokenPipeError):
        pass
    finally:
        writer.close()


# ---------------------------------------------------------------------------
# DaemonClient unit tests
# ---------------------------------------------------------------------------


class TestDaemonClientInterface:
    """DaemonClient must match MediaWorker interface for SubprocessRenderer."""

    def test_initial_status_is_idle(self):
        client = DaemonClient(SOCKET_PATH)
        assert client.status == WorkerStatus.IDLE

    def test_name_property(self):
        client = DaemonClient(SOCKET_PATH)
        assert client.name == "sdxl-daemon"

    @pytest.mark.asyncio
    async def test_send_when_not_ready_raises(self):
        client = DaemonClient(SOCKET_PATH)
        with pytest.raises(WorkerNotReady):
            await client.send(WorkerRequest(method="ping"))

    @pytest.mark.asyncio
    async def test_start_with_no_socket_raises(self, tmp_path):
        """Connecting to a non-existent socket should raise."""
        client = DaemonClient(tmp_path / "nonexistent.sock")
        with pytest.raises(WorkerCrashedError):
            await client.start()
        assert client.status == WorkerStatus.ERROR

    @pytest.mark.asyncio
    async def test_stop_sets_stopped(self, tmp_path):
        client = DaemonClient(tmp_path / "test.sock")
        await client.stop()
        assert client.status == WorkerStatus.STOPPED


# ---------------------------------------------------------------------------
# DaemonClient with mock socket
# ---------------------------------------------------------------------------


class TestDaemonClientWithServer:
    """Test DaemonClient against a real Unix socket server."""

    @pytest.mark.asyncio

    async def test_ping_roundtrip(self):
        """Client connects, sends ping, gets response."""
        sock_path = _short_sock()
        server = await asyncio.start_unix_server(_echo_handler, path=str(sock_path))
        try:
            client = DaemonClient(sock_path)
            await client.start()
            assert client.status == WorkerStatus.READY

            resp = await client.send(WorkerRequest(method="ping"))
            assert resp.result == {"status": "ok"}
            assert client.status == WorkerStatus.READY

            # Close client first so handler sees EOF and exits
            await client.stop()
        finally:
            server.close()
            await server.wait_closed()
            sock_path.unlink(missing_ok=True)

    @pytest.mark.asyncio

    async def test_render_request(self):
        """Client sends render request and receives image path."""
        sock_path = _short_sock()
        render_result = {
            "image_path": "/tmp/test.png",
            "width": 512,
            "height": 512,
            "elapsed_ms": 1234,
        }

        async def handler(reader, writer):
            try:
                while True:
                    line = await reader.readline()
                    if not line:
                        break
                    req = json.loads(line.decode())
                    # First request is ping from start(), rest get render_result
                    if req.get("method") == "ping":
                        resp = {"id": req["id"], "result": {"status": "ok"}}
                    else:
                        resp = {"id": req["id"], "result": render_result}
                    writer.write((json.dumps(resp) + "\n").encode())
                    await writer.drain()
            except (ConnectionResetError, BrokenPipeError):
                pass
            finally:
                writer.close()

        server = await asyncio.start_unix_server(handler, path=str(sock_path))
        try:
            client = DaemonClient(sock_path)
            await client.start()

            resp = await client.send(
                WorkerRequest(method="render", params={"tier": "tactical_sketch"})
            )
            assert resp.result == render_result

            await client.stop()
        finally:
            server.close()
            await server.wait_closed()
            sock_path.unlink(missing_ok=True)

    @pytest.mark.asyncio

    async def test_health_check(self):
        """health_check returns True when daemon responds to ping."""
        sock_path = _short_sock()
        server = await asyncio.start_unix_server(_echo_handler, path=str(sock_path))
        try:
            client = DaemonClient(sock_path)
            await client.start()
            assert await client.health_check() is True

            await client.stop()
        finally:
            server.close()
            await server.wait_closed()
            sock_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Factory daemon integration
# ---------------------------------------------------------------------------


class TestFactoryDaemonIntegration:
    """renderer_factory.create_renderer() prefers daemon over subprocess."""

    @pytest.mark.asyncio

    async def test_factory_uses_daemon_when_available(self):
        """If daemon socket exists and responds, factory uses it."""
        sock_path = _short_sock()
        server = await asyncio.start_unix_server(_echo_handler, path=str(sock_path))
        try:
            with patch("sidequest.media.renderer_factory.SOCKET_PATH", sock_path):
                from sidequest.media.renderer_factory import create_renderer
                from sidequest.media.renderer import SubprocessRenderer

                renderer = await create_renderer()
                assert isinstance(renderer, SubprocessRenderer)
                assert renderer.name == "renderer-daemon"
                # Close client connection so handler exits
                await renderer.shutdown()
        finally:
            server.close()
            await server.wait_closed()
            sock_path.unlink(missing_ok=True)

    @pytest.mark.asyncio
    async def test_factory_falls_back_when_no_daemon(self):
        """If no daemon socket, factory falls through to GPU check."""
        mock_gpu = MagicMock()
        mock_gpu.available = False
        mock_gpu.backend = "none"

        with patch("sidequest.media.renderer_factory.SOCKET_PATH", Path("/tmp/nonexistent.sock")):
            with patch("sidequest.media.renderer_factory.detect_gpu", return_value=mock_gpu):
                from sidequest.media.renderer_factory import create_renderer

                renderer = await create_renderer()

        from sidequest.renderer.null import NullRenderer
        assert isinstance(renderer, NullRenderer)


# ---------------------------------------------------------------------------
# Daemon module
# ---------------------------------------------------------------------------


class TestDaemonModule:
    """Daemon module basics."""

    def test_daemon_importable(self):
        from sidequest.media import daemon  # noqa: F401

    def test_socket_path_is_tmp(self):
        assert str(SOCKET_PATH).startswith("/tmp/")

    def test_main_entry_exists(self):
        from sidequest.media.daemon import main
        assert callable(main)


class TestWorkerPool:
    """WorkerPool routes tiers to the correct worker."""

    def test_tier_routing_constants(self):
        from sidequest.media.daemon import FLUX_TIERS, SDXL_TIERS
        assert "cartography" in FLUX_TIERS
        assert "text_overlay" in FLUX_TIERS
        assert "landscape" in SDXL_TIERS
        assert "portrait" in SDXL_TIERS
        assert "scene_illustration" in SDXL_TIERS
        assert "tactical_sketch" in SDXL_TIERS
        # No overlap
        assert FLUX_TIERS.isdisjoint(SDXL_TIERS)

    def test_pool_status_cold(self, tmp_path):
        from sidequest.media.daemon import WorkerPool
        pool = WorkerPool(tmp_path)
        status = pool.status()
        assert status["sdxl"] == "cold"
        assert status["flux"] == "cold"

    def test_pool_cleanup_when_cold(self, tmp_path):
        from sidequest.media.daemon import WorkerPool
        pool = WorkerPool(tmp_path)
        pool.cleanup()  # Should not raise
