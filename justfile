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

# Start everything: renderer → server → client (Ctrl+C to stop)
# Logs: ~/.sidequest/logs/{renderer,server,client}-YYYY-MM-DD.log
up port="8765":
    #!/usr/bin/env bash
    set -euo pipefail

    LOG_DIR="$HOME/.sidequest/logs"
    mkdir -p "$LOG_DIR"
    TODAY=$(date +%Y-%m-%d)
    RENDERER_LOG="$LOG_DIR/renderer-$TODAY.log"
    SERVER_LOG="$LOG_DIR/server-$TODAY.log"
    CLIENT_LOG="$LOG_DIR/client-$TODAY.log"

    trap 'echo ""; echo "Shutting down server..."; kill $SERVER_PID 2>/dev/null; wait $SERVER_PID 2>/dev/null; echo "Done. Logs in $LOG_DIR"' EXIT

    # --- 1. Renderer daemon (idempotent, stays warm across sessions) ---
    if sidequest-renderer --status > /dev/null 2>&1; then
        echo "✓ Renderer already warm"
    else
        echo "Starting renderer daemon (log: $RENDERER_LOG)..."
        sidequest-renderer --warmup >> "$RENDERER_LOG" 2>&1 &
        RENDERER_PID=$!
        TRIES=0
        while ! sidequest-renderer --status > /dev/null 2>&1; do
            TRIES=$((TRIES + 1))
            if [ $TRIES -gt 60 ]; then
                echo "✗ Renderer failed to start after 120s — see $RENDERER_LOG"
                kill $RENDERER_PID 2>/dev/null
                exit 1
            fi
            sleep 2
        done
        echo "✓ Renderer warm"
    fi

    # --- 2. Game server (background, tee to log) ---
    pkill -f "sidequest.server.cli" 2>/dev/null || true
    sleep 0.5
    python -m sidequest.server.cli --port {{port}} >> "$SERVER_LOG" 2>&1 &
    SERVER_PID=$!

    TRIES=0
    while ! curl -sf http://localhost:{{port}}/api/genres > /dev/null 2>&1; do
        TRIES=$((TRIES + 1))
        if [ $TRIES -gt 30 ]; then
            echo "✗ Server failed to start after 30s — see $SERVER_LOG"
            kill $SERVER_PID 2>/dev/null
            exit 1
        fi
        sleep 1
    done
    echo "✓ Server ready on :{{port}}"

    # --- 3. React client (foreground, tee to log) ---
    echo "Starting client → http://localhost:5173"
    echo "Logs: $LOG_DIR/*-$TODAY.log"
    echo ""
    cd client && npm run dev 2>&1 | tee -a "$CLIENT_LOG"

# Tail server log (live)
logs-server:
    tail -f ~/.sidequest/logs/server-$(date +%Y-%m-%d).log

# Stop everything (renderer + server)
down:
    #!/usr/bin/env bash
    echo "Stopping server..."
    pkill -f "sidequest.server.cli" 2>/dev/null || true
    echo "Stopping renderer..."
    sidequest-renderer --shutdown 2>/dev/null || true
    sleep 2
    if [ -f /tmp/sidequest-renderer.pid ]; then
        kill $(cat /tmp/sidequest-renderer.pid) 2>/dev/null || true
        rm -f /tmp/sidequest-renderer.pid /tmp/sidequest-renderer.sock
    fi
    echo "All stopped."

# Run server + client without renderer (lighter startup for UI work)
play port="8765":
    #!/usr/bin/env bash
    set -euo pipefail
    trap 'kill $SERVER_PID 2>/dev/null; wait $SERVER_PID 2>/dev/null' EXIT
    pkill -f "sidequest.server.cli" 2>/dev/null || true
    sleep 0.5
    python -m sidequest.server.cli --port {{port}} --no-tts &
    SERVER_PID=$!
    TRIES=0
    while ! curl -sf http://localhost:{{port}}/api/genres > /dev/null 2>&1; do
        TRIES=$((TRIES + 1))
        if [ $TRIES -gt 30 ]; then echo "✗ Server failed"; exit 1; fi
        sleep 1
    done
    echo "✓ Server ready on :{{port}} (no TTS, no renderer)"
    cd client && npm run dev

# Tail all logs (live)
logs:
    tail -f ~/.sidequest/logs/*-$(date +%Y-%m-%d).log

# Show log directory
logs-dir:
    @ls -lh ~/.sidequest/logs/ 2>/dev/null || echo "No logs yet — run 'just up' first"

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
