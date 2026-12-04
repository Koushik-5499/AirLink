# AirLink Architecture

AirLink follows a clean, database-free **Frontend + Backend** architecture designed for live Linux Wi-Fi analysis, performance testing, and safe BSSID switching.

## Directory Layout

- `frontend/` — Static HTML dashboard, modular CSS, ES module JavaScript (`api.js`, `ws.js`, `components/*`, `app.js`), and SVG assets.
- `backend/` — FastAPI application, REST & WebSocket routers, configuration, Pydantic models, in-memory `StateManager`, Linux Wi-Fi modules (`nmcli`, `iw`), and performance/optimization services.
- `scripts/` — Cross-distro installation, startup, shutdown, CLI wrapper, and diagnostics scripts.
- `tests/` — Unit, integration, API, WebSocket, and database-free invariant tests.
- `docs/` — Architecture, API reference, and installation documentation.

## Communication Flow

```
Browser (frontend/index.html + frontend/js/*)
   │
   ├── REST (GET/POST /api/*) ──────▶ backend/routes/rest.py
   │                                      │
   └── WebSocket (/ws) ◀─────────────▶ backend/routes/websocket.py
                                          │
                                          ▼
                                 backend/state.py (In-Memory)
                                          │
                        ┌─────────────────┴─────────────────┐
                        ▼                                   ▼
           backend/wifi/*                      backend/services/*
     (nmcli, iw, BSSID switching)      (ping, speedtest, quality scoring)
```

## Core Design Principles

1. **Zero Database:** All state is held live in memory (`backend/state.py`). No SQLite or persistent history database is used.
2. **Localhost-First Security:** Defaults to `127.0.0.1:8000` (`backend/config.py`) and blocks public internet clients via middleware in `backend/api.py`.
3. **Safe BSSID Switching & Rollback:** `backend/wifi/connection_manager.py` validates candidate BSSIDs, switches via NetworkManager (`nmcli`), verifies link establishment, and rolls back automatically on failure.

