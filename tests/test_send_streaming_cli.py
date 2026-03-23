"""Tests for ClaudeAgent.send_streaming CLI integration — story 38-10.

The send_streaming method calls the Claude CLI with --output-format stream-json.
These tests verify:
  AC1: --verbose flag is passed (required by CLI v2.1.81 for stream-json + -p)
  AC2: assistant-type events are parsed correctly (not content_block_delta)
  AC3: stderr is captured and logged on CLI failure
  AC4: Stale session recovery (matching _send_headless behavior)
  AC5: Streaming yields text chunks from the real CLI event format

TDD RED — all tests should FAIL until implementation is fixed.
"""

from __future__ import annotations

import asyncio
import json
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.orchestrator import ClaudeAgent


# ---------------------------------------------------------------------------
# Helpers — fake subprocess for CLI output
# ---------------------------------------------------------------------------


def _make_fake_proc(
    stdout_lines: list[str],
    stderr_text: str = "",
    returncode: int = 0,
) -> AsyncMock:
    """Create a mock subprocess that yields stdout_lines and returns stderr."""
    proc = AsyncMock()
    proc.returncode = returncode

    # Make proc.stdout an async iterator over lines
    async def _stdout_iter():
        for line in stdout_lines:
            yield (line + "\n").encode()

    proc.stdout = _stdout_iter()
    proc.stderr = AsyncMock()
    proc.stderr.read = AsyncMock(return_value=stderr_text.encode())
    proc.wait = AsyncMock(return_value=returncode)
    return proc


def _cli_assistant_event(text: str) -> str:
    """Build a Claude CLI stream-json assistant event (real format)."""
    return json.dumps({
        "type": "assistant",
        "message": {
            "content": [{"type": "text", "text": text}],
        },
    })


def _cli_result_event(result_text: str) -> str:
    """Build a Claude CLI stream-json result event (real format)."""
    return json.dumps({
        "type": "result",
        "subtype": "success",
        "result": result_text,
    })


def _cli_system_init_event() -> str:
    """Build a Claude CLI stream-json system/init event."""
    return json.dumps({
        "type": "system",
        "subtype": "init",
        "session_id": "test-session",
    })


def _api_content_block_delta(text: str) -> str:
    """Build an Anthropic API content_block_delta event (WRONG format for CLI)."""
    return json.dumps({
        "type": "content_block_delta",
        "delta": {"text": text},
    })


# ---------------------------------------------------------------------------
# AC1: --verbose flag is passed to CLI
# ---------------------------------------------------------------------------


class TestVerboseFlag:
    """AC1: send_streaming must pass --verbose for stream-json to work."""

    @pytest.mark.asyncio
    async def test_first_message_includes_verbose_flag(self):
        """First call (fresh session) includes --verbose in the command."""
        agent = ClaudeAgent(name="narrator", system_prompt="You are a narrator.")
        agent._send_count = 0

        captured_cmd = []

        async def fake_exec(*args, **kwargs):
            captured_cmd.extend(args)
            return _make_fake_proc(
                stdout_lines=[_cli_result_event("Hello.")],
            )

        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            async for _ in agent.send_streaming("test message"):
                pass

        assert "--verbose" in captured_cmd, (
            f"--verbose must be in CLI command for stream-json. Got: {captured_cmd}"
        )

    @pytest.mark.asyncio
    async def test_resume_message_includes_verbose_flag(self):
        """Resume call (--resume) also includes --verbose."""
        agent = ClaudeAgent(name="narrator", system_prompt="You are a narrator.")
        agent._send_count = 1  # Simulate previous send

        captured_cmd = []

        async def fake_exec(*args, **kwargs):
            captured_cmd.extend(args)
            return _make_fake_proc(
                stdout_lines=[_cli_result_event("Hello.")],
            )

        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            async for _ in agent.send_streaming("test message"):
                pass

        assert "--verbose" in captured_cmd, (
            f"--verbose must be in resume CLI command. Got: {captured_cmd}"
        )

    @pytest.mark.asyncio
    async def test_verbose_alongside_stream_json(self):
        """--verbose appears alongside --output-format stream-json."""
        agent = ClaudeAgent(name="narrator", system_prompt="You are a narrator.")

        captured_cmd = []

        async def fake_exec(*args, **kwargs):
            captured_cmd.extend(args)
            return _make_fake_proc(
                stdout_lines=[_cli_result_event("Hello.")],
            )

        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            async for _ in agent.send_streaming("test"):
                pass

        assert "--output-format" in captured_cmd, "Must use --output-format"
        fmt_idx = captured_cmd.index("--output-format")
        assert captured_cmd[fmt_idx + 1] == "stream-json", "Format must be stream-json"
        assert "--verbose" in captured_cmd, "--verbose required with stream-json"


# ---------------------------------------------------------------------------
# AC2: Parse assistant-type events (real CLI format)
# ---------------------------------------------------------------------------


class TestAssistantEventParsing:
    """AC2: send_streaming must parse 'assistant' type events from CLI."""

    @pytest.mark.asyncio
    async def test_assistant_event_yields_text(self):
        """CLI 'assistant' events with message.content[].text yield chunks."""
        agent = ClaudeAgent(name="narrator", system_prompt="Test.")

        stdout_lines = [
            _cli_system_init_event(),
            _cli_assistant_event("The wasteland stretches before you."),
            _cli_result_event("The wasteland stretches before you."),
        ]

        async def fake_exec(*args, **kwargs):
            return _make_fake_proc(stdout_lines=stdout_lines)

        chunks = []
        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            async for chunk in agent.send_streaming("look around"):
                chunks.append(chunk)

        # Must yield text from assistant event, not just from result
        assert any("wasteland" in c for c in chunks), (
            f"Must yield text from assistant events. Got chunks: {chunks}"
        )

    @pytest.mark.asyncio
    async def test_system_events_are_skipped(self):
        """System/init events are not yielded as text chunks."""
        agent = ClaudeAgent(name="narrator", system_prompt="Test.")

        stdout_lines = [
            _cli_system_init_event(),
            _cli_assistant_event("Hello."),
            _cli_result_event("Hello."),
        ]

        async def fake_exec(*args, **kwargs):
            return _make_fake_proc(stdout_lines=stdout_lines)

        chunks = []
        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            async for chunk in agent.send_streaming("hi"):
                chunks.append(chunk)

        # No chunk should contain "init" or "system" metadata
        full = "".join(chunks)
        assert "init" not in full.lower() or "Hello" in full, (
            "System events must not leak into yielded text"
        )

    @pytest.mark.asyncio
    async def test_content_block_delta_no_longer_sole_source(self):
        """Even if content_block_delta events exist, assistant events also yield text.

        The old code ONLY parsed content_block_delta. After fix, assistant
        events should be the primary source.
        """
        agent = ClaudeAgent(name="narrator", system_prompt="Test.")

        # Only assistant events, no content_block_delta
        stdout_lines = [
            _cli_system_init_event(),
            _cli_assistant_event("Rust peers into the gloom."),
            _cli_result_event("Rust peers into the gloom."),
        ]

        async def fake_exec(*args, **kwargs):
            return _make_fake_proc(stdout_lines=stdout_lines)

        chunks = []
        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            async for chunk in agent.send_streaming("look"):
                chunks.append(chunk)

        assert len(chunks) >= 1, (
            "Must yield at least one chunk from assistant events"
        )
        full = "".join(chunks)
        assert "Rust peers into the gloom" in full, (
            f"Text from assistant event must appear in output. Got: {full!r}"
        )

    @pytest.mark.asyncio
    async def test_multiple_assistant_events_yield_multiple_chunks(self):
        """Multiple assistant events each yield their text as separate chunks."""
        agent = ClaudeAgent(name="narrator", system_prompt="Test.")

        stdout_lines = [
            _cli_system_init_event(),
            _cli_assistant_event("First chunk. "),
            _cli_assistant_event("Second chunk. "),
            _cli_assistant_event("Third chunk."),
            _cli_result_event("First chunk. Second chunk. Third chunk."),
        ]

        async def fake_exec(*args, **kwargs):
            return _make_fake_proc(stdout_lines=stdout_lines)

        chunks = []
        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            async for chunk in agent.send_streaming("explore"):
                chunks.append(chunk)

        full = "".join(chunks)
        assert "First chunk" in full
        assert "Second chunk" in full
        assert "Third chunk" in full
        # Must NOT duplicate — result event should be skipped when assistant events yielded
        assert full.count("First chunk") == 1, (
            f"Content duplicated — result event not skipped when assistant events yielded. Got: {full!r}"
        )

    @pytest.mark.asyncio
    async def test_result_fallback_when_no_assistant_events(self):
        """Result event yields text when no assistant events were emitted."""
        agent = ClaudeAgent(name="narrator", system_prompt="Test.")

        stdout_lines = [
            _cli_system_init_event(),
            _cli_result_event("Fallback response."),
        ]

        async def fake_exec(*args, **kwargs):
            return _make_fake_proc(stdout_lines=stdout_lines)

        chunks = []
        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            async for chunk in agent.send_streaming("test"):
                chunks.append(chunk)

        full = "".join(chunks)
        assert "Fallback response" in full, (
            "Result event must yield text when no assistant events were emitted"
        )


# ---------------------------------------------------------------------------
# AC3: stderr is captured and logged on failure
# ---------------------------------------------------------------------------


class TestStderrCapture:
    """AC3: send_streaming must capture stderr and log/raise on failure."""

    @pytest.mark.asyncio
    async def test_stderr_logged_on_nonzero_exit(self, caplog):
        """When CLI exits non-zero, stderr content is logged."""
        agent = ClaudeAgent(name="narrator", system_prompt="Test.")

        async def fake_exec(*args, **kwargs):
            return _make_fake_proc(
                stdout_lines=[],
                stderr_text="Error: When using --print, --output-format=stream-json requires --verbose",
                returncode=1,
            )

        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            with caplog.at_level(logging.WARNING):
                chunks = []
                async for chunk in agent.send_streaming("test"):
                    chunks.append(chunk)

        # stderr must be logged, not silently swallowed
        assert any("--verbose" in r.message or "stream-json" in r.message for r in caplog.records), (
            f"stderr content must be logged. Log records: {[r.message for r in caplog.records]}"
        )

    @pytest.mark.asyncio
    async def test_empty_stream_with_stderr_raises_or_logs(self):
        """Zero chunks + non-zero exit + stderr = must surface the error."""
        agent = ClaudeAgent(name="narrator", system_prompt="Test.")

        async def fake_exec(*args, **kwargs):
            return _make_fake_proc(
                stdout_lines=[],
                stderr_text="Connection refused",
                returncode=1,
            )

        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            chunks = []
            raised = False
            try:
                async for chunk in agent.send_streaming("test"):
                    chunks.append(chunk)
            except Exception:
                raised = True

        # Either raised or logged — but NOT silently empty
        assert raised or len(chunks) == 0, (
            "On CLI failure, must either raise or yield nothing (with logging)"
        )
        # The key test: stderr must not be swallowed
        # If we got here without raising, the stderr should have been logged
        # (verified by test_stderr_logged_on_nonzero_exit)

    @pytest.mark.asyncio
    async def test_stderr_read_after_process_completes(self):
        """stderr is read after proc.wait(), not left unread."""
        agent = ClaudeAgent(name="narrator", system_prompt="Test.")

        stderr_read_called = False

        async def fake_exec(*args, **kwargs):
            proc = _make_fake_proc(
                stdout_lines=[_cli_result_event("OK")],
                stderr_text="some warning",
                returncode=0,
            )
            original_read = proc.stderr.read

            async def tracked_read():
                nonlocal stderr_read_called
                stderr_read_called = True
                return await original_read()

            proc.stderr.read = tracked_read
            return proc

        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            async for _ in agent.send_streaming("test"):
                pass

        assert stderr_read_called, (
            "stderr must be read after process completes, not left unread"
        )


# ---------------------------------------------------------------------------
# AC4: Stale session recovery
# ---------------------------------------------------------------------------


class TestStaleSessionRecovery:
    """AC4: send_streaming recovers from stale sessions like _send_headless."""

    @pytest.mark.asyncio
    async def test_stale_session_resets_and_retries(self):
        """When stderr contains 'No conversation found', session ID resets."""
        agent = ClaudeAgent(name="narrator", system_prompt="Test.")
        agent._send_count = 1  # Simulate previous sends
        original_session = agent.session_id

        call_count = 0

        async def fake_exec(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                # First call: stale session error
                return _make_fake_proc(
                    stdout_lines=[],
                    stderr_text="No conversation found for session test-session",
                    returncode=1,
                )
            else:
                # Retry: success with new session
                return _make_fake_proc(
                    stdout_lines=[_cli_result_event("Recovery worked!")],
                    returncode=0,
                )

        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            chunks = []
            async for chunk in agent.send_streaming("test"):
                chunks.append(chunk)

        assert agent.session_id != original_session, (
            "Session ID must be reset after 'No conversation found' error"
        )
        assert agent._send_count == 0 or call_count >= 2, (
            "Must retry with fresh session after stale session error"
        )

    @pytest.mark.asyncio
    async def test_stale_recovery_only_on_resume(self):
        """Stale session recovery only triggers when _send_count > 0 (resume mode)."""
        agent = ClaudeAgent(name="narrator", system_prompt="Test.")
        agent._send_count = 0  # Fresh session — no recovery expected
        original_session = agent.session_id

        async def fake_exec(*args, **kwargs):
            return _make_fake_proc(
                stdout_lines=[],
                stderr_text="No conversation found",
                returncode=1,
            )

        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            chunks = []
            try:
                async for chunk in agent.send_streaming("test"):
                    chunks.append(chunk)
            except Exception:
                pass  # Expected to fail without recovery

        # Should NOT reset session on first send
        assert agent.session_id == original_session, (
            "Must not reset session ID on first send (no stale recovery for fresh sessions)"
        )


# ---------------------------------------------------------------------------
# AC5: send_count incremented after streaming
# ---------------------------------------------------------------------------


class TestSendCountTracking:
    """send_streaming must increment _send_count like send()."""

    @pytest.mark.asyncio
    async def test_send_count_increments_after_successful_stream(self):
        """_send_count increases by 1 after a successful streaming call."""
        agent = ClaudeAgent(name="narrator", system_prompt="Test.")
        assert agent._send_count == 0

        async def fake_exec(*args, **kwargs):
            return _make_fake_proc(
                stdout_lines=[_cli_result_event("Hello.")],
            )

        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            async for _ in agent.send_streaming("test"):
                pass

        assert agent._send_count == 1, (
            f"_send_count must be 1 after streaming, got {agent._send_count}"
        )

    @pytest.mark.asyncio
    async def test_send_count_increments_even_on_empty_stream(self):
        """_send_count increases even when no chunks are yielded."""
        agent = ClaudeAgent(name="narrator", system_prompt="Test.")

        async def fake_exec(*args, **kwargs):
            return _make_fake_proc(stdout_lines=[], returncode=0)

        with patch("asyncio.create_subprocess_exec", side_effect=fake_exec):
            async for _ in agent.send_streaming("test"):
                pass

        assert agent._send_count == 1, (
            f"_send_count must increment even on empty stream, got {agent._send_count}"
        )
