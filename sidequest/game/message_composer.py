"""MessageComposer — format party actions into [PARTY ACTIONS] prompt block.

Transforms individual player actions collected by TurnManager into a structured
prompt block that guides the Narrator agent in narrating simultaneous actions.
"""

from __future__ import annotations

from sidequest.comms.sanitize import sanitize_player_text


class MessageComposer:
    """Formats player actions into a [PARTY ACTIONS] block for orchestrator prompts."""

    def compose(self, actions: dict[str, str]) -> str:
        """Compose a [PARTY ACTIONS] block from player actions.

        Args:
            actions: Mapping of player_name → action_text.

        Returns:
            Formatted string block starting with [PARTY ACTIONS] header.
        """
        lines = ["[PARTY ACTIONS]"]
        for name, action in actions.items():
            # Replace embedded newlines to preserve line structure
            safe_action = action.replace("\n", " ")
            safe_action = sanitize_player_text(safe_action)
            lines.append(f"{name}: {safe_action}")
        return "\n".join(lines)
