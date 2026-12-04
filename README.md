# AirLink – Smart Wi-Fi Optimizer

**Find the best connection. Switch instantly.**

AirLink is a live, database-free Linux Wi-Fi optimizer and smart access point (BSSID) switching tool built with a clean **Frontend + Backend** architecture on top of FastAPI and NetworkManager (`nmcli`, `iw`, `ip`, `ping`).

## Features

- **Live Wi-Fi Scanning & Candidate Grouping:** Discovers all access points sharing an SSID across 2.4 GHz, 5 GHz, and 6 GHz bands.
- **Real-Time Performance Benchmarking:** Measures gateway latency, internet ICMP latency, jitter, packet loss, DNS resolution, download/upload throughput, and composite quality scores.
- **Safe BSSID Switching & Rollback:** Pins NetworkManager to a target BSSID with post-switch verification and automatic rollback on failure, plus one-click return to automatic roaming.
- **Live ICMP & Channel Monitor:** Streams real-time ping telemetry and diagnostic logs over WebSockets (`/ws`).
- **Database-Free & Localhost-First:** All measurements are live in memory; defaults strictly to `127.0.0.1:8000`.

## Project Structure

```text
AirLink/
├── frontend/                   # Modular HTML, CSS, ES-module JS, and SVG assets
│   ├── index.html
│   ├── assets/favicon.svg
│   ├── css/styles.css
│   └── js/
│       ├── api.js              # REST API client
│       ├── ws.js               # WebSocket client with auto-reconnect
│       ├── app.js              # Dashboard controller
│       ├── utils.js
│       └── components/         # Reusable UI components
├── backend/                    # FastAPI backend & Linux Wi-Fi engine
│   ├── api.py                  # FastAPI app, middleware, static mount
│   ├── config.py               # Environment & scoring configuration
│   ├── models.py               # Pydantic schemas
│   ├── state.py                # In-memory StateManager (no database)
│   ├── logging_utils.py
│   ├── routes/
│   │   ├── rest.py             # /api/* endpoints
│   │   └── websocket.py        # /ws endpoint
│   ├── wifi/
│   │   ├── scanner.py
│   │   ├── channel_analyzer.py
│   │   ├── client_research.py
│   │   └── connection_manager.py
│   └── services/
│       ├── optimizer.py
│       ├── performance.py
│       └── runner.py
├── scripts/                    # Install, start, stop, CLI, and diagnostics
│   ├── install.sh
│   ├── start.sh
│   ├── stop.sh
│   ├── run.sh
│   └── diagnose.sh
├── tests/                      # Unit, integration, API, and WebSocket tests
├── docs/                       # Architecture, API, and installation docs
├── main.py                     # Server & CLI entrypoint
├── config.example.env
└── requirements.txt
```

## Quick Start

```bash
# 1. Install dependencies and verify Linux tools
./scripts/install.sh

# 2. Start the dashboard (http://127.0.0.1:8000)
./scripts/start.sh

# Or run in the background:
./scripts/start.sh --background
./scripts/stop.sh
```

For CLI usage:
```bash
./scripts/run.sh status
./scripts/run.sh scan
```

## Documentation

- [Architecture](docs/architecture.md)
- [API Reference](docs/api.md)
- [Installation & Usage](docs/installation.md)
