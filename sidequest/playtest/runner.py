"""Playtest runner — wires CDP observer + WS actor into a ReAct playbook loop.

Executes a sequence of playbook steps against a running game server and client,
sending player actions via WebSocket and observing results via CDP screenshots.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class PlaytestStep:
    """A single step in a playtest playbook."""

    name: str
    action: str
    expect: str = ""


@dataclass
class StepResult:
    """Result of executing a single playtest step."""

    name: str
    status: str  # "pass", "fail", "error"
    narration: str = ""
    screenshot: bytes | None = None
    timing_ms: float = 0.0
    error: str = ""


def _slugify(name: str) -> str:
    """Convert step name to filesystem-safe slug."""
    slug = name.lower().strip()
    slug = re.sub(r"[^a-z0-9]+", "_", slug)
    return slug.strip("_")


class PlaytestRunner:
    """Runs a playtest playbook using CDP observer and WS actor."""

    def __init__(
        self,
        genre: str,
        player_id: str = "playtest-agent",
        ws_url: str = "ws://localhost:8765/ws",
        cdp_port: int = 9222,
    ) -> None:
        self.genre = genre
        self.player_id = player_id
        self.ws_url = ws_url
        self.cdp_port = cdp_port
        self.output_dir: Path | None = None
        self._ws = None
        self._cdp = None

    async def execute_step(
        self, step: PlaytestStep, step_index: int | None = None
    ) -> StepResult:
        """Execute a single playbook step."""
        start = time.monotonic()
        narration = ""
        screenshot = None
        status = "pass"
        error = ""

        try:
            narration = await self._ws.send_action(step.action)
        except Exception as e:
            return StepResult(
                name=step.name,
                status="error",
                narration="",
                screenshot=None,
                timing_ms=(time.monotonic() - start) * 1000,
                error=str(e),
            )

        # Take screenshot (non-fatal if it fails)
        try:
            screenshot = await self._cdp.take_screenshot()
        except Exception:
            screenshot = None

        # Save screenshot to disk if output_dir is set
        if screenshot and self.output_dir is not None and step_index is not None:
            slug = _slugify(step.name)
            path = self.output_dir / f"step_{step_index:03d}_{slug}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(screenshot)

        # Check expect
        if step.expect:
            if step.expect.lower() in narration.lower():
                status = "pass"
            else:
                status = "fail"

        elapsed = (time.monotonic() - start) * 1000

        return StepResult(
            name=step.name,
            status=status,
            narration=narration,
            screenshot=screenshot,
            timing_ms=elapsed,
            error=error,
        )

    async def run_playbook(self, steps: list[PlaytestStep]) -> dict:
        """Execute all steps and return a structured report."""
        start_time = datetime.now(timezone.utc)
        results: list[StepResult] = []

        for i, step in enumerate(steps):
            result = await self.execute_step(step, step_index=i)
            results.append(result)

        return {
            "metadata": {
                "genre": self.genre,
                "player_id": self.player_id,
                "timestamp": start_time.isoformat(),
            },
            "steps": [
                {
                    "name": r.name,
                    "status": r.status,
                    "narration": r.narration,
                    "timing": {"total_ms": r.timing_ms},
                    "error": r.error,
                }
                for r in results
            ],
        }
