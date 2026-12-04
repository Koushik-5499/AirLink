# AirLink – Smart Wi-Fi Optimizer

**Find the best connection. Switch instantly.**

AirLink is a lightweight, open-source Linux Wi-Fi optimization platform and real-time dashboard. In enterprise, university, or multi-AP office environments broadcasting the same network name (SSID) across multiple radios or access points, client devices often stick to weak, congested access points. AirLink discovers all candidate access points, measures real performance metrics (latency, jitter, packet loss, download, upload), and enables instant one-click switching to the optimal AP.

Strictly database-free: AirLink operates completely on live system metrics with in-memory state.

---

## Key Features

- **Live Spectrum Discovery**: Scans 2.4 GHz, 5 GHz, and 6 GHz spectrum using NetworkManager (`nmcli`) and Linux wireless tools (`iw`).
- **Same-SSID AP Grouping**: Automatically identifies multiple access points broadcasting the same network SSID.
- **Real Performance Benchmarking**: Measures ICMP gateway latency, internet ping latency (1.1.1.1), jitter, packet loss, and actual HTTP chunked throughput.
- **Smart Composite Scoring**: Evaluates candidate APs using a multi-factor formula prioritizing low latency and stable throughput.
- **One-Click Safe Switching**: Pins connection to selected BSSID via NetworkManager profile locking, verifies physical link establishment, and rolls back automatically if the switch fails.
- **Automatic Roaming Return**: Easily unlocks BSSID pinning to return control to standard NetworkManager automatic roaming.
- **Localhost Dashboard**: Minimal, modern single-page dashboard strictly bound to `127.0.0.1:8000`.

---

## Supported Operating Systems

AirLink is designed for Linux systems using NetworkManager:
- **Fedora Linux** (38, 39, 40, 41+)
- **Debian / Ubuntu Linux** (22.04 LTS, 24.04 LTS+)
- **Arch Linux**
- **openSUSE Leap / Tumbleweed**

---

## Hardware & Software Requirements

- **Wireless Adapter**: Any standard 802.11a/b/g/n/ac/ax Wi-Fi card supported by Linux kernel drivers.
- **Network Stack**: NetworkManager with `nmcli` command-line utility.
- **System Tools**: `iw`, `iproute2` (`ip`), `iputils` (`ping`).
- **Python**: Python 3.9 or higher.

---

## Quick Installation

```bash
git clone <REPOSITORY_URL>
cd airlink
chmod +x install.sh start.sh stop.sh run.sh
./install.sh
```

The installer verifies all system utilities, creates a local Python virtual environment, and installs dependencies.

---

## Starting the Dashboard

To launch the dashboard:

```bash
./start.sh
```

Or run in background daemon mode:

```bash
./start.sh --background
```

Open your web browser at:

```
http://127.0.0.1:8000
```

To stop the background server:

```bash
./stop.sh
```

---

## Terminal CLI Usage

AirLink also provides direct command-line controls:

```bash
# Check current connection details
./run.sh status

# Scan for all nearby access points
./run.sh scan

# Scan candidates for a specific SSID
./run.sh scan --ssid "MyOfficeNetwork"

# Measure live performance on current connection
./run.sh test

# Evaluate candidates and recommend the best AP
./run.sh auto-select

# Switch connection to a specific candidate BSSID
./run.sh switch --bssid "00:11:22:33:44:55"

# Unlock BSSID and restore automatic roaming
./run.sh roam
```

---

## How It Works

1. **AP Grouping**: AirLink matches all nearby radios broadcasting the active (or selected) SSID.
2. **Performance Measurement**: Evaluates gateway ping latency, internet ping latency, and transfer rates on the active link.
3. **Switching Mechanism**: Temporarily pins the NetworkManager connection profile (`802-11-wireless.bssid`) to the target hardware address, reactivates the connection, and confirms physical IP assignment.
4. **Failure Guardrails**: If connection cannot be established within the timeout window, AirLink immediately restores the previous connection state.

---

## Connected-Client Count Privacy & Security

Under the IEEE 802.11 standard, wireless client stations communicate directly with their connected AP. Standard unprivileged client adapters cannot passively inspect foreign AP client counts.

AirLink adheres to strict scientific integrity:
- It does **not** estimate or invent client counts.
- Real client counts are displayed only when an authorized administrator provides telemetry data via `admin_client_data.json`.
- Otherwise, the dashboard displays: *"Requires authorized administrator access"*.

---

## Known Limitations

- **Channel Configuration**: AirLink selects between existing access points broadcasting an SSID; it does not change router hardware channels.
- **Single-Radio Hardware**: Benchmarking candidate APs requires temporarily switching connections to them, as standard consumer Wi-Fi cards have a single radio transceiver.
- **Localhost Only**: The dashboard server binds exclusively to `127.0.0.1` for local device security.

---

## Troubleshooting

- **nmcli not found**: Ensure NetworkManager is installed and running (`sudo systemctl status NetworkManager`).
- **Permission denied when switching**: Ensure your Linux user belongs to the `wheel` or `netdev` group for unprompted NetworkManager operations.
- **Port 8000 already in use**: Override the port using `export AIRLINK_PORT=8080` or pass `--port 8080`.

---

## License & Attribution

AirLink is open-source software licensed under the MIT License. See [LICENSE](LICENSE) for details.
Built with FastAPI, Uvicorn, and Pydantic.
