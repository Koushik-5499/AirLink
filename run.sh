#!/usr/bin/env bash
# ==============================================================================
# AirLink – Smart Wi-Fi Optimizer
# CLI Wrapper Script
# ==============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR="$SCRIPT_DIR/venv"

if [ ! -f "$VENV_DIR/bin/python" ]; then
    echo "[*] Virtual environment not found. Running installer..."
    bash "$SCRIPT_DIR/install.sh"
fi

if [ $# -eq 0 ]; then
    exec "$VENV_DIR/bin/python" main.py --help
else
    exec "$VENV_DIR/bin/python" main.py "$@"
fi
