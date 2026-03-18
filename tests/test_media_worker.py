"""Tests for MediaWorker subprocess lifecycle and communication.

Story 3-3: Media worker subprocess pattern — JSON stdin/stdout protocol
RED phase — these tests define MediaWorker behavior.

Acceptance criteria covered:
  AC4: Error handling and timeout management
  AC5: Process lifecycle management (start, stop, health check)
  AC6: Message queue and async communication
  AC7: Comprehensive unit tests for protocol and lifecycle

Uses the echo_worker.py fixture as the test subprocess.
"""

import asyncio
import sys
from pathlib import Path

import pytest
import pytest_asyncio

from sidequest.media.protocol import WorkerRequest, WorkerResponse, WorkerStatus
from sidequest.media.worker import (
    MediaWorker,
    ProtocolError,
    WorkerCrashedError,
    WorkerError,
    WorkerNotReady,
    WorkerStartError,
    WorkerTimeoutError,
)

ECHO_WORKER = [
    sys.executable,
    str(Path(__file__).parent / "fixtures" / "echo_worker.py"),
]


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def worker(tmp_path: Path) -> MediaWorker:
    """A MediaWorker configured to use the echo worker."""
    return MediaWorker(
        name="test-echo",
        command=ECHO_WORKER,
        workdir=tmp_path,
        default_timeout=5.0,
        startup_timeout=5.0,
    )


@pytest_asyncio.fixture
async def started_worker(worker: MediaWorker) -> MediaWorker:
    """A MediaWorker that has been started and is READY."""
    await worker.start()
    yield worker
    if worker.status not in (WorkerStatus.STOPPED, WorkerStatus.ERROR):
        await worker.stop()


# ---------------------------------------------------------------------------
# Exception hierarchy
# ---------------------------------------------------------------------------


class TestExceptionHierarchy:
    """All worker exceptions derive from WorkerError."""

    def test_worker_error_is_exception(self):
        assert issubclass(WorkerError, Exception)

    def test_start_error_is_worker_error(self):
        assert issubclass(WorkerStartError, WorkerError)

    def test_timeout_error_is_worker_error(self):
        assert issubclass(WorkerTimeoutError, WorkerError)

    def test_crashed_error_is_worker_error(self):
        assert issubclass(WorkerCrashedError, WorkerError)

    def test_protocol_error_is_worker_error(self):
        assert issubclass(ProtocolError, WorkerError)

    def test_not_ready_is_worker_error(self):
        assert issubclass(WorkerNotReady, WorkerError)


# ---------------------------------------------------------------------------
# AC5: Process lifecycle — start, stop, health check
# ---------------------------------------------------------------------------


class TestLifecycleStart:
    """start() transitions IDLE → STARTING → READY."""

    def test_initial_status_is_idle(self, worker: MediaWorker):
        assert worker.status == WorkerStatus.IDLE

    @pytest.mark.asyncio
    async def test_start_reaches_ready(self, worker: MediaWorker):
        await worker.start()
        assert worker.status == WorkerStatus.READY
        await worker.stop()

    @pytest.mark.asyncio
    async def test_start_bad_command_raises(self, tmp_path: Path):
        bad_worker = MediaWorker(
            name="bad",
            command=["nonexistent_binary_xyz"],
            workdir=tmp_path,
            startup_timeout=2.0,
        )
        with pytest.raises(WorkerStartError):
            await bad_worker.start()
        assert bad_worker.status == WorkerStatus.ERROR

    @pytest.mark.asyncio
    async def test_start_unresponsive_raises(self, tmp_path: Path):
        """Worker that doesn't respond to ping within timeout."""
        unresponsive = MediaWorker(
            name="unresponsive",
            command=[sys.executable, "-c", "import time; time.sleep(60)"],
            workdir=tmp_path,
            startup_timeout=0.5,
        )
        with pytest.raises(WorkerStartError):
            await unresponsive.start()
        assert unresponsive.status == WorkerStatus.ERROR


class TestLifecycleStop:
    """stop() transitions READY → STOPPED."""

    @pytest.mark.asyncio
    async def test_stop_reaches_stopped(self, started_worker: MediaWorker):
        await started_worker.stop()
        assert started_worker.status == WorkerStatus.STOPPED

    @pytest.mark.asyncio
    async def test_stop_idempotent(self, started_worker: MediaWorker):
        await started_worker.stop()
        await started_worker.stop()
        assert started_worker.status == WorkerStatus.STOPPED

    @pytest.mark.asyncio
    async def test_stop_force_kills_unresponsive(self, tmp_path: Path):
        """Worker that ignores shutdown should be force-killed."""
        # Use a script that reads stdin but never responds to shutdown
        hang_script = tmp_path / "hang_worker.py"
        hang_script.write_text(
            "import json, sys\n"
            "for line in sys.stdin:\n"
            "    req = json.loads(line)\n"
            '    if req["method"] == "ping":\n'
            '        print(json.dumps({"id": req["id"], "result": {"status": "ok"}, "metadata": {}}), flush=True)\n'
            "    # ignore shutdown — just keep reading\n"
        )
        worker = MediaWorker(
            name="hang",
            command=[sys.executable, str(hang_script)],
            workdir=tmp_path,
            startup_timeout=5.0,
        )
        await worker.start()
        assert worker.status == WorkerStatus.READY
        await worker.stop(timeout=1.0)
        assert worker.status == WorkerStatus.STOPPED


class TestHealthCheck:
    """health_check() sends ping and returns bool."""

    @pytest.mark.asyncio
    async def test_health_check_when_ready(self, started_worker: MediaWorker):
        result = await started_worker.health_check()
        assert result is True

    @pytest.mark.asyncio
    async def test_health_check_when_stopped(self, worker: MediaWorker):
        result = await worker.health_check()
        assert result is False


# ---------------------------------------------------------------------------
# AC6: Message queue and async communication — send/receive
# ---------------------------------------------------------------------------


class TestSendReceive:
    """send() writes request to stdin, awaits response on stdout."""

    @pytest.mark.asyncio
    async def test_send_ping(self, started_worker: MediaWorker):
        req = WorkerRequest(method="ping")
        resp = await started_worker.send(req)
        assert isinstance(resp, WorkerResponse)
        assert resp.id == req.id
        assert resp.result == {"status": "ok"}

    @pytest.mark.asyncio
    async def test_send_render(self, started_worker: MediaWorker):
        req = WorkerRequest(
            method="render",
            params={"prompt": "A torchlit corridor", "width": 512, "height": 512},
        )
        resp = await started_worker.send(req)
        assert resp.id == req.id
        assert resp.result is not None
        assert resp.result["image_path"] == "/tmp/test.png"
        assert resp.result["width"] == 512

    @pytest.mark.asyncio
    async def test_send_unknown_method_returns_error(self, started_worker: MediaWorker):
        req = WorkerRequest(method="nonexistent")
        resp = await started_worker.send(req)
        assert resp.error is not None
        assert resp.error.code == "UNKNOWN_METHOD"

    @pytest.mark.asyncio
    async def test_send_preserves_request_id(self, started_worker: MediaWorker):
        req = WorkerRequest(id="my-custom-id", method="ping")
        resp = await started_worker.send(req)
        assert resp.id == "my-custom-id"

    @pytest.mark.asyncio
    async def test_send_metadata_returned(self, started_worker: MediaWorker):
        req = WorkerRequest(method="render", params={"width": 256, "height": 256})
        resp = await started_worker.send(req)
        assert "elapsed_ms" in resp.metadata

    @pytest.mark.asyncio
    async def test_status_busy_during_send(self, started_worker: MediaWorker):
        """Worker transitions to BUSY while awaiting response."""
        req = WorkerRequest(method="slow", params={"delay": 0.5})
        task = asyncio.create_task(started_worker.send(req))
        await asyncio.sleep(0.1)
        assert started_worker.status == WorkerStatus.BUSY
        await task

    @pytest.mark.asyncio
    async def test_status_ready_after_send(self, started_worker: MediaWorker):
        req = WorkerRequest(method="ping")
        await started_worker.send(req)
        assert started_worker.status == WorkerStatus.READY


# ---------------------------------------------------------------------------
# AC4: Error handling and timeout management
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """Timeouts, crashes, protocol errors."""

    @pytest.mark.asyncio
    async def test_send_when_not_ready_raises(self, worker: MediaWorker):
        """send() on IDLE worker raises WorkerNotReady."""
        req = WorkerRequest(method="ping")
        with pytest.raises(WorkerNotReady):
            await worker.send(req)

    @pytest.mark.asyncio
    async def test_timeout_raises_and_sets_error_status(self, tmp_path: Path):
        """Request that exceeds timeout triggers WorkerTimeoutError."""
        worker = MediaWorker(
            name="slow",
            command=ECHO_WORKER,
            workdir=tmp_path,
            default_timeout=0.3,
            startup_timeout=5.0,
        )
        await worker.start()
        req = WorkerRequest(method="slow", params={"delay": 10})
        with pytest.raises(WorkerTimeoutError):
            await worker.send(req)
        assert worker.status == WorkerStatus.ERROR
        await worker.stop()

    @pytest.mark.asyncio
    async def test_request_level_timeout_overrides_default(self, tmp_path: Path):
        """Per-request timeout takes precedence over default_timeout."""
        worker = MediaWorker(
            name="timeout-test",
            command=ECHO_WORKER,
            workdir=tmp_path,
            default_timeout=30.0,
            startup_timeout=5.0,
        )
        await worker.start()
        req = WorkerRequest(method="slow", params={"delay": 10}, timeout=1)
        with pytest.raises(WorkerTimeoutError):
            await worker.send(req)
        await worker.stop()

    @pytest.mark.asyncio
    async def test_subprocess_crash_detected(self, started_worker: MediaWorker):
        """Worker that exits unexpectedly should be detected."""
        req = WorkerRequest(method="crash")
        with pytest.raises((WorkerCrashedError, WorkerTimeoutError, WorkerError)):
            await started_worker.send(req)

    @pytest.mark.asyncio
    async def test_stderr_does_not_corrupt_protocol(self, started_worker: MediaWorker):
        """Stderr output must not interfere with JSON-line protocol."""
        req = WorkerRequest(method="stderr_noise")
        resp = await started_worker.send(req)
        assert resp.id == req.id
        assert resp.result == {"status": "ok"}


# ---------------------------------------------------------------------------
# Worker name and properties
# ---------------------------------------------------------------------------


class TestWorkerProperties:
    """MediaWorker exposes name and workdir."""

    def test_name_property(self, worker: MediaWorker):
        assert worker.name == "test-echo"

    def test_command_stored(self, worker: MediaWorker):
        assert worker.command == ECHO_WORKER


# ---------------------------------------------------------------------------
# Edge cases (VERIFY phase)
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Additional edge-case tests added during VERIFY phase."""

    @pytest.mark.asyncio
    async def test_multiple_sequential_sends(self, started_worker: MediaWorker):
        """Multiple requests in sequence should all succeed."""
        for i in range(5):
            req = WorkerRequest(method="ping")
            resp = await started_worker.send(req)
            assert resp.id == req.id
            assert resp.result == {"status": "ok"}
        assert started_worker.status == WorkerStatus.READY

    @pytest.mark.asyncio
    async def test_send_after_error_response_still_ready(
        self, started_worker: MediaWorker
    ):
        """Worker receiving an error response (not crash) stays READY."""
        req = WorkerRequest(method="nonexistent")
        resp = await started_worker.send(req)
        assert resp.error is not None
        assert started_worker.status == WorkerStatus.READY
        # Can still send another request
        req2 = WorkerRequest(method="ping")
        resp2 = await started_worker.send(req2)
        assert resp2.result == {"status": "ok"}

    @pytest.mark.asyncio
    async def test_start_twice_without_stop(self, worker: MediaWorker):
        """Calling start() on an already-started worker should not crash.
        Implementation may raise or be idempotent — either is acceptable."""
        await worker.start()
        assert worker.status == WorkerStatus.READY
        # Second start — should either work or raise, not hang
        try:
            await worker.start()
        except WorkerError:
            pass
        await worker.stop()

    @pytest.mark.asyncio
    async def test_stop_on_idle_worker(self, worker: MediaWorker):
        """stop() on a never-started worker should not raise."""
        await worker.stop()
        assert worker.status == WorkerStatus.STOPPED

    @pytest.mark.asyncio
    async def test_command_is_defensive_copy(self, worker: MediaWorker):
        """command property should return a copy, not the internal list."""
        cmd = worker.command
        cmd.append("extra")
        assert worker.command == ECHO_WORKER

    @pytest.mark.asyncio
    async def test_worker_render_with_empty_params(self, started_worker: MediaWorker):
        """Render with empty params dict should still work."""
        req = WorkerRequest(method="render", params={})
        resp = await started_worker.send(req)
        assert resp.result is not None
        assert resp.result["image_path"] == "/tmp/test.png"
