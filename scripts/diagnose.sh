#!/usr/bin/env bash
# ==============================================================================
# AirLink – Smart Wi-Fi Optimizer
# System & Environment Diagnostics Script
# ==============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

echo "======================================================================"
echo " AirLink – System & Service Diagnostics"
echo "======================================================================"

for cmd in nmcli iw ip ping python3; do
    if command -v "$cmd" >/dev/null 2>&1; then
        echo "[✓] $cmd: $(command -v "$cmd")"
    else
        echo "[✗] $cmd: NOT FOUND"
    fi
done

if [ -x "$ROOT_DIR/venv/bin/python" ]; then
    echo "[✓] venv Python: $("$ROOT_DIR/venv/bin/python" --version)"
else
    echo "[✗] venv Python missing at $ROOT_DIR/venv/bin/python"
fi

if command -v nmcli >/dev/null 2>&1; then
    echo ""
    echo "--- NetworkManager Wi-Fi Devices ---"
    nmcli -t -f DEVICE,TYPE,STATE,CONNECTION dev status | grep wifi || echo "(no wifi device reported)"
fi

echo ""
echo "--- Port 8000 Listener ---"
if command -v ss >/dev/null 2>&1; then
    ss -tlnp | grep ":8000" || echo "(not listening on port 8000)"
fi

if command -v curl >/dev/null 2>&1; then
    echo ""
    echo "--- Localhost Health Check ---"
    CODE=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/api/status || echo "000")
    echo "GET http://127.0.0.1:8000/api/status -> HTTP $CODE"
fi
echo "======================================================================"

