# ADR: Agent Session Management — Persistent Claude Sessions with Stale Recovery

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Each game agent (narrator, combat, NPC, world_state) communicates via `claude -p` subprocess calls. By default, each call is stateless — the agent has no memory of previous turns. But narrative agents benefit from continuity: the narrator remembering what it described last turn, the NPC agent remembering the tone of a conversation.

Claude CLI supports `--session-id` for persistent conversations and `--resume` to continue them.

## Decision

**Each `ClaudeAgent` maintains a persistent session via `--session-id`. The first call establishes the session with a system prompt. Subsequent calls resume the session. Stale sessions are detected and automatically recovered.**

### Session Lifecycle

```
First call:
  claude -p [message] --system-prompt [prompt] --session-id [uuid] --output-format json

Subsequent calls:
  claude -p [message] --resume [session-id] --output-format json

Stale session detected ("No conversation found"):
  → Reset session_id
  → Retry with fresh --system-prompt --session-id [new-uuid]
```

### Implementation

```python
class ClaudeAgent:
    def __init__(self, name: str, system_prompt: str):
        self.name = name
        self.system_prompt = system_prompt
        self.session_id = str(uuid.uuid4())
        self._session_started = False

    async def send(self, message: str) -> str:
        if not self._session_started:
            cmd = ["claude", "-p", message,
                   "--system-prompt", self.system_prompt,
                   "--session-id", self.session_id,
                   "--output-format", "json",
                   "--permission-mode", "bypassPermissions"]
            self._session_started = True
        else:
            cmd = ["claude", "-p", message,
                   "--resume", self.session_id,
                   "--output-format", "json",
                   "--permission-mode", "bypassPermissions"]

        proc = await asyncio.create_subprocess_exec(*cmd, ...)
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)

        if "No conversation found" in stderr.decode():
            # Session expired or was cleaned up
            self.session_id = str(uuid.uuid4())
            self._session_started = False
            return await self.send(message)  # Retry with fresh session

        return self._parse_response(stdout.decode())
```

### Dual Execution Modes

| Mode | Use | Agent Visibility |
|------|-----|-----------------|
| **Headless** | Production | Agents run as invisible subprocesses |
| **Tmux** | Debugging | Each agent gets a named tmux pane (`sidequest-narrator`, etc.) |

Tmux mode sends commands via `tmux send-keys` and captures output via `tmux capture-pane`. This lets developers watch agent behavior in real time during playtesting.

### Response Parsing

Claude CLI with `--output-format json` returns a JSON envelope:
```json
{"result": "The cavern stretches before you..."}
```

The agent extracts the `result` field. The world_state agent additionally strips markdown code fences from JSON patches, since Claude sometimes wraps JSON in ````json ... ```` blocks.

### Timeout Handling

Each agent call has a 120-second timeout. If exceeded, an `AgentTimeoutError` is raised. The orchestrator catches this and returns a fallback message to the player ("The narrator pauses for a moment...") rather than crashing.

### Session Isolation

Each agent has its own session. The narrator's session doesn't share context with the combat agent's session. This means:
- Each agent has its own conversation history
- System prompts are per-agent
- A stale session in one agent doesn't affect others
- Sessions can be independently reset

## Consequences

**Positive:**
- Agents maintain conversational context across turns
- Automatic stale session recovery — no manual intervention needed
- Tmux mode enables real-time debugging during development
- Session isolation prevents cross-agent contamination
- The 120-second timeout prevents indefinite hangs

**Negative:**
- Session persistence depends on Claude CLI's session storage — if it gets cleaned up, all agents reset simultaneously
- The retry on stale session adds one extra subprocess spawn (rare, but noticeable)
- Tmux mode requires tmux to be installed and configured
- `--permission-mode bypassPermissions` is needed for non-interactive use — potential security concern if running in untrusted environments
