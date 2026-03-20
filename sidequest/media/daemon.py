"""sidequest-renderer daemon — persistent multi-model process on Unix domain socket.

Hosts SDXL (scene art) and Flux (maps, text overlays) workers in a single
process with all models pre-loaded. Serves render requests over a Unix domain
socket, routing to the appropriate worker by tier. Stays warm between sessions.

Usage:
    sidequest-renderer                # start daemon (foreground)
    sidequest-renderer --warmup       # start + pre-load all models
    sidequest-renderer --warmup=sdxl  # start + pre-load SDXL only
    sidequest-renderer --warmup=flux  # start + pre-load Flux only
    sidequest-renderer --shutdown     # send shutdown to running daemon
    sidequest-renderer --status       # check daemon status
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import signal
import sys
import tempfile
from pathlib import Path

SOCKET_PATH = Path("/tmp/sidequest-renderer.sock")
PID_PATH = Path("/tmp/sidequest-renderer.pid")

log = logging.getLogger(__name__)

# Tier → worker routing. Flux handles maps and text; SDXL handles everything else.
FLUX_TIERS = frozenset({"cartography", "text_overlay"})
SDXL_TIERS = frozenset({"tactical_sketch", "scene_illustration", "portrait", "landscape"})


class WorkerPool:
    """Manages SDXL and Flux workers with lazy or eager loading."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self._sdxl = None
        self._flux = None
        self._sdxl_loaded = False
        self._flux_loaded = False

    def warm_up_sdxl(self) -> dict:
        """Load and warm up SDXL worker."""
        if self._sdxl_loaded:
            return {"worker": "sdxl", "status": "already_warm", "warmup_ms": 0}
        from sidequest.media.workers.sdxl_worker import SDXLWorker
        self._sdxl = SDXLWorker(self.output_dir / "sdxl")
        self._sdxl.load_model()
        result = self._sdxl.warm_up()
        self._sdxl_loaded = True
        log.info("SDXL warm (%.1fs)", result.get("warmup_ms", 0) / 1000)
        return {"worker": "sdxl", "status": "warm", **result}

    def warm_up_flux(self) -> dict:
        """Load and warm up Flux worker (both schnell and dev variants)."""
        if self._flux_loaded:
            return {"worker": "flux", "status": "already_warm", "warmup_ms": 0}
        from sidequest.media.workers.flux_worker import FluxWorker
        self._flux = FluxWorker(self.output_dir / "flux")
        log.info("Loading Flux schnell (text overlays)...")
        self._flux.load_model("schnell")
        log.info("Loading Flux dev (cartography)...")
        self._flux.load_model("dev")
        result = self._flux.warm_up()
        self._flux_loaded = True
        log.info("Flux warm — both variants (%.1fs)", result.get("warmup_ms", 0) / 1000)
        return {"worker": "flux", "status": "warm", "variants": ["schnell", "dev"], **result}

    def _ensure_sdxl(self) -> None:
        if not self._sdxl_loaded:
            self.warm_up_sdxl()

    def _ensure_flux(self) -> None:
        if not self._flux_loaded:
            self.warm_up_flux()

    def render(self, params: dict) -> dict:
        """Route render request to the appropriate worker by tier."""
        tier = params.get("tier", "")
        if tier in FLUX_TIERS:
            self._ensure_flux()
            return self._flux.render(params)
        elif tier in SDXL_TIERS:
            self._ensure_sdxl()
            return self._sdxl.render(params)
        else:
            # Default to SDXL for unknown tiers
            self._ensure_sdxl()
            return self._sdxl.render(params)

    def status(self) -> dict:
        """Return current worker status."""
        return {
            "sdxl": "warm" if self._sdxl_loaded else "cold",
            "flux": "warm" if self._flux_loaded else "cold",
            "supported_tiers": {
                "sdxl": sorted(SDXL_TIERS),
                "flux": sorted(FLUX_TIERS),
            },
        }

    def cleanup(self) -> None:
        """Release all models and clear GPU cache."""
        if self._sdxl is not None:
            self._sdxl.cleanup()
            self._sdxl = None
            self._sdxl_loaded = False
        if self._flux is not None:
            self._flux.cleanup()
            self._flux = None
            self._flux_loaded = False


async def _handle_client(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    pool: WorkerPool,
    render_lock: asyncio.Lock,
) -> None:
    """Handle a single client connection — read JSON lines, dispatch, respond."""
    peer = writer.get_extra_info("peername") or "unix-client"
    log.info("Client connected: %s", peer)

    try:
        while True:
            line = await reader.readline()
            if not line:
                break

            line_str = line.decode().strip()
            if not line_str:
                continue

            try:
                req = json.loads(line_str)
                req_id = req.get("id", "unknown")
                method = req.get("method")
            except json.JSONDecodeError as e:
                _write(writer, "unknown", error={"code": "PARSE_ERROR", "message": str(e)})
                continue

            if not method:
                _write(writer, req_id, error={"code": "INVALID_REQUEST", "message": "Missing 'method'"})
                continue

            params = req.get("params", {})

            if method == "ping":
                _write(writer, req_id, result={"status": "ok"})
            elif method == "status":
                _write(writer, req_id, result=pool.status())
            elif method == "shutdown":
                _write(writer, req_id, result={"status": "ok"})
                log.info("Shutdown requested by client")
                asyncio.get_event_loop().call_soon(lambda: os.kill(os.getpid(), signal.SIGTERM))
            elif method == "warm_up":
                try:
                    target = params.get("worker", "all")
                    results = {}
                    if target in ("all", "sdxl"):
                        results["sdxl"] = await asyncio.to_thread(pool.warm_up_sdxl)
                    if target in ("all", "flux"):
                        results["flux"] = await asyncio.to_thread(pool.warm_up_flux)
                    _write(writer, req_id, result={"status": "warm", "workers": results})
                except Exception as e:
                    _write(writer, req_id, error={"code": "WARMUP_FAILED", "message": str(e)})
            elif method == "render":
                # Serialize renders — only one GPU operation at a time
                async with render_lock:
                    try:
                        result = await asyncio.to_thread(pool.render, params)
                        _write(writer, req_id, result=result)
                    except Exception as e:
                        _write(writer, req_id, error={"code": "GENERATION_FAILED", "message": str(e)})
            else:
                _write(writer, req_id, error={"code": "UNKNOWN_METHOD", "message": f"Unknown: {method}"})
    except (ConnectionResetError, BrokenPipeError):
        log.info("Client disconnected: %s", peer)
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass


def _write(
    writer: asyncio.StreamWriter,
    req_id: str,
    *,
    result: dict | None = None,
    error: dict | None = None,
) -> None:
    """Write a JSON response line to the client."""
    resp: dict = {"id": req_id}
    if result is not None:
        resp["result"] = result
    if error is not None:
        resp["error"] = error
    writer.write((json.dumps(resp) + "\n").encode())


async def _run_daemon(*, warmup: str | bool = False) -> None:
    """Start the daemon server.

    warmup can be: False, True/"all", "sdxl", "flux"
    """
    output_dir = Path(tempfile.mkdtemp(prefix="sq-daemon-"))
    pool = WorkerPool(output_dir)
    render_lock = asyncio.Lock()

    if warmup:
        target = warmup if isinstance(warmup, str) else "all"
        if target in ("all", "sdxl"):
            log.info("Pre-loading SDXL model...")
            await asyncio.to_thread(pool.warm_up_sdxl)
        if target in ("all", "flux"):
            log.info("Pre-loading Flux model...")
            await asyncio.to_thread(pool.warm_up_flux)
        log.info("Models warm and ready")

    # Clean up stale socket
    if SOCKET_PATH.exists():
        SOCKET_PATH.unlink()

    server = await asyncio.start_unix_server(
        lambda r, w: _handle_client(r, w, pool, render_lock),
        path=str(SOCKET_PATH),
    )

    # Write PID file
    PID_PATH.write_text(str(os.getpid()))
    log.info("Daemon listening on %s (pid %d)", SOCKET_PATH, os.getpid())
    log.info("Workers: %s", pool.status())

    # Handle graceful shutdown
    loop = asyncio.get_event_loop()
    stop_event = asyncio.Event()

    def _shutdown_signal() -> None:
        log.info("Shutdown signal received")
        stop_event.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, _shutdown_signal)

    try:
        await stop_event.wait()
    finally:
        log.info("Shutting down daemon...")
        server.close()
        await server.wait_closed()
        pool.cleanup()
        if SOCKET_PATH.exists():
            SOCKET_PATH.unlink()
        if PID_PATH.exists():
            PID_PATH.unlink()
        log.info("Daemon stopped")


async def send_shutdown() -> None:
    """Send shutdown command to a running daemon."""
    if not SOCKET_PATH.exists():
        print("No daemon running (socket not found)")
        sys.exit(1)

    try:
        reader, writer = await asyncio.open_unix_connection(str(SOCKET_PATH))
        req = json.dumps({"id": "shutdown", "method": "shutdown", "params": {}})
        writer.write((req + "\n").encode())
        await writer.drain()
        line = await asyncio.wait_for(reader.readline(), timeout=5.0)
        resp = json.loads(line.decode())
        if resp.get("result", {}).get("status") == "ok":
            print("Daemon shutdown requested")
        else:
            print(f"Unexpected response: {resp}")
        writer.close()
    except (ConnectionRefusedError, FileNotFoundError):
        print("Daemon not responding — cleaning up stale socket")
        if SOCKET_PATH.exists():
            SOCKET_PATH.unlink()
        if PID_PATH.exists():
            PID_PATH.unlink()


async def send_status() -> None:
    """Query daemon status."""
    if not SOCKET_PATH.exists():
        print("No daemon running (socket not found)")
        sys.exit(1)

    try:
        reader, writer = await asyncio.open_unix_connection(str(SOCKET_PATH))
        req = json.dumps({"id": "status", "method": "status", "params": {}})
        writer.write((req + "\n").encode())
        await writer.drain()
        line = await asyncio.wait_for(reader.readline(), timeout=5.0)
        resp = json.loads(line.decode())
        if "result" in resp:
            status = resp["result"]
            print(f"SDXL: {status.get('sdxl', 'unknown')}")
            print(f"Flux: {status.get('flux', 'unknown')}")
            tiers = status.get("supported_tiers", {})
            print(f"SDXL tiers: {', '.join(tiers.get('sdxl', []))}")
            print(f"Flux tiers: {', '.join(tiers.get('flux', []))}")
        else:
            print(f"Error: {resp.get('error', resp)}")
        writer.close()
    except (ConnectionRefusedError, FileNotFoundError):
        print("Daemon not responding")


def main() -> None:
    """CLI entry point for sidequest-renderer."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if "--shutdown" in sys.argv:
        asyncio.run(send_shutdown())
    elif "--status" in sys.argv:
        asyncio.run(send_status())
    else:
        # Parse warmup target: --warmup, --warmup=sdxl, --warmup=flux
        warmup: str | bool = False
        for arg in sys.argv[1:]:
            if arg == "--warmup":
                warmup = "all"
            elif arg.startswith("--warmup="):
                warmup = arg.split("=", 1)[1]

        print(f"Starting sidequest-renderer daemon (warmup={warmup})...")
        asyncio.run(_run_daemon(warmup=warmup))


if __name__ == "__main__":
    main()
