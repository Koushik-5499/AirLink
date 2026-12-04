#!/usr/bin/env bash
# ==============================================================================
# AirLink – Smart Wi-Fi Optimizer
# Dashboard Launcher Script
# Starts the local dashboard at http://127.0.0.1:8000
# Tagline: Find the best connection. Switch instantly.
# ==============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR="$SCRIPT_DIR/venv"
PID_FILE="$SCRIPT_DIR/.server.pid"
LOG_FILE="$SCRIPT_DIR/logs/server.log"

# Check if venv exists; if not, run installer
if [ ! -f "$VENV_DIR/bin/python" ]; then
    echo "[*] Virtual environment not found. Running installer..."
    bash "$SCRIPT_DIR/install.sh"
fi

mkdir -p "$SCRIPT_DIR/logs"

# Check if already running
if [ -f "$PID_FILE" ]; then
    OLD_PID=$(cat "$PID_FILE")
    if kill -0 "$OLD_PID" 2>/dev/null; then
        echo "[!] Server is already running (PID: $OLD_PID)."
        echo "    Dashboard URL: http://127.0.0.1:8000"
        echo "    To stop it, run: ./stop.sh"
        exit 0
    else
        rm -f "$PID_FILE"
    fi
fi

# Background daemon mode
if [ "$1" = "--background" ] || [ "$1" = "-d" ]; then
    echo "[*] Starting AirLink dashboard in background..."
    nohup "$VENV_DIR/bin/python" main.py serve > "$LOG_FILE" 2>&1 &
    SERVER_PID=$!
    echo "$SERVER_PID" > "$PID_FILE"
    sleep 1
    if kill -0 "$SERVER_PID" 2>/dev/null; then
        echo "[✓] Server started successfully (PID: $SERVER_PID)"
        echo "    Dashboard: http://127.0.0.1:8000"
        echo "    Logs     : $LOG_FILE"
        echo "    Stop with: ./stop.sh"
    else
        echo "[✗] Server failed to start. Check $LOG_FILE for details."
        exit 1
    fi
else
    # Foreground interactive mode
    echo "[*] Launching AirLink – Smart Wi-Fi Optimizer dashboard..."
    echo "[*] Press Ctrl+C to stop."
    exec "$VENV_DIR/bin/python" main.py serve
fi

