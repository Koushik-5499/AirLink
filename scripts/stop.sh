#!/usr/bin/env bash
# ==============================================================================
# AirLink – Smart Wi-Fi Optimizer
# Dashboard Stop Script
# ==============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

PID_FILE="$ROOT_DIR/.server.pid"
STOPPED=0

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if kill -0 "$PID" 2>/dev/null; then
        echo "[*] Stopping AirLink server (PID: $PID)..."
        kill "$PID" 2>/dev/null || true
        for _ in {1..10}; do
            if ! kill -0 "$PID" 2>/dev/null; then
                break
            fi
            sleep 0.5
        done
        if kill -0 "$PID" 2>/dev/null; then
            echo "[*] Force terminating PID $PID..."
            kill -9 "$PID" 2>/dev/null || true
        fi
        echo "[✓] Server stopped."
        STOPPED=1
    fi
    rm -f "$PID_FILE"
fi

PIDS=$(pgrep -f "main.py serve" || true)
if [ -n "$PIDS" ]; then
    echo "[*] Stopping matching background process(es): $PIDS"
    kill $PIDS 2>/dev/null || true
    STOPPED=1
fi

if [ $STOPPED -eq 1 ]; then
    echo "[✓] AirLink stopped successfully."
else
    echo "[*] No active AirLink server found."
fi

