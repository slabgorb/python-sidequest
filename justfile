# sidequest — project tasks
# Framework recipes imported from .pennyfarthing/justfile.pf

import '.pennyfarthing/justfile.pf'

root := justfile_directory()

default:
    @just --list

# Launch renderer daemon with all models pre-loaded (idempotent — skips if already running)
renderer:
    @if sidequest-renderer --status > /dev/null 2>&1; then echo "Renderer already running"; else sidequest-renderer --warmup; fi

# Check renderer daemon status
renderer-status:
    sidequest-renderer --status

# Shutdown renderer daemon (graceful, then force if needed)
renderer-stop:
    @sidequest-renderer --shutdown 2>/dev/null || true
    @sleep 2
    @if [ -f /tmp/sidequest-renderer.pid ]; then kill $(cat /tmp/sidequest-renderer.pid) 2>/dev/null || true; rm -f /tmp/sidequest-renderer.pid /tmp/sidequest-renderer.sock; echo "Force killed"; else echo "Stopped"; fi

# Launch game server (kills any existing instance first)
server genre="low_fantasy" port="8765" world="":
    pkill -f "sidequest.server.cli" || true
    sleep 1
    python -m sidequest.server.cli --genre {{genre}} --port {{port}} {{ if world != "" { "--world " + world } else { "" } }}

# Launch game client (connects to server)
client url="ws://localhost:8765/ws":
    sidequest --client {{url}}

# Launch Discord bot (kills any existing instance first)
discord:
    pkill -f "sidequest.*--discord" || true
    sleep 1
    sidequest --discord

# Run unit tests (fast, no side effects)
test *args="":
    python -m pytest tests/ {{args}}

# Run integration tests (binds ports, spawns processes, requires Qt)
test-integration *args="":
    python -m pytest tests/integration/ {{args}}
