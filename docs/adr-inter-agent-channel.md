# ADR: File-Based Inter-Agent Communication Channel

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Game agents sometimes need to communicate beyond the orchestrator's request-response cycle. The journey summary at session end needs to reach a persistent store. Future multi-agent coordination (e.g., narrator informing combat agent about environmental hazards) needs a message bus.

## Decision

**A simple file-based `Channel` backs inter-agent communication. Messages are JSON files in a shared directory, written by senders and read by recipients.**

### Implementation

```python
class Channel:
    def __init__(self, workdir: Path):
        self.workdir = workdir
        workdir.mkdir(parents=True, exist_ok=True)

    def send(self, sender: str, recipient: str, content: str) -> Path:
        msg = {
            "id": str(uuid.uuid4()),
            "sender": sender,
            "recipient": recipient,
            "content": content,
            "timestamp": time.time(),
            "read": False,
        }
        path = self.workdir / f"{int(time.time())}_{msg['id']}.json"
        path.write_text(json.dumps(msg))
        return path

    def receive(self, recipient: str) -> list[dict]:
        messages = []
        for path in sorted(self.workdir.glob("*.json")):
            msg = json.loads(path.read_text())
            if msg["recipient"] == recipient and not msg["read"]:
                msg["read"] = True
                path.write_text(json.dumps(msg))
                messages.append(msg)
        return messages

    def broadcast(self, sender: str, content: str, recipients: list[str]):
        for recipient in recipients:
            self.send(sender, recipient, content)
```

### Current Usage

Currently used primarily for:
- **Journey summary at session end** — progression events are broadcast to the channel for persistence
- **Orchestrator → agent coordination** — the orchestrator can post context messages that agents pick up

### Why File-Based, Not In-Memory

**1. Persistence.** Messages survive process crashes. If the orchestrator dies mid-turn, messages sent before the crash are still on disk.

**2. Cross-process compatibility.** In tmux debugging mode, agents run in separate tmux panes. File-based messaging works across processes without shared memory.

**3. Simplicity.** No message broker, no pub/sub library, no socket management. JSON files in a directory.

**4. Inspectable.** Developers can `ls` the channel directory and `cat` individual messages to debug communication issues.

### Future Evolution

The Channel is intentionally minimal. If multi-agent coordination grows more complex (e.g., narrator needs real-time combat updates), this could evolve to:
- In-memory message queue with file persistence
- Redis-backed pub/sub
- But only when the current approach becomes a bottleneck

## Consequences

**Positive:**
- Dead simple — no dependencies, no infrastructure
- Crash-safe — files persist across restarts
- Cross-process — works in tmux multi-pane debugging
- Inspectable — JSON files are human-readable

**Negative:**
- File I/O is slower than in-memory messaging
- No ordering guarantees beyond timestamp
- No subscription/notification — recipients must poll
- Stale messages accumulate without cleanup
- Single-directory approach doesn't scale to high message volumes
