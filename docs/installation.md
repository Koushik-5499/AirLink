# AirLink Installation & Usage Guide

## System Requirements

- Linux with **NetworkManager** (`nmcli`)
- `iw`, `ip` (`iproute2`), `ping` (`iputils`)
- Python 3.9 or higher (`python3`, `python3-venv`, `pip`)

## 1. Automated Installation

```bash
./scripts/install.sh
```

This verifies required Linux networking tools, creates `./venv`, and installs Python dependencies from `requirements.txt`.

## 2. Starting the Dashboard

Foreground mode:
```bash
./scripts/start.sh
```

Background daemon mode:
```bash
./scripts/start.sh --background
```

Open **http://127.0.0.1:8000** in your browser.

To stop the background server:
```bash
./scripts/stop.sh
```

## 3. Terminal CLI Mode

```bash
./scripts/run.sh status
./scripts/run.sh scan
./scripts/run.sh auto-select
```

## 4. Diagnostics

Run the environment & listener check:
```bash
./scripts/diagnose.sh
```

