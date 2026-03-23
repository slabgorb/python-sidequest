"""Tests for playtest runner — story 54-3.

Wires CDPObserver and WSActor into a ReAct playbook loop for
automated game playtesting.

Tests cover:
- Runner initialization with genre and player_id (AC1)
- Step execution: send action via WS, observe via CDP (AC2)
- Screenshot capture at each step (AC3)
- Report generation with timing data (AC4)
- Multi-step playbook execution (AC5)
- Error handling for failed steps (AC6)
"""

from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import AsyncMock, patch, MagicMock

import pytest

from sidequest.playtest.runner import (
    PlaytestRunner,
    PlaytestStep,
    StepResult,
)


# -- Fixtures -----------------------------------------------------------------


def _make_runner(genre: str = "low_fantasy") -> PlaytestRunner:
    """Create a runner with mocked connections."""
    return PlaytestRunner(
        genre=genre,
        player_id="test-agent",
        ws_url="ws://localhost:8765/ws",
        cdp_port=9222,
    )


def _make_step(name: str = "Test Step", action: str = "look around", expect: str = "") -> PlaytestStep:
    """Create a playbook step."""
    return PlaytestStep(name=name, action=action, expect=expect)


# -- AC1: Runner initialization -----------------------------------------------


class TestRunnerInit:
    """PlaytestRunner accepts genre, player_id, and connection params."""

    def test_stores_genre(self):
        runner = _make_runner("mutant_wasteland")
        assert runner.genre == "mutant_wasteland"

    def test_stores_player_id(self):
        runner = PlaytestRunner(genre="low_fantasy", player_id="bot-1")
        assert runner.player_id == "bot-1"

    def test_default_player_id(self):
        runner = PlaytestRunner(genre="low_fantasy")
        assert runner.player_id  # has a default

    def test_stores_ws_url(self):
        runner = PlaytestRunner(genre="low_fantasy", ws_url="ws://custom:9999/ws")
        assert runner.ws_url == "ws://custom:9999/ws"

    def test_stores_cdp_port(self):
        runner = PlaytestRunner(genre="low_fantasy", cdp_port=9333)
        assert runner.cdp_port == 9333


# -- AC2: Step execution ------------------------------------------------------


class TestStepExecution:
    """Execute a single playbook step: send action, collect narration, observe."""

    @pytest.mark.asyncio
    async def test_execute_step_sends_action(self):
        """Step sends the action text via WSActor."""
        runner = _make_runner()
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()
        runner._ws.send_action = AsyncMock(return_value="You look around the room.")
        runner._cdp.get_narrative_text = AsyncMock(return_value="You look around the room.")
        runner._cdp.take_screenshot = AsyncMock(return_value=b"\x89PNG")

        step = _make_step(action="look around")
        result = await runner.execute_step(step)

        runner._ws.send_action.assert_called_once_with("look around")

    @pytest.mark.asyncio
    async def test_execute_step_returns_result(self):
        """Step execution returns a StepResult with narration."""
        runner = _make_runner()
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()
        runner._ws.send_action = AsyncMock(return_value="The tavern is warm.")
        runner._cdp.get_narrative_text = AsyncMock(return_value="The tavern is warm.")
        runner._cdp.take_screenshot = AsyncMock(return_value=b"\x89PNG")

        step = _make_step(name="Enter Tavern", action="enter tavern")
        result = await runner.execute_step(step)

        assert isinstance(result, StepResult)
        assert result.name == "Enter Tavern"
        assert "tavern" in result.narration.lower()

    @pytest.mark.asyncio
    async def test_execute_step_checks_expect(self):
        """When step has an expect string, result.status reflects match."""
        runner = _make_runner()
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()
        runner._ws.send_action = AsyncMock(return_value="You see a dragon.")
        runner._cdp.get_narrative_text = AsyncMock(return_value="You see a dragon.")
        runner._cdp.take_screenshot = AsyncMock(return_value=b"\x89PNG")

        step = _make_step(action="look", expect="dragon")
        result = await runner.execute_step(step)
        assert result.status == "pass"

    @pytest.mark.asyncio
    async def test_execute_step_fails_expect(self):
        """When expect string is NOT found, status is 'fail'."""
        runner = _make_runner()
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()
        runner._ws.send_action = AsyncMock(return_value="The room is empty.")
        runner._cdp.get_narrative_text = AsyncMock(return_value="The room is empty.")
        runner._cdp.take_screenshot = AsyncMock(return_value=b"\x89PNG")

        step = _make_step(action="look", expect="dragon")
        result = await runner.execute_step(step)
        assert result.status == "fail"


# -- AC3: Screenshot capture --------------------------------------------------


class TestScreenshots:
    """CDPObserver takes a screenshot at each step."""

    @pytest.mark.asyncio
    async def test_screenshot_captured(self):
        """Step result includes screenshot bytes."""
        runner = _make_runner()
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()
        runner._ws.send_action = AsyncMock(return_value="Narration text.")
        runner._cdp.get_narrative_text = AsyncMock(return_value="Narration text.")
        fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 50
        runner._cdp.take_screenshot = AsyncMock(return_value=fake_png)

        step = _make_step()
        result = await runner.execute_step(step)
        assert result.screenshot is not None
        assert result.screenshot[:4] == b"\x89PNG"

    @pytest.mark.asyncio
    async def test_screenshot_saved_to_output_dir(self, tmp_path):
        """Screenshots are saved to output_dir/{step_index}.png."""
        runner = _make_runner()
        runner.output_dir = tmp_path
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()
        runner._ws.send_action = AsyncMock(return_value="Text.")
        runner._cdp.get_narrative_text = AsyncMock(return_value="Text.")
        fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 50
        runner._cdp.take_screenshot = AsyncMock(return_value=fake_png)

        step = _make_step(name="Step One")
        result = await runner.execute_step(step, step_index=0)
        assert (tmp_path / "step_000_step_one.png").exists()


# -- AC4: Report generation ---------------------------------------------------


class TestReport:
    """Runner produces a structured report after playbook execution."""

    @pytest.mark.asyncio
    async def test_run_playbook_returns_report(self):
        """run_playbook returns a dict with metadata and steps."""
        runner = _make_runner()
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()
        runner._ws.send_action = AsyncMock(return_value="Response.")
        runner._cdp.get_narrative_text = AsyncMock(return_value="Response.")
        runner._cdp.take_screenshot = AsyncMock(return_value=b"\x89PNG")

        steps = [_make_step("Step 1", "action 1"), _make_step("Step 2", "action 2")]
        report = await runner.run_playbook(steps)

        assert "metadata" in report
        assert "steps" in report
        assert report["metadata"]["genre"] == "low_fantasy"
        assert len(report["steps"]) == 2

    @pytest.mark.asyncio
    async def test_report_includes_timing(self):
        """Each step in the report has timing data."""
        runner = _make_runner()
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()
        runner._ws.send_action = AsyncMock(return_value="Response.")
        runner._cdp.get_narrative_text = AsyncMock(return_value="Response.")
        runner._cdp.take_screenshot = AsyncMock(return_value=b"\x89PNG")

        steps = [_make_step("Timed Step", "do thing")]
        report = await runner.run_playbook(steps)

        step_report = report["steps"][0]
        assert "timing" in step_report
        assert "total_ms" in step_report["timing"]

    @pytest.mark.asyncio
    async def test_report_has_player_id(self):
        """Report metadata includes the player_id."""
        runner = _make_runner()
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()
        runner._ws.send_action = AsyncMock(return_value="Response.")
        runner._cdp.get_narrative_text = AsyncMock(return_value="Response.")
        runner._cdp.take_screenshot = AsyncMock(return_value=b"\x89PNG")

        steps = [_make_step()]
        report = await runner.run_playbook(steps)
        assert report["metadata"]["player_id"] == "test-agent"


# -- AC5: Multi-step playbook -------------------------------------------------


class TestMultiStep:
    """Run multiple steps in sequence."""

    @pytest.mark.asyncio
    async def test_steps_execute_in_order(self):
        """Steps execute sequentially, collecting results."""
        runner = _make_runner()
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()

        responses = ["First response.", "Second response.", "Third response."]
        runner._ws.send_action = AsyncMock(side_effect=responses)
        runner._cdp.get_narrative_text = AsyncMock(side_effect=responses)
        runner._cdp.take_screenshot = AsyncMock(return_value=b"\x89PNG")

        steps = [
            _make_step("Step 1", "action 1"),
            _make_step("Step 2", "action 2"),
            _make_step("Step 3", "action 3"),
        ]
        report = await runner.run_playbook(steps)

        assert len(report["steps"]) == 3
        assert report["steps"][0]["name"] == "Step 1"
        assert report["steps"][1]["name"] == "Step 2"
        assert report["steps"][2]["name"] == "Step 3"

    @pytest.mark.asyncio
    async def test_failed_step_continues(self):
        """A failed expect doesn't stop the playbook."""
        runner = _make_runner()
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()
        runner._ws.send_action = AsyncMock(side_effect=["No match here.", "Found dragon!"])
        runner._cdp.get_narrative_text = AsyncMock(side_effect=["No match here.", "Found dragon!"])
        runner._cdp.take_screenshot = AsyncMock(return_value=b"\x89PNG")

        steps = [
            _make_step("Miss", "look", expect="dragon"),
            _make_step("Hit", "look again", expect="dragon"),
        ]
        report = await runner.run_playbook(steps)

        assert report["steps"][0]["status"] == "fail"
        assert report["steps"][1]["status"] == "pass"


# -- AC6: Error handling ------------------------------------------------------


class TestErrorHandling:
    """Runner handles step errors gracefully."""

    @pytest.mark.asyncio
    async def test_ws_error_captured_in_result(self):
        """If WSActor raises, step result captures the error."""
        runner = _make_runner()
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()
        runner._ws.send_action = AsyncMock(side_effect=Exception("Connection lost"))
        runner._cdp.take_screenshot = AsyncMock(return_value=b"\x89PNG")

        step = _make_step("Broken Step", "do thing")
        result = await runner.execute_step(step)
        assert result.status == "error"
        assert "Connection lost" in result.error

    @pytest.mark.asyncio
    async def test_cdp_error_does_not_crash(self):
        """If CDPObserver screenshot fails, step still completes."""
        runner = _make_runner()
        runner._ws = AsyncMock()
        runner._cdp = AsyncMock()
        runner._ws.send_action = AsyncMock(return_value="Response works.")
        runner._cdp.get_narrative_text = AsyncMock(return_value="Response works.")
        runner._cdp.take_screenshot = AsyncMock(side_effect=Exception("CDP gone"))

        step = _make_step()
        result = await runner.execute_step(step)
        # Step should still have narration even if screenshot failed
        assert result.narration == "Response works."
        assert result.screenshot is None


# -- Data model ---------------------------------------------------------------


class TestDataModel:
    """PlaytestStep and StepResult data classes."""

    def test_step_has_fields(self):
        step = PlaytestStep(name="Test", action="do thing", expect="result")
        assert step.name == "Test"
        assert step.action == "do thing"
        assert step.expect == "result"

    def test_step_expect_defaults_empty(self):
        step = PlaytestStep(name="Test", action="do thing")
        assert step.expect == ""

    def test_result_has_fields(self):
        result = StepResult(
            name="Test",
            status="pass",
            narration="Some text.",
            screenshot=b"\x89PNG",
            timing_ms=150.0,
            error="",
        )
        assert result.name == "Test"
        assert result.status == "pass"
        assert result.timing_ms == 150.0
