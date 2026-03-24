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

# Launch React web client dev server (hot reload, proxies /ws to game server)
client:
    cd client && npm run dev

# Build React client for production (output to client/dist/)
client-build:
    cd client && npm run build

# Run server + client together (server in background, client in foreground)
play genre="low_fantasy" port="8765" world="":
    #!/usr/bin/env bash
    just server {{genre}} {{port}} {{world}} &
    SERVER_PID=$!
    sleep 2
    echo "Server running on :{{port}}, launching client..."
    just client
    kill $SERVER_PID 2>/dev/null

# Launch Discord bot (kills any existing instance first)
discord:
    pkill -f "sidequest.*--discord" || true
    sleep 1
    sidequest --discord

# Run Python server/game tests
test *args="":
    python -m pytest tests/ {{args}}

# Run React client tests
test-client *args="":
    cd client && npx vitest run {{args}}

# Run all tests (server + client)
test-all *args="":
    python -m pytest tests/ {{args}}
    cd client && npx vitest run

# Run integration tests
test-integration *args="":
    python -m pytest tests/integration/ {{args}}
