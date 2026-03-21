# ADR: Claude CLI Subprocess Pattern — No Anthropic SDK

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

SideQuest runs on a Claude Max subscription, not API credits. The Anthropic Python SDK (`anthropic`) requires an API key and bills per token. Claude Max provides unlimited usage through the `claude` CLI tool.

Early in development, some agents were written using the Anthropic SDK. This created a hidden dependency on API credits and `ANTHROPIC_API_KEY` — neither of which exists in the deployment environment. The violation was caught when `SubjectExtractor` imported `anthropic` and tests flagged the inconsistency.

## Decision

**All LLM calls MUST use `claude -p` subprocess invocation. The `anthropic` Python SDK is banned from the codebase.**

### Canonical Pattern

```python
async def _call_claude(self, prompt: str) -> str:
    proc = await asyncio.create_subprocess_exec(
        "claude", "-p", prompt,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"Claude call failed: {stderr.decode()}")
    return stdout.decode().strip()
```

Reference implementation: `sidequest/agents/music_director.py` `_call_claude()`.

### Enforcement

- `tests/test_music_director_subprocess.py` scans the codebase for `from anthropic` and `import anthropic` imports
- CLAUDE.md documents the rule prominently under "CRITICAL: No Anthropic SDK"
- Any PR introducing an `anthropic` import fails the test suite

### Consequences of the Pattern

| Aspect | Implication |
|--------|-------------|
| Cost | Zero marginal cost per LLM call — included in Max subscription |
| Latency | Subprocess startup adds ~200ms overhead vs direct SDK call |
| Streaming | Not available via `-p` flag; full response returned at once |
| Error handling | Exit code + stderr parsing vs structured SDK exceptions |
| Concurrency | Each call spawns a process; bounded by system process limits |
| Testing | Easy to mock — replace subprocess, not HTTP client |

## Alternatives Considered

**1. Anthropic SDK with API key**
Rejected. Would cost real money on a passion project. The Max subscription is already paid for.

**2. HTTP calls to a local proxy**
Rejected. Adds infrastructure complexity for no benefit over the CLI.

**3. Claude CLI with `--conversation` mode**
Considered for stateful agent sessions. Not used yet — each agent call is currently stateless (system prompt + user message). Could enable multi-turn agent sessions in the future without code changes.

## Consequences

**Positive:**
- Zero-cost LLM usage on Max subscription
- Simple subprocess pattern — easy to understand, test, and debug
- No API key management, no secrets in config
- Natural isolation — each agent call is a separate process

**Negative:**
- ~200ms subprocess overhead per call (acceptable for game pacing)
- No streaming — player sees nothing until full response arrives
- Process spawning limits concurrency under heavy parallel agent calls
- Tied to Claude Max subscription availability
