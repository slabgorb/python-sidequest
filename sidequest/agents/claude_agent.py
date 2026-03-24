"""ClaudeAgent — subprocess wrapper for ``claude -p`` CLI sessions.

Provides two execution modes:

- **Headless**: ``claude -p`` subprocesses for production use
- **Tmux**: Visible tmux panes for debugging and evaluation

No API keys needed — uses a Claude Max subscription via the CLI.
"""

from __future__ import annotations

import asyncio
import enum
import json
import logging
import re
import subprocess
import uuid
from collections.abc import AsyncIterator

log = logging.getLogger(__name__)

# How long to wait for Claude to finish a response (seconds)
RESPONSE_TIMEOUT = 120

_SHELL_NOISE = re.compile(
    r"^(?:direnv:|export |source |Loading \.envrc|eval |Using |WARNING:).*$",
    re.MULTILINE,
)


def _strip_shell_noise(text: str) -> str:
    """Remove direnv/shell startup lines that leak into subprocess stdout."""
    cleaned = _SHELL_NOISE.sub("", text)
    # Collapse blank lines left behind
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


class AgentError(Exception):
    """Raised when a Claude agent returns a non-zero exit code."""


class AgentTimeoutError(AgentError):
    """Raised when a Claude agent exceeds its timeout."""


class ExecutionMode(enum.Enum):
    """How agents are executed."""

    HEADLESS = "headless"
    TMUX = "tmux"


class ClaudeAgent:
    """A Claude CLI agent session with two execution modes."""

    def __init__(
        self,
        name: str,
        system_prompt: str,
        *,
        mode: ExecutionMode = ExecutionMode.HEADLESS,
        model: str | None = "sonnet",
        session_id: str | None = None,
    ) -> None:
        self.name = name
        self.system_prompt = system_prompt
        self.mode = mode
        self.model = model
        self.session_id = session_id or str(uuid.uuid4())
        self._send_count = 0 if session_id is None else 1  # already primed if restored

    # -- Headless mode --------------------------------------------------------

    async def _send_headless(self, message: str) -> str:
        cmd = [
            "claude",
            "--setting-sources", "user",
            "-p",
            message,
            "--system-prompt",
            self.system_prompt,
            "--output-format",
            "json",
            "--permission-mode",
            "bypassPermissions",
        ]
        if self.model:
            cmd.extend(["--model", self.model])

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=RESPONSE_TIMEOUT)
        except asyncio.TimeoutError as exc:
            raise AgentTimeoutError(
                f"Agent '{self.name}' timed out after {RESPONSE_TIMEOUT}s"
            ) from exc

        if proc.returncode != 0:
            err_text = stderr.decode()
            raise AgentError(
                f"Agent '{self.name}' failed (exit {proc.returncode}): {err_text}"
            )

        self._send_count += 1

        # Parse JSON output, fall back to raw text
        raw = stdout.decode()
        raw = _strip_shell_noise(raw)
        try:
            data = json.loads(raw)
            return data.get("result", raw)
        except (json.JSONDecodeError, AttributeError):
            return raw

    # -- Tmux mode ------------------------------------------------------------

    def start(self) -> None:
        """Start the agent in tmux mode — creates a named tmux session."""
        if self.mode != ExecutionMode.TMUX:
            return
        subprocess.run(
            ["tmux", "new-session", "-d", "-s", f"sidequest-{self.name}"],
            capture_output=True,
            text=True,
        )

    def stop(self) -> None:
        """Stop the agent — kills the tmux session."""
        subprocess.run(
            ["tmux", "kill-session", "-t", f"sidequest-{self.name}"],
            capture_output=True,
            text=True,
        )

    def _send_tmux(self, message: str) -> str:
        target = f"sidequest-{self.name}"

        # Send the message via tmux send-keys
        subprocess.run(
            ["tmux", "send-keys", "-t", target, message, "Enter"],
            capture_output=True,
            text=True,
        )

        # Capture pane output
        result = subprocess.run(
            ["tmux", "capture-pane", "-t", target, "-p"],
            capture_output=True,
            text=True,
        )
        self._send_count += 1
        return result.stdout.strip()

    # -- Public API -----------------------------------------------------------

    async def send(self, message: str) -> str:
        """Send a message to the agent and return its response."""
        if self.mode == ExecutionMode.HEADLESS:
            return await self._send_headless(message)
        return self._send_tmux(message)

    async def send_streaming(self, message: str) -> AsyncIterator[str]:
        """Send a message and yield response chunks as they arrive via stream-json."""
        cmd = [
            "claude",
            "--setting-sources", "user",
            "-p",
            message,
            "--system-prompt",
            self.system_prompt,
            "--output-format",
            "stream-json",
            "--verbose",
            "--permission-mode",
            "bypassPermissions",
        ]
        if self.model:
            cmd.extend(["--model", self.model])

        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )

        yielded_from_assistant = False
        try:
            async for line in proc.stdout:
                text = line.decode().strip()
                if not text:
                    continue
                try:
                    event = json.loads(text)
                except json.JSONDecodeError:
                    log.debug("Unparseable stream-json line: %s", text)
                    continue
                # CLI stream-json emits assistant events with message.content
                if event.get("type") == "assistant":
                    msg = event.get("message", {})
                    for block in msg.get("content", []):
                        chunk = block.get("text", "")
                        if chunk:
                            yielded_from_assistant = True
                            yield chunk
                # Result event as fallback — only if no assistant events yielded
                elif event.get("type") == "result":
                    if not yielded_from_assistant:
                        result_text = event.get("result", "")
                        if result_text:
                            yield result_text
        finally:
            try:
                await asyncio.wait_for(proc.wait(), timeout=RESPONSE_TIMEOUT)
            except asyncio.TimeoutError:
                proc.kill()
                log.warning("Agent '%s' streaming subprocess killed after timeout", self.name)

            stale_reset = False

            # Read stderr and log on failure (don't swallow errors)
            try:
                err_bytes = await proc.stderr.read()
            except Exception:
                err_bytes = b""
            if err_bytes:
                err_text = err_bytes.decode(errors="replace")
                if proc.returncode != 0:
                    # Stale session recovery — match _send_headless behavior
                    if "No conversation found" in err_text and self._send_count > 0:
                        log.warning(
                            "Agent '%s' streaming session %s is stale — resetting",
                            self.name,
                            self.session_id,
                        )
                        self.session_id = str(uuid.uuid4())
                        self._send_count = 0
                        stale_reset = True
                    else:
                        log.warning(
                            "Agent '%s' streaming failed (exit %d): %s",
                            self.name,
                            proc.returncode,
                            err_text,
                        )
                else:
                    log.debug("Agent '%s' streaming stderr: %s", self.name, err_text)

            if not stale_reset:
                self._send_count += 1


# Alias for backward compatibility — tests import AgentSession
AgentSession = ClaudeAgent
