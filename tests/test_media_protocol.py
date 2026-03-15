"""Tests for media worker JSON-line protocol models.

Story 3-3: Media worker subprocess pattern — JSON stdin/stdout protocol
RED phase — these tests define the protocol Pydantic models.

Acceptance criteria covered:
  AC1: Request envelope structure (id, method, params, timeout)
  AC2: Response envelope structure (id, result/error, metadata)
  AC8: Type-safe Pydantic models for request/response
"""

import pytest
from pydantic import ValidationError

from sidequest.media.protocol import (
    ErrorDetail,
    WorkerRequest,
    WorkerResponse,
    WorkerStatus,
)


# ---------------------------------------------------------------------------
# WorkerRequest
# ---------------------------------------------------------------------------


class TestWorkerRequest:
    """AC1: Request envelope — id, method, params, timeout."""

    def test_minimal_request(self):
        req = WorkerRequest(method="ping")
        assert req.method == "ping"
        assert req.params == {}
        assert req.timeout is None

    def test_id_auto_generated(self):
        req = WorkerRequest(method="ping")
        assert isinstance(req.id, str)
        assert len(req.id) == 12

    def test_id_is_unique(self):
        r1 = WorkerRequest(method="ping")
        r2 = WorkerRequest(method="ping")
        assert r1.id != r2.id

    def test_explicit_id(self):
        req = WorkerRequest(id="custom123", method="render")
        assert req.id == "custom123"

    def test_params_round_trip(self):
        params = {"prompt": "A torchlit corridor", "width": 512}
        req = WorkerRequest(method="render", params=params)
        assert req.params == params

    def test_timeout_field(self):
        req = WorkerRequest(method="render", timeout=60)
        assert req.timeout == 60

    def test_json_serialization(self):
        req = WorkerRequest(id="abc123", method="render", params={"width": 512})
        raw = req.model_dump_json()
        restored = WorkerRequest.model_validate_json(raw)
        assert restored.id == "abc123"
        assert restored.method == "render"
        assert restored.params == {"width": 512}

    def test_dict_round_trip(self):
        req = WorkerRequest(method="ping")
        data = req.model_dump()
        restored = WorkerRequest.model_validate(data)
        assert restored == req

    def test_method_is_required(self):
        with pytest.raises(ValidationError):
            WorkerRequest()  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# ErrorDetail
# ---------------------------------------------------------------------------


class TestErrorDetail:
    """Structured error model."""

    def test_create_error(self):
        err = ErrorDetail(code="GENERATION_FAILED", message="CUDA out of memory")
        assert err.code == "GENERATION_FAILED"
        assert err.message == "CUDA out of memory"

    def test_json_round_trip(self):
        err = ErrorDetail(code="TIMEOUT", message="Request timed out")
        raw = err.model_dump_json()
        restored = ErrorDetail.model_validate_json(raw)
        assert restored == err

    def test_code_is_required(self):
        with pytest.raises(ValidationError):
            ErrorDetail(message="missing code")  # type: ignore[call-arg]

    def test_message_is_required(self):
        with pytest.raises(ValidationError):
            ErrorDetail(code="ERR")  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# WorkerResponse — result XOR error invariant
# ---------------------------------------------------------------------------


class TestWorkerResponse:
    """AC2: Response envelope — id, result/error, metadata."""

    def test_success_response(self):
        resp = WorkerResponse(
            id="abc123",
            result={"image_path": "/tmp/test.png", "width": 512, "height": 512},
        )
        assert resp.result is not None
        assert resp.error is None
        assert resp.metadata == {}

    def test_error_response(self):
        resp = WorkerResponse(
            id="abc123",
            error=ErrorDetail(code="FAILED", message="Something broke"),
        )
        assert resp.error is not None
        assert resp.result is None

    def test_metadata_preserved(self):
        resp = WorkerResponse(
            id="abc123",
            result={"status": "ok"},
            metadata={"elapsed_ms": 3200, "model": "sdxl-turbo"},
        )
        assert resp.metadata["elapsed_ms"] == 3200
        assert resp.metadata["model"] == "sdxl-turbo"

    def test_both_result_and_error_rejected(self):
        """Invariant: exactly one of result or error must be set."""
        with pytest.raises(ValidationError, match="exactly one"):
            WorkerResponse(
                id="abc123",
                result={"status": "ok"},
                error=ErrorDetail(code="ERR", message="oops"),
            )

    def test_neither_result_nor_error_rejected(self):
        """Invariant: exactly one of result or error must be set."""
        with pytest.raises(ValidationError, match="exactly one"):
            WorkerResponse(id="abc123")

    def test_json_serialization_success(self):
        resp = WorkerResponse(
            id="abc123",
            result={"image_path": "/tmp/test.png"},
            metadata={"elapsed_ms": 100},
        )
        raw = resp.model_dump_json()
        restored = WorkerResponse.model_validate_json(raw)
        assert restored.id == "abc123"
        assert restored.result == {"image_path": "/tmp/test.png"}

    def test_json_serialization_error(self):
        resp = WorkerResponse(
            id="abc123",
            error=ErrorDetail(code="TIMEOUT", message="Too slow"),
        )
        raw = resp.model_dump_json()
        restored = WorkerResponse.model_validate_json(raw)
        assert restored.error.code == "TIMEOUT"

    def test_id_is_required(self):
        with pytest.raises(ValidationError):
            WorkerResponse(result={"status": "ok"})  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# WorkerStatus enum
# ---------------------------------------------------------------------------


class TestWorkerStatus:
    """Lifecycle states of a media worker process."""

    def test_all_states_exist(self):
        assert WorkerStatus.IDLE == "idle"
        assert WorkerStatus.STARTING == "starting"
        assert WorkerStatus.READY == "ready"
        assert WorkerStatus.BUSY == "busy"
        assert WorkerStatus.ERROR == "error"
        assert WorkerStatus.STOPPED == "stopped"

    def test_states_are_distinct(self):
        states = [
            WorkerStatus.IDLE,
            WorkerStatus.STARTING,
            WorkerStatus.READY,
            WorkerStatus.BUSY,
            WorkerStatus.ERROR,
            WorkerStatus.STOPPED,
        ]
        assert len(set(states)) == 6

    def test_status_is_string_enum(self):
        assert isinstance(WorkerStatus.IDLE, str)


# ---------------------------------------------------------------------------
# Edge cases (VERIFY phase)
# ---------------------------------------------------------------------------


class TestProtocolEdgeCases:
    """Additional edge-case tests added during VERIFY phase."""

    def test_response_with_empty_result_dict(self):
        """Empty dict is a valid result (not None)."""
        resp = WorkerResponse(id="abc", result={})
        assert resp.result == {}
        assert resp.error is None

    def test_response_with_empty_metadata(self):
        resp = WorkerResponse(id="abc", result={"status": "ok"}, metadata={})
        assert resp.metadata == {}

    def test_request_with_nested_params(self):
        """Params can contain nested structures."""
        params = {"config": {"model": "sdxl", "steps": 20}, "tags": ["fantasy", "dark"]}
        req = WorkerRequest(method="render", params=params)
        assert req.params["config"]["model"] == "sdxl"
        # Round-trip
        restored = WorkerRequest.model_validate_json(req.model_dump_json())
        assert restored.params == params

    def test_response_result_none_with_error_is_valid(self):
        """Explicit result=None with error present is valid."""
        resp = WorkerResponse(
            id="abc",
            result=None,
            error=ErrorDetail(code="ERR", message="fail"),
        )
        assert resp.error is not None

    def test_request_timeout_zero_is_valid(self):
        """Timeout of 0 should be accepted by the model."""
        req = WorkerRequest(method="ping", timeout=0)
        assert req.timeout == 0

    def test_worker_status_from_string(self):
        """WorkerStatus can be constructed from string value."""
        assert WorkerStatus("idle") == WorkerStatus.IDLE
        assert WorkerStatus("ready") == WorkerStatus.READY
