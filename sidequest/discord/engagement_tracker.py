"""Track quiet players and prompt the narrator to engage them.

Story 33-12: Monitors per-player last-activity timestamps and injects
narrator engagement prompts when a player has been silent too long.
Meta-reactions (e.g., exclamations, laughter) count as activity.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Awaitable, Callable

logger = logging.getLogger(__name__)


class EngagementTracker:
    """Tracks per-player activity and triggers engagement prompts for quiet players.

    Args:
        player_ids: List of active player IDs to track.
        character_names: Mapping of player_id -> character name for prompt generation.
        silence_threshold: Seconds of silence before flagging a player (default 180).
        cooldown: Seconds after engagement before re-flagging the same player (default 300).
        check_interval: Seconds between periodic quiet-player checks (default 30).
    """

    def __init__(
        self,
        player_ids: list[str],
        character_names: dict[str, str],
        silence_threshold: float = 180.0,
        cooldown: float = 300.0,
        check_interval: float = 30.0,
    ) -> None:
        self._character_names = dict(character_names)
        self._silence_threshold = silence_threshold
        self._cooldown = cooldown
        self._check_interval = check_interval
        self._running = False
        self._stop_event: asyncio.Event | None = None

        now = time.monotonic()
        self._last_activity: dict[str, float] = {pid: now for pid in player_ids}
        self._cooldown_until: dict[str, float] = {}

    # ------------------------------------------------------------------
    # Activity recording
    # ------------------------------------------------------------------

    def record_utterance(self, player_id: str) -> None:
        """Record a voice utterance from a player."""
        if player_id in self._last_activity:
            self._last_activity[player_id] = time.monotonic()

    def record_meta_reaction(self, player_id: str) -> None:
        """Record a meta-reaction (laughter, exclamation, etc.) as activity."""
        if player_id in self._last_activity:
            self._last_activity[player_id] = time.monotonic()

    # ------------------------------------------------------------------
    # Quiet-player detection
    # ------------------------------------------------------------------

    def get_quiet_players(self) -> list[str]:
        """Return player IDs that have been silent beyond the threshold.

        Respects cooldown — players recently engaged are excluded.
        """
        now = time.monotonic()
        quiet: list[str] = []
        for pid, last in self._last_activity.items():
            if now - last < self._silence_threshold:
                continue
            # Check cooldown
            cooldown_end = self._cooldown_until.get(pid, 0.0)
            if now < cooldown_end:
                continue
            quiet.append(pid)
        return quiet

    def build_engagement_prompt(self, player_id: str) -> str:
        """Build a narrator instruction to engage the given player."""
        name = self._character_names.get(player_id, player_id)
        return (
            f"[NARRATOR: Notice that {name} has been quiet. "
            f"Find a natural moment to engage them — perhaps address "
            f"their character directly or present a situation that "
            f"calls for their involvement.]"
        )

    def mark_engaged(self, player_id: str) -> None:
        """Start cooldown for a player after an engagement prompt was sent."""
        self._cooldown_until[player_id] = time.monotonic() + self._cooldown

    # ------------------------------------------------------------------
    # Async periodic check loop
    # ------------------------------------------------------------------

    async def run(
        self,
        on_engagement: Callable[[str, str], Awaitable[None]],
    ) -> None:
        """Periodically check for quiet players and fire engagement callbacks.

        Args:
            on_engagement: Async callback receiving (player_id, engagement_prompt).
        """
        self._running = True
        self._stop_event = asyncio.Event()
        logger.info(
            "EngagementTracker: started (threshold=%.0fs, cooldown=%.0fs, interval=%.0fs)",
            self._silence_threshold,
            self._cooldown,
            self._check_interval,
        )
        try:
            while self._running:
                try:
                    await asyncio.wait_for(
                        self._stop_event.wait(),
                        timeout=self._check_interval,
                    )
                    # Event was set — stop requested
                    break
                except asyncio.TimeoutError:
                    pass
                if not self._running:
                    break
                quiet = self.get_quiet_players()
                for pid in quiet:
                    prompt = self.build_engagement_prompt(pid)
                    self.mark_engaged(pid)
                    logger.info("EngagementTracker: engaging quiet player %s", pid)
                    await on_engagement(pid, prompt)
        except asyncio.CancelledError:
            pass
        logger.info("EngagementTracker: stopped")

    def stop(self) -> None:
        """Signal the run loop to stop."""
        self._running = False
        if self._stop_event is not None:
            self._stop_event.set()
