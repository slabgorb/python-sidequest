"""Session statistics — per-player and session-level game metrics."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SessionStats(BaseModel):
    """Tracks turn-by-turn game statistics for the /stats command."""

    turn_count: int = 0
    total_actions: int = 0
    player_actions: dict[str, list[str]] = Field(default_factory=dict)

    def record_turn(self, *, actions: dict[str, str], turn_number: int) -> None:
        """Record a completed turn's actions."""
        self.turn_count += 1
        self.total_actions += len(actions)
        for player_id, action in actions.items():
            if player_id not in self.player_actions:
                self.player_actions[player_id] = []
            self.player_actions[player_id].append(action)

    def get_session_summary(self) -> dict:
        """Return session-level stats."""
        return {
            "turn_count": self.turn_count,
            "total_actions": self.total_actions,
            "player_count": len(self.player_actions),
        }

    def get_player_stats(self, player_id: str) -> dict:
        """Return per-player stats."""
        actions = self.player_actions.get(player_id, [])
        return {
            "action_count": len(actions),
            "actions": list(actions),
        }

    def get_highlights(self) -> dict:
        """Return fun metric badges."""
        if not self.player_actions:
            return {}

        # Most active player
        most_active_id = max(self.player_actions, key=lambda pid: len(self.player_actions[pid]))
        most_active = {
            "player_id": most_active_id,
            "action_count": len(self.player_actions[most_active_id]),
        }

        # Longest action
        longest_action = {"player_id": "", "action": ""}
        for pid, actions in self.player_actions.items():
            for action in actions:
                if len(action) > len(longest_action["action"]):
                    longest_action = {"player_id": pid, "action": action}

        return {
            "most_active": most_active,
            "longest_action": longest_action,
        }
