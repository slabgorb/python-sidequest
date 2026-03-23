"""Action queue broadcast helpers — build ACTION_QUEUE payloads.

Used by GameServer to broadcast the pending action queue to all clients
during the collect window.
"""

from __future__ import annotations

from typing import Any

from sidequest.server.collect_window import PendingAction


def build_queue_payload(
    pending: list[PendingAction],
    player_names: dict[str, str],
    *,
    window_open: bool,
    window_expires_at: float | None = None,
) -> dict[str, Any]:
    """Build an ACTION_QUEUE message payload.

    Args:
        pending: Current pending actions from the CollectWindow.
        player_names: Map of player_id → display name.
        window_open: Whether the collect window is still open.
        window_expires_at: UTC epoch float when the timer fires (for countdown).
    """
    entries = []
    for action in pending:
        entries.append({
            "player_id": action.player_id,
            "player_name": player_names.get(action.player_id, action.player_id),
            "action": action.action,
            "frame_tag": action.frame_tag,
            "submitted_at": action.submitted_at,
        })

    return {
        "pending": entries,
        "window_open": window_open,
        "window_expires_at": window_expires_at or 0.0,
    }
