"""File-based message channel for inter-agent communication.

Agents are separate processes, so we use a shared directory with JSON
message files.  This is intentionally simple — no database, no sockets.
Each message is a file; agents poll for new messages addressed to them.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from uuid import uuid4


class Channel:
    """A shared message bus backed by a directory of JSON files."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)

    def send(self, sender: str, recipient: str, content: str) -> Path:
        """Post a message to the channel."""
        msg_id = f"{int(time.time() * 1000)}_{uuid4().hex[:8]}"
        msg_file = self.directory / f"{msg_id}.json"
        msg_file.write_text(
            json.dumps(
                {
                    "id": msg_id,
                    "sender": sender,
                    "recipient": recipient,
                    "content": content,
                    "timestamp": time.time(),
                    "read": False,
                }
            )
        )
        return msg_file

    def receive(self, recipient: str) -> list[dict]:
        """Read all unread messages for a given recipient."""
        messages = []
        for msg_file in sorted(self.directory.glob("*.json")):
            data = json.loads(msg_file.read_text())
            if data["recipient"] == recipient and not data["read"]:
                data["read"] = True
                msg_file.write_text(json.dumps(data))
                messages.append(data)
        return messages

    def broadcast(self, sender: str, content: str, recipients: list[str]) -> None:
        """Send the same message to multiple agents."""
        for recipient in recipients:
            self.send(sender, recipient, content)
