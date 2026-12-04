#!/usr/bin/env bash
# ==============================================================================
# AirLink – Smart Wi-Fi Optimizer
# Automated Installation & Dependency Setup Script
# Works across Linux distributions: Fedora, Debian/Ubuntu, Arch, openSUSE
# Tagline: Find the best connection. Switch instantly.
# ==============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "======================================================================"
echo " AirLink – Smart Wi-Fi Optimizer"
echo " Installation & System Dependency Verification"
echo " Directory: $SCRIPT_DIR"
echo "======================================================================"

# 1. Detect Linux Distribution
DISTRO="unknown"
if [ -f /etc/fedora-release ]; then
    DISTRO="fedora"
    echo "[✓] Detected OS: $(cat /etc/fedora-release)"
elif [ -f /etc/debian_version ]; then
    DISTRO="debian"
    echo "[✓] Detected OS: Debian/Ubuntu Linux"
elif [ -f /etc/arch-release ]; then
    DISTRO="arch"
    echo "[✓] Detected OS: Arch Linux"
elif [ -f /etc/os-release ]; then
    DISTRO=$(. /etc/os-release && echo "$ID")
    echo "[✓] Detected OS: $DISTRO"
else
    echo "[!] Notice: Linux distribution not specifically recognized. Checking commands..."
fi

# 2. Check Required System Utilities
MISSING_CMDS=()

check_command() {
    if ! command -v "$1" &> /dev/null; then
        echo "[✗] Missing system command: $1"
        MISSING_CMDS+=("$1")
    else
        echo "[✓] Found: $1"
    fi
}

echo ""
echo "[*] Checking required system utilities..."
check_command nmcli
check_command iw
check_command ip
check_command ping
check_command python3

if [ ${#MISSING_CMDS[@]} -gt 0 ]; then
    echo ""
    echo "======================================================================"
    echo "Missing required system utilities: ${MISSING_CMDS[*]}"
    echo "Please install them using your package manager:"
    if [ "$DISTRO" = "fedora" ] || [ "$DISTRO" = "rhel" ]; then
        echo "  sudo dnf install -y NetworkManager iw iproute iputils python3 python3-pip"
    elif [ "$DISTRO" = "debian" ] || [ "$DISTRO" = "ubuntu" ]; then
        echo "  sudo apt update && sudo apt install -y network-manager iw iproute2 iputils-ping python3 python3-pip python3-venv"
    elif [ "$DISTRO" = "arch" ]; then
        echo "  sudo pacman -S networkmanager iw iproute2 iputils python python-pip"
    elif [ "$DISTRO" = "opensuse" ] || [ "$DISTRO" = "suse" ]; then
        echo "  sudo zypper install -y NetworkManager iw iproute2 iputils python3 python3-pip"
    else
        echo "  Please install NetworkManager, iw, iproute2, iputils, and python3-pip."
    fi
    echo "======================================================================"
    exit 1
fi

# 3. Verify Python Version (>= 3.9)
PYTHON_VER=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
PYTHON_MAJOR=$(python3 -c 'import sys; print(sys.version_info.major)')
PYTHON_MINOR=$(python3 -c 'import sys; print(sys.version_info.minor)')

if [ "$PYTHON_MAJOR" -lt 3 ] || { [ "$PYTHON_MAJOR" -eq 3 ] && [ "$PYTHON_MINOR" -lt 9 ]; }; then
    echo "[✗] Python 3.9 or higher is required. Found Python $PYTHON_VER"
    exit 1
else
    echo "[✓] Python version: $PYTHON_VER"
fi

# 4. Create Isolated Python Virtual Environment
VENV_DIR="$SCRIPT_DIR/venv"
if [ ! -d "$VENV_DIR" ]; then
    echo "[*] Creating virtual environment at $VENV_DIR..."
    python3 -m venv "$VENV_DIR"
else
    echo "[✓] Virtual environment exists at $VENV_DIR"
fi

# 5. Install / Upgrade Dependencies
echo "[*] Installing Python packages from requirements.txt..."
"$VENV_DIR/bin/python" -m pip install --upgrade pip setuptools wheel
"$VENV_DIR/bin/python" -m pip install -r "$SCRIPT_DIR/requirements.txt"

# 6. Set Executable Permissions
chmod +x "$SCRIPT_DIR/install.sh"
chmod +x "$SCRIPT_DIR/start.sh"
chmod +x "$SCRIPT_DIR/stop.sh"
chmod +x "$SCRIPT_DIR/run.sh"
chmod +x "$SCRIPT_DIR/main.py"
mkdir -p "$SCRIPT_DIR/logs"

echo ""
echo "======================================================================"
echo "Installation complete!"
echo ""
echo "To start the live localhost dashboard, run:"
echo "  ./start.sh"
echo ""
echo "Then open in your browser:"
echo "  http://127.0.0.1:8000"
echo ""
echo "For terminal CLI usage, run:"
echo "  ./run.sh status"
echo "  ./run.sh scan"
echo "======================================================================"
