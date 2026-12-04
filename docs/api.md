# AirLink API Reference

Base URL: `http://127.0.0.1:8000`

## REST Endpoints

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Serves the frontend dashboard (`frontend/index.html`) |
| `GET` | `/api/dashboard` | Returns complete in-memory `DashboardState` |
| `GET` | `/api/status` | Returns active `CurrentConnectionInfo` |
| `POST` | `/api/scan` | Triggers live `nmcli` scan and groups same-SSID candidates |
| `POST` | `/api/select-ssid` | Selects target SSID (`{ "ssid": "..." }`) |
| `POST` | `/api/connect` | Switches to candidate BSSID (`{ "bssid": "...", "ssid": "..." }`) |
| `POST` | `/api/switch` | Alias for `/api/connect` |
| `POST` | `/api/return-automatic` | Clears BSSID lock and restores automatic roaming |
| `POST` | `/api/roam` | Alias for `/api/return-automatic` |
| `GET` | `/api/auto-select` | Returns recommended best AP (requires user confirmation) |
| `POST` | `/api/test/current` | Measures live throughput & latency on active AP |
| `POST` | `/api/test/ap` | Measures live performance of a specific candidate BSSID |
| `POST` | `/api/test/all` | Sequentially tests all eligible candidate APs |
| `POST` | `/api/terminal/toggle-ping` | Pauses or resumes live ICMP ping streaming |
| `GET` | `/api/terminal/logs` | Returns recent live terminal log entries |
| `POST` | `/api/terminal/run` | Executes diagnostic command and streams output |

## WebSocket Endpoint

- `WS /ws`
  - On connect: sends `{"type": "init", "state": ..., "logs": [...]}`.
  - Live updates: broadcasts `DashboardState` updates and `{"type": "terminal_log", "log": ...}` events.
  - Client messages: `"ping"` (returns `"pong"`), `"refresh"`, or `{"type": "run_cmd", "command": "..."}`.

