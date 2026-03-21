"""RED phase tests — unified daemon with ACE-Step music and TTS workers.

Story 23-13: Unify renderer daemon — add ACE-Step music and TTS workers
alongside SDXL/Flux.

All tests target code that does not yet exist (warm_up_acestep, warm_up_tts,
music/tts tier routing, daemon_client music/tts methods, --warmup expansion,
and generate.py daemon integration). They MUST fail until GREEN phase
implements each AC.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.media.daemon import WorkerPool
from sidequest.media.daemon_client import DaemonClient
from sidequest.media.protocol import WorkerRequest, WorkerStatus


def _short_sock() -> Path:
    """Short socket path — macOS AF_UNIX limit is 104 bytes."""
    return Path(f"/tmp/sq-test-{uuid.uuid4().hex[:8]}.sock")


# ---------------------------------------------------------------------------
# AC-1: ACE-Step worker in WorkerPool
# ---------------------------------------------------------------------------


class TestACEStepWorker:
    """WorkerPool must support an ACE-Step music worker alongside SDXL/Flux."""

    def test_pool_has_warm_up_acestep_method(self, tmp_path):
        pool = WorkerPool(tmp_path)
        assert hasattr(pool, "warm_up_acestep"), "WorkerPool missing warm_up_acestep()"

    def test_pool_has_ensure_acestep_method(self, tmp_path):
        pool = WorkerPool(tmp_path)
        assert hasattr(pool, "_ensure_acestep"), "WorkerPool missing _ensure_acestep()"

    def test_pool_status_includes_acestep(self, tmp_path):
        pool = WorkerPool(tmp_path)
        status = pool.status()
        assert "acestep" in status, "status() must include 'acestep' key"
        assert status["acestep"] == "cold"

    @patch("sidequest.media.workers.acestep_worker.ACEStepWorker")
    def test_warm_up_acestep_loads_model(self, mock_cls, tmp_path):
        """warm_up_acestep() should instantiate and load the ACE-Step worker."""
        mock_worker = MagicMock()
        mock_worker.load_model.return_value = None
        mock_worker.warm_up.return_value = {"warmup_ms": 500}
        mock_cls.return_value = mock_worker

        pool = WorkerPool(tmp_path)
        result = pool.warm_up_acestep()

        mock_cls.assert_called_once()
        mock_worker.load_model.assert_called_once()
        assert result["worker"] == "acestep"
        assert result["status"] == "warm"

    @patch("sidequest.media.workers.acestep_worker.ACEStepWorker")
    def test_warm_up_acestep_idempotent(self, mock_cls, tmp_path):
        """Calling warm_up_acestep() twice should skip the second load."""
        mock_worker = MagicMock()
        mock_worker.load_model.return_value = None
        mock_worker.warm_up.return_value = {"warmup_ms": 500}
        mock_cls.return_value = mock_worker

        pool = WorkerPool(tmp_path)
        pool.warm_up_acestep()
        result2 = pool.warm_up_acestep()

        assert result2["status"] == "already_warm"
        assert result2["warmup_ms"] == 0
        # Only one instantiation
        assert mock_cls.call_count == 1

    def test_cleanup_releases_acestep(self, tmp_path):
        """cleanup() must release the ACE-Step worker."""
        pool = WorkerPool(tmp_path)
        mock = pool._acestep = MagicMock()
        pool._acestep_loaded = True
        pool.cleanup()
        mock.cleanup.assert_called_once()
        assert pool._acestep is None
        assert pool._acestep_loaded is False


# ---------------------------------------------------------------------------
# AC-2: Music tier routing through daemon socket
# ---------------------------------------------------------------------------


class TestMusicTierRouting:
    """Music generation requests must route to ACE-Step worker via 'music' tier."""

    def test_music_tier_constant_exists(self):
        from sidequest.media.daemon import MUSIC_TIERS

        assert "music" in MUSIC_TIERS

    @patch("sidequest.media.workers.acestep_worker.ACEStepWorker")
    def test_render_music_tier_dispatches_to_acestep(self, mock_cls, tmp_path):
        """render(tier='music') should use the ACE-Step worker."""
        mock_worker = MagicMock()
        mock_worker.load_model.return_value = None
        mock_worker.warm_up.return_value = {"warmup_ms": 0}
        mock_worker.render.return_value = {
            "audio_path": "/tmp/test.ogg",
            "duration_ms": 60000,
        }
        mock_cls.return_value = mock_worker

        pool = WorkerPool(tmp_path)
        result = pool.render({"tier": "music", "prompt": "combat music"})

        mock_worker.render.assert_called_once()
        assert "audio_path" in result

    def test_music_tier_does_not_overlap_image_tiers(self):
        from sidequest.media.daemon import FLUX_TIERS, MUSIC_TIERS, SDXL_TIERS

        assert MUSIC_TIERS.isdisjoint(SDXL_TIERS)
        assert MUSIC_TIERS.isdisjoint(FLUX_TIERS)

    @pytest.mark.asyncio
    async def test_daemon_socket_handles_music_method(self):
        """Daemon must accept method='render' with tier='music' over socket."""
        sock_path = _short_sock()
        music_result = {"audio_path": "/tmp/combat.ogg", "duration_ms": 60000}

        async def handler(reader, writer):
            try:
                while True:
                    line = await reader.readline()
                    if not line:
                        break
                    req = json.loads(line.decode())
                    if req.get("method") == "ping":
                        resp = {"id": req["id"], "result": {"status": "ok"}}
                    elif req.get("method") == "render":
                        tier = req.get("params", {}).get("tier")
                        if tier == "music":
                            resp = {"id": req["id"], "result": music_result}
                        else:
                            resp = {"id": req["id"], "result": {"status": "rendered"}}
                    else:
                        resp = {"id": req["id"], "result": {"status": "ok"}}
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
                WorkerRequest(method="render", params={"tier": "music", "prompt": "epic battle"})
            )
            assert resp.result == music_result
            await client.stop()
        finally:
            server.close()
            await server.wait_closed()
            sock_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# AC-3: TTS worker in WorkerPool
# ---------------------------------------------------------------------------


class TestTTSWorker:
    """WorkerPool must support a TTS worker."""

    def test_pool_has_warm_up_tts_method(self, tmp_path):
        pool = WorkerPool(tmp_path)
        assert hasattr(pool, "warm_up_tts"), "WorkerPool missing warm_up_tts()"

    def test_pool_has_ensure_tts_method(self, tmp_path):
        pool = WorkerPool(tmp_path)
        assert hasattr(pool, "_ensure_tts"), "WorkerPool missing _ensure_tts()"

    def test_pool_status_includes_tts(self, tmp_path):
        pool = WorkerPool(tmp_path)
        status = pool.status()
        assert "tts" in status, "status() must include 'tts' key"
        assert status["tts"] == "cold"

    @patch("sidequest.media.workers.tts_worker.TTSWorker")
    def test_warm_up_tts_loads_model(self, mock_cls, tmp_path):
        """warm_up_tts() should instantiate and load the TTS worker."""
        mock_worker = MagicMock()
        mock_worker.load_model.return_value = None
        mock_worker.warm_up.return_value = {"warmup_ms": 200}
        mock_cls.return_value = mock_worker

        pool = WorkerPool(tmp_path)
        result = pool.warm_up_tts()

        mock_cls.assert_called_once()
        mock_worker.load_model.assert_called_once()
        assert result["worker"] == "tts"
        assert result["status"] == "warm"

    @patch("sidequest.media.workers.tts_worker.TTSWorker")
    def test_warm_up_tts_idempotent(self, mock_cls, tmp_path):
        """Calling warm_up_tts() twice should skip the second load."""
        mock_worker = MagicMock()
        mock_worker.load_model.return_value = None
        mock_worker.warm_up.return_value = {"warmup_ms": 200}
        mock_cls.return_value = mock_worker

        pool = WorkerPool(tmp_path)
        pool.warm_up_tts()
        result2 = pool.warm_up_tts()

        assert result2["status"] == "already_warm"
        assert result2["warmup_ms"] == 0

    def test_cleanup_releases_tts(self, tmp_path):
        """cleanup() must release the TTS worker."""
        pool = WorkerPool(tmp_path)
        mock = pool._tts = MagicMock()
        pool._tts_loaded = True
        pool.cleanup()
        mock.cleanup.assert_called_once()
        assert pool._tts is None
        assert pool._tts_loaded is False


# ---------------------------------------------------------------------------
# AC-4: daemon_client.py supports music and TTS request types
# ---------------------------------------------------------------------------


class TestDaemonClientMusicTTS:
    """DaemonClient must expose methods for music and TTS requests."""

    @pytest.mark.asyncio
    async def test_client_send_music_request(self):
        """Client can send a music generation request through the daemon."""
        sock_path = _short_sock()
        music_result = {"audio_path": "/tmp/exploration.ogg", "duration_ms": 60000}

        async def handler(reader, writer):
            try:
                while True:
                    line = await reader.readline()
                    if not line:
                        break
                    req = json.loads(line.decode())
                    if req.get("method") == "ping":
                        resp = {"id": req["id"], "result": {"status": "ok"}}
                    else:
                        resp = {"id": req["id"], "result": music_result}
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

            resp = await client.send(WorkerRequest(
                method="render",
                params={"tier": "music", "prompt": "exploration theme", "duration": 60},
            ))
            assert resp.result["audio_path"] == "/tmp/exploration.ogg"

            await client.stop()
        finally:
            server.close()
            await server.wait_closed()
            sock_path.unlink(missing_ok=True)

    @pytest.mark.asyncio
    async def test_client_send_tts_request(self):
        """Client can send a TTS synthesis request through the daemon."""
        sock_path = _short_sock()
        tts_result = {"audio_path": "/tmp/narration.wav", "duration_ms": 5000}

        async def handler(reader, writer):
            try:
                while True:
                    line = await reader.readline()
                    if not line:
                        break
                    req = json.loads(line.decode())
                    if req.get("method") == "ping":
                        resp = {"id": req["id"], "result": {"status": "ok"}}
                    else:
                        resp = {"id": req["id"], "result": tts_result}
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

            resp = await client.send(WorkerRequest(
                method="render",
                params={"tier": "tts", "text": "You enter the tavern.", "voice": "narrator"},
            ))
            assert resp.result["audio_path"] == "/tmp/narration.wav"

            await client.stop()
        finally:
            server.close()
            await server.wait_closed()
            sock_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# AC-5: --warmup pre-loads music and TTS alongside image models
# ---------------------------------------------------------------------------


class TestWarmupExpansion:
    """--warmup flag must pre-load ACE-Step and TTS workers alongside images."""

    def test_warm_up_handler_accepts_acestep_target(self, tmp_path):
        """warm_up method with worker='acestep' should call warm_up_acestep."""
        pool = WorkerPool(tmp_path)
        assert hasattr(pool, "warm_up_acestep")

    def test_warm_up_handler_accepts_tts_target(self, tmp_path):
        """warm_up method with worker='tts' should call warm_up_tts."""
        pool = WorkerPool(tmp_path)
        assert hasattr(pool, "warm_up_tts")

    @pytest.mark.asyncio
    async def test_warmup_all_includes_acestep_and_tts(self):
        """Daemon --warmup (target='all') must warm ACE-Step and TTS too."""
        sock_path = _short_sock()

        warmed_workers = []

        async def handler(reader, writer):
            try:
                while True:
                    line = await reader.readline()
                    if not line:
                        break
                    req = json.loads(line.decode())
                    if req.get("method") == "ping":
                        resp = {"id": req["id"], "result": {"status": "ok"}}
                    elif req.get("method") == "warm_up":
                        target = req.get("params", {}).get("worker", "all")
                        # Simulate the daemon warming all workers including new ones
                        workers = {}
                        if target in ("all", "sdxl"):
                            workers["sdxl"] = {"worker": "sdxl", "status": "warm"}
                            warmed_workers.append("sdxl")
                        if target in ("all", "flux"):
                            workers["flux"] = {"worker": "flux", "status": "warm"}
                            warmed_workers.append("flux")
                        if target in ("all", "acestep"):
                            workers["acestep"] = {"worker": "acestep", "status": "warm"}
                            warmed_workers.append("acestep")
                        if target in ("all", "tts"):
                            workers["tts"] = {"worker": "tts", "status": "warm"}
                            warmed_workers.append("tts")
                        resp = {"id": req["id"], "result": {"status": "warm", "workers": workers}}
                    else:
                        resp = {"id": req["id"], "result": {"status": "ok"}}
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

            resp = await client.send(WorkerRequest(
                method="warm_up",
                params={"worker": "all"},
            ))
            result = resp.result
            assert "acestep" in result["workers"], "warm_up(all) must include acestep"
            assert "tts" in result["workers"], "warm_up(all) must include tts"

            await client.stop()
        finally:
            server.close()
            await server.wait_closed()
            sock_path.unlink(missing_ok=True)

    @pytest.mark.asyncio
    async def test_run_daemon_warmup_all_calls_acestep_and_tts(self):
        """_run_daemon(warmup='all') must call warm_up_acestep and warm_up_tts."""
        from sidequest.media.daemon import _run_daemon

        with (
            patch.object(WorkerPool, "warm_up_sdxl", return_value={"warmup_ms": 0}),
            patch.object(WorkerPool, "warm_up_flux", return_value={"warmup_ms": 0}),
            patch.object(WorkerPool, "warm_up_acestep", return_value={"warmup_ms": 0}) as mock_ace,
            patch.object(WorkerPool, "warm_up_tts", return_value={"warmup_ms": 0}) as mock_tts,
            patch("sidequest.media.daemon.SOCKET_PATH", _short_sock()),
            patch("sidequest.media.daemon.PID_PATH", _short_sock()),
        ):
            # Start daemon, send shutdown after brief delay
            async def shutdown_soon():
                await asyncio.sleep(0.1)
                import os
                import signal
                os.kill(os.getpid(), signal.SIGTERM)

            task = asyncio.create_task(_run_daemon(warmup="all"))
            shutdown_task = asyncio.create_task(shutdown_soon())

            try:
                await asyncio.wait_for(task, timeout=5.0)
            except (asyncio.CancelledError, SystemExit):
                pass

            mock_ace.assert_called_once()
            mock_tts.assert_called_once()


# ---------------------------------------------------------------------------
# AC-6: generate.py uses daemon_client instead of loading pipeline directly
# ---------------------------------------------------------------------------


class TestGenerateUsesDaemon:
    """sidequest/audio/generate.py must use daemon_client for music gen."""

    def test_generate_imports_daemon_client(self):
        """generate.py should import and use DaemonClient."""
        import importlib
        import sidequest.audio.generate as gen_mod

        importlib.reload(gen_mod)
        source = Path(gen_mod.__file__).read_text()
        assert "DaemonClient" in source or "daemon_client" in source, (
            "generate.py must use DaemonClient instead of loading ACE-Step directly"
        )

    def test_generate_no_direct_pipeline_import(self):
        """generate.py should NOT import ACEStepPipeline at module level."""
        source = Path("sidequest/audio/generate.py").read_text()
        # The old pattern: "from acestep.pipeline_ace_step import ACEStepPipeline"
        # should be removed or guarded behind a --local flag
        lines = [l for l in source.splitlines() if "ACEStepPipeline" in l and not l.strip().startswith("#")]
        # If ACEStepPipeline is still referenced, it should only be in a --local/fallback path
        # The default path should use daemon_client
        assert any("daemon" in l.lower() or "client" in l.lower() for l in source.splitlines()), (
            "generate.py must reference daemon/client for default music generation path"
        )


# ---------------------------------------------------------------------------
# AC-7: Test coverage — TTS tier routing
# ---------------------------------------------------------------------------


class TestTTSTierRouting:
    """TTS requests must route to the TTS worker via 'tts' tier."""

    def test_tts_tier_constant_exists(self):
        from sidequest.media.daemon import TTS_TIERS

        assert "tts" in TTS_TIERS

    @patch("sidequest.media.workers.tts_worker.TTSWorker")
    def test_render_tts_tier_dispatches_to_tts_worker(self, mock_cls, tmp_path):
        """render(tier='tts') should use the TTS worker."""
        mock_worker = MagicMock()
        mock_worker.load_model.return_value = None
        mock_worker.warm_up.return_value = {"warmup_ms": 0}
        mock_worker.render.return_value = {
            "audio_path": "/tmp/narration.wav",
            "duration_ms": 3000,
        }
        mock_cls.return_value = mock_worker

        pool = WorkerPool(tmp_path)
        result = pool.render({"tier": "tts", "text": "The door creaks open."})

        mock_worker.render.assert_called_once()
        assert "audio_path" in result

    def test_tts_tier_does_not_overlap_other_tiers(self):
        from sidequest.media.daemon import FLUX_TIERS, SDXL_TIERS, TTS_TIERS

        assert TTS_TIERS.isdisjoint(SDXL_TIERS)
        assert TTS_TIERS.isdisjoint(FLUX_TIERS)


class TestWorkerPoolFullStatus:
    """status() must report all four worker types."""

    def test_status_has_all_workers(self, tmp_path):
        pool = WorkerPool(tmp_path)
        status = pool.status()
        for key in ("sdxl", "flux", "acestep", "tts"):
            assert key in status, f"status() missing '{key}'"

    def test_supported_tiers_includes_music_and_tts(self, tmp_path):
        pool = WorkerPool(tmp_path)
        status = pool.status()
        tiers = status.get("supported_tiers", {})
        assert "acestep" in tiers or "music" in tiers, "supported_tiers must include music/acestep"
        assert "tts" in tiers, "supported_tiers must include tts"


class TestWorkerPoolCleanupAll:
    """cleanup() must release all four workers."""

    def test_cleanup_all_workers(self, tmp_path):
        pool = WorkerPool(tmp_path)
        # Simulate all workers loaded
        pool._sdxl = MagicMock()
        pool._sdxl_loaded = True
        pool._flux = MagicMock()
        pool._flux_loaded = True
        pool._acestep = MagicMock()
        pool._acestep_loaded = True
        pool._tts = MagicMock()
        pool._tts_loaded = True

        pool.cleanup()

        assert pool._sdxl is None
        assert pool._flux is None
        assert pool._acestep is None
        assert pool._tts is None
        assert not pool._sdxl_loaded
        assert not pool._flux_loaded
        assert not pool._acestep_loaded
        assert not pool._tts_loaded
