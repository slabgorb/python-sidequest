"""Tests for EngagementTracker (Story 33-12).

Verifies per-player silence tracking, engagement prompt injection,
cooldown logic, and meta-reaction activity counting.
"""

from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock, patch

import pytest

from sidequest.discord.engagement_tracker import EngagementTracker


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_tracker(
    player_ids: list[str] | None = None,
    character_names: dict[str, str] | None = None,
    silence_threshold: float = 180.0,
    cooldown: float = 300.0,
    check_interval: float = 30.0,
) -> EngagementTracker:
    """Build a tracker with sensible defaults for testing."""
    ids = player_ids or ["p1", "p2", "p3"]
    names = character_names or {pid: f"Char_{pid}" for pid in ids}
    return EngagementTracker(
        player_ids=ids,
        character_names=names,
        silence_threshold=silence_threshold,
        cooldown=cooldown,
        check_interval=check_interval,
    )


# ---------------------------------------------------------------------------
# AC1 – Records last-activity timestamps
# ---------------------------------------------------------------------------

class TestActivityTracking:
    def test_initial_timestamps_set(self):
        tracker = _make_tracker()
        for pid in ["p1", "p2", "p3"]:
            assert pid in tracker._last_activity

    def test_record_utterance_updates_timestamp(self):
        tracker = _make_tracker()
        old_ts = tracker._last_activity["p1"]
        # Nudge time forward
        tracker._last_activity["p1"] = old_ts - 10.0
        tracker.record_utterance("p1")
        assert tracker._last_activity["p1"] > old_ts - 10.0

    def test_record_meta_reaction_updates_timestamp(self):
        """AC5: Meta-reactions count as activity."""
        tracker = _make_tracker()
        tracker._last_activity["p2"] = time.monotonic() - 200.0
        tracker.record_meta_reaction("p2")
        # Should be recent now
        elapsed = time.monotonic() - tracker._last_activity["p2"]
        assert elapsed < 1.0

    def test_unknown_player_utterance_ignored(self):
        tracker = _make_tracker()
        # Should not raise
        tracker.record_utterance("unknown_player")


# ---------------------------------------------------------------------------
# AC2 & AC3 – Engagement prompt injection
# ---------------------------------------------------------------------------

class TestQuietPlayerDetection:
    def test_no_quiet_players_when_all_recent(self):
        tracker = _make_tracker(silence_threshold=180.0)
        quiet = tracker.get_quiet_players()
        assert quiet == []

    def test_detects_quiet_player(self):
        tracker = _make_tracker(silence_threshold=180.0)
        # Make p1 silent for longer than threshold
        tracker._last_activity["p1"] = time.monotonic() - 200.0
        quiet = tracker.get_quiet_players()
        assert "p1" in quiet

    def test_multiple_quiet_players(self):
        tracker = _make_tracker(silence_threshold=60.0)
        now = time.monotonic()
        tracker._last_activity["p1"] = now - 100.0
        tracker._last_activity["p2"] = now - 100.0
        quiet = tracker.get_quiet_players()
        assert set(quiet) == {"p1", "p2"}

    def test_build_engagement_prompt(self):
        tracker = _make_tracker()
        prompt = tracker.build_engagement_prompt("p1")
        assert "Char_p1" in prompt
        assert "quiet" in prompt.lower() or "engage" in prompt.lower()

    def test_engagement_prompt_is_narrator_instruction(self):
        """AC3: Prompt asks narrator to naturally address the player."""
        tracker = _make_tracker()
        prompt = tracker.build_engagement_prompt("p1")
        assert "[NARRATOR:" in prompt


# ---------------------------------------------------------------------------
# AC4 – Cooldown prevents re-triggering
# ---------------------------------------------------------------------------

class TestCooldown:
    def test_cooldown_prevents_immediate_retrigger(self):
        tracker = _make_tracker(silence_threshold=60.0, cooldown=300.0)
        tracker._last_activity["p1"] = time.monotonic() - 100.0

        quiet1 = tracker.get_quiet_players()
        assert "p1" in quiet1

        # Mark engaged (cooldown starts)
        tracker.mark_engaged("p1")

        # Still silent but in cooldown
        quiet2 = tracker.get_quiet_players()
        assert "p1" not in quiet2

    def test_cooldown_expires(self):
        tracker = _make_tracker(silence_threshold=60.0, cooldown=300.0)
        tracker._last_activity["p1"] = time.monotonic() - 100.0

        tracker.mark_engaged("p1")
        # Simulate cooldown expiry
        tracker._cooldown_until["p1"] = time.monotonic() - 1.0

        quiet = tracker.get_quiet_players()
        assert "p1" in quiet


# ---------------------------------------------------------------------------
# AC5 – Meta-reactions count as activity
# ---------------------------------------------------------------------------

class TestMetaReactions:
    def test_meta_reaction_resets_quiet_status(self):
        tracker = _make_tracker(silence_threshold=60.0)
        tracker._last_activity["p1"] = time.monotonic() - 100.0
        assert "p1" in tracker.get_quiet_players()

        tracker.record_meta_reaction("p1")
        assert "p1" not in tracker.get_quiet_players()


# ---------------------------------------------------------------------------
# AC6 – Configurable thresholds
# ---------------------------------------------------------------------------

class TestConfiguration:
    def test_custom_silence_threshold(self):
        tracker = _make_tracker(silence_threshold=30.0)
        tracker._last_activity["p1"] = time.monotonic() - 40.0
        assert "p1" in tracker.get_quiet_players()

        tracker2 = _make_tracker(silence_threshold=120.0)
        tracker2._last_activity["p1"] = time.monotonic() - 40.0
        assert "p1" not in tracker2.get_quiet_players()

    def test_custom_cooldown(self):
        tracker = _make_tracker(silence_threshold=30.0, cooldown=10.0)
        tracker._last_activity["p1"] = time.monotonic() - 40.0
        tracker.mark_engaged("p1")

        # Simulate 10s passing
        tracker._cooldown_until["p1"] = time.monotonic() - 1.0
        assert "p1" in tracker.get_quiet_players()


# ---------------------------------------------------------------------------
# Async check loop
# ---------------------------------------------------------------------------

class TestCheckLoop:
    @pytest.mark.asyncio
    async def test_check_loop_fires_callback(self):
        """The periodic check calls the callback with engagement prompts."""
        tracker = _make_tracker(
            silence_threshold=60.0,
            cooldown=300.0,
            check_interval=0.05,
        )
        tracker._last_activity["p1"] = time.monotonic() - 100.0

        prompts_received: list[tuple[str, str]] = []

        async def on_engagement(player_id: str, prompt: str) -> None:
            prompts_received.append((player_id, prompt))

        task = asyncio.create_task(tracker.run(on_engagement))
        await asyncio.sleep(0.15)
        tracker.stop()
        await task

        assert len(prompts_received) >= 1
        assert prompts_received[0][0] == "p1"

    @pytest.mark.asyncio
    async def test_check_loop_respects_cooldown(self):
        """After firing, cooldown prevents immediate re-fire."""
        tracker = _make_tracker(
            silence_threshold=60.0,
            cooldown=300.0,
            check_interval=0.05,
        )
        tracker._last_activity["p1"] = time.monotonic() - 100.0

        fire_count = 0

        async def on_engagement(player_id: str, prompt: str) -> None:
            nonlocal fire_count
            fire_count += 1

        task = asyncio.create_task(tracker.run(on_engagement))
        await asyncio.sleep(0.2)
        tracker.stop()
        await task

        # Should fire only once due to cooldown
        assert fire_count == 1

    @pytest.mark.asyncio
    async def test_stop_halts_loop(self):
        tracker = _make_tracker(check_interval=0.05)
        callback = AsyncMock()

        task = asyncio.create_task(tracker.run(callback))
        await asyncio.sleep(0.01)  # let the loop start
        tracker.stop()
        await task
        # Should complete without hanging
