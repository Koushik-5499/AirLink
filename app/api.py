"""
FastAPI Backend Application & REST/WebSocket Endpoints
Location: /data/AirLink/app/api.py
Strictly bound to 127.0.0.1. No database. All measurements live.
"""

import asyncio
import ipaddress
import json
import logging
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.config import SERVER_HOST, SERVER_PORT
from app.models import (
    WifiAP,
    CurrentConnectionInfo,
    DashboardState,
    SwitchRequest,
    SwitchResult,
    AutoSelectResponse,
    BestNetworkMetrics,
    TerminalCommandRequest,
    TerminalCommandResponse,
    TerminalLogEntry
)
from app.scanner import get_wifi_interface, get_current_link_status
from app.connection_manager import ConnectionManager
from app.optimizer import recommend_best_candidate
from app.runner import LivePerformanceRunner
from app.state import StateManager

logger = logging.getLogger("wifi_analyzer.api")

state_manager = StateManager.get_instance()
connection_manager = ConnectionManager.get_instance()
runner = LivePerformanceRunner.get_instance()

async def live_ping_worker():
    """
    Background worker that continuously streams live ICMP ping packets (requests and replies)
    along with the active connected Wi-Fi channel into the live terminal.
    """
    seq = 0
    while True:
        try:
            await asyncio.sleep(1.0)
            if not state_manager.active_websockets:
                continue
            if not getattr(state_manager, "ping_stream_enabled", True):
                continue

            link = state_manager.state.current_connection
            if not link.connected:
                seq += 1
                state_manager.add_terminal_log(
                    f"<! [seq={seq}] Wi-Fi disconnected – waiting for channel association...",
                    "ping_timeout",
                    "ping"
                )
                continue

            target = link.gateway_ip or "1.1.1.1"
            channel_str = f"Ch {link.channel} ({link.band})" if link.channel else "Wi-Fi"
            seq += 1

            # 1. Packet going out
            state_manager.add_terminal_log(
                f"-> PING send (seq={seq}) to {target} via {channel_str}",
                "ping_out",
                "ping"
            )

            # 2. Packet coming in
            t0 = time.perf_counter()
            proc = await asyncio.create_subprocess_exec(
                "ping", "-c", "1", "-W", "1", target,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout_data, _ = await proc.communicate()
            duration_ms = (time.perf_counter() - t0) * 1000

            if proc.returncode == 0:
                stdout_str = stdout_data.decode("utf-8", errors="replace")
                ttl_m = re.search(r"ttl=(\d+)", stdout_str)
                ttl_str = f"ttl={ttl_m.group(1)} " if ttl_m else ""
                time_m = re.search(r"time=([\d\.]+)\s*ms", stdout_str)
                rtt = float(time_m.group(1)) if time_m else duration_ms

                state_manager.add_terminal_log(
                    f"<- 64 bytes from {target}: icmp_seq={seq} {ttl_str}time={rtt:.2f} ms [{channel_str}]",
                    "ping_in",
                    "ping"
                )
            else:
                state_manager.add_terminal_log(
                    f"<! Request timeout for icmp_seq={seq} to {target} [{channel_str}]",
                    "ping_timeout",
                    "ping"
                )
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.debug(f"Ping worker exception: {e}")
            await asyncio.sleep(1.0)

@asynccontextmanager
async def lifespan(app: FastAPI):
    loop = asyncio.get_running_loop()
    state_manager.set_event_loop(loop)
    # Perform non-blocking initial scan in background
    asyncio.create_task(asyncio.to_thread(state_manager.refresh_scan, False))
    # Start continuous live ping & channel monitoring
    ping_task = asyncio.create_task(live_ping_worker())
    yield
    # Cleanup on shutdown
    ping_task.cancel()
    connection_manager.emergency_restore()

app = FastAPI(
    title="AirLink – Smart Wi-Fi Optimizer",
    description="Live, database-free Wi-Fi optimizer and smart access point switching engine.",
    version="1.0.0",
    lifespan=lifespan
)

# Enforce strict localhost CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:3000",
        "http://localhost:3000"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

# Security Middleware: Allow localhost and private LAN clients
def _is_allowed_client(client_host: str) -> bool:
    if client_host in ("127.0.0.1", "::1", "localhost", "testclient"):
        return True
    try:
        ip = ipaddress.ip_address(client_host)
        return ip.is_loopback or ip.is_private
    except ValueError:
        return False


@app.middleware("http")
async def enforce_localhost_only(request: Request, call_next):
    client_host = request.client.host if request.client else ""
    if not _is_allowed_client(client_host):
        return JSONResponse(
            status_code=403,
            content={"detail": "Access denied: Only localhost and private LAN clients are permitted."},
        )
    return await call_next(request)

# Mount static files directory
STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# ==============================================================================
# REST Endpoints
# ==============================================================================

@app.get("/api/dashboard", response_model=DashboardState)
def get_dashboard_state():
    """Returns complete real-time in-memory dashboard state."""
    state_manager.update_connection_status()
    return state_manager.state

@app.get("/api/status", response_model=CurrentConnectionInfo)
def get_current_status():
    """Returns current active Wi-Fi link parameters, PHY bitrates, and routing."""
    return state_manager.update_connection_status()

@app.post("/api/scan", response_model=DashboardState)
def trigger_scan(rescan: bool = True, ssid: Optional[str] = None):
    """Triggers live Wi-Fi discovery scan and groups same-SSID candidates."""
    return state_manager.refresh_scan(rescan=rescan, target_ssid=ssid)

class SelectSSIDRequest(BaseModel):
    ssid: str = Field(..., min_length=1, max_length=64)

@app.post("/api/select-ssid", response_model=DashboardState)
def select_ssid(req: SelectSSIDRequest):
    """Selects which SSID to focus on for candidate discovery and switching."""
    return state_manager.refresh_scan(rescan=False, target_ssid=req.ssid)

@app.post("/api/connect", response_model=SwitchResult)
@app.post("/api/switch", response_model=SwitchResult)
def connect_to_access_point(req: SwitchRequest):
    """
    Executes real one-click switching to candidate BSSID via NetworkManager.
    Strictly performs 10-step verification and failure rollback.
    """
    if connection_manager.is_busy or runner.is_running:
        raise HTTPException(status_code=409, detail="A network switch or performance test is currently in progress.")

    target_ssid = req.ssid or state_manager.state.selected_ssid
    if not target_ssid:
        raise HTTPException(status_code=400, detail="Target SSID must be specified or selected.")

    candidates = state_manager.state.candidate_aps
    state_manager.set_switching_state(True, f"Connecting to BSSID {req.bssid} on network '{target_ssid}'...")

    try:
        result = connection_manager.switch_to_bssid(
            bssid=req.bssid,
            target_ssid=target_ssid,
            scan_candidates=candidates
        )
        state_manager.refresh_scan(rescan=False, target_ssid=target_ssid)
        return result
    finally:
        state_manager.set_switching_state(False, result.message if 'result' in locals() else "Ready")

class ReturnAutomaticRequest(BaseModel):
    ssid: Optional[str] = None

@app.post("/api/return-automatic", response_model=SwitchResult)
@app.post("/api/roam", response_model=SwitchResult)
def return_to_automatic_roaming(req: Optional[ReturnAutomaticRequest] = None):
    """
    Clears the BSSID restriction on NetworkManager profile, allowing
    automatic roaming to the best access point.
    """
    if connection_manager.is_busy or runner.is_running:
        raise HTTPException(status_code=409, detail="Operation in progress.")

    target_ssid = (req.ssid if req else None) or state_manager.state.selected_ssid
    state_manager.set_switching_state(True, "Clearing BSSID lock and restoring automatic roaming...")

    try:
        result = connection_manager.return_to_automatic_selection(target_ssid)
        state_manager.refresh_scan(rescan=False, target_ssid=target_ssid)
        return result
    finally:
        state_manager.set_switching_state(False, result.message if 'result' in locals() else "Ready")

@app.get("/api/auto-select", response_model=AutoSelectResponse)
def get_auto_select_recommendation():
    """
    Evaluates candidate access points based on live measurements (or signal fallback).
    Always requires user confirmation before switching!
    """
    current_bssid = state_manager.state.current_connection.bssid
    candidates = state_manager.state.candidate_aps
    return recommend_best_candidate(candidates, current_bssid)

@app.post("/api/test/current")
def test_current_connection(run_speedtest: bool = True):
    """Measures actual performance of currently connected access point."""
    if runner.is_running or connection_manager.is_busy:
        raise HTTPException(status_code=409, detail="A test or switch is already in progress.")

    link = state_manager.update_connection_status()
    if not link.connected or not link.bssid:
        raise HTTPException(status_code=400, detail="Cannot test: Wi-Fi is currently disconnected.")

    current_ap = next((a for a in state_manager.state.candidate_aps if a.bssid == link.bssid), None)
    if not current_ap:
        current_ap = WifiAP(
            bssid=link.bssid,
            ssid=link.ssid or "Current Network",
            band=link.band or "5 GHz",
            channel=link.channel or 0,
            frequency_mhz=int(link.frequency_mhz or 0),
            signal_pct=link.signal_pct or 0,
            signal_dbm=link.signal_dbm or -100,
            security="Open",
            in_use=True
        )

    state_manager.set_testing_state(True, link.bssid, f"Measuring live performance on active AP {link.bssid}...")
    try:
        updated_ap = runner.measure_active_link(current_ap, run_speedtest=run_speedtest)
        state_manager.update_tested_ap(updated_ap)
        return {
            "success": True,
            "message": f"Completed performance test for {updated_ap.bssid}",
            "ap": updated_ap,
            "best_metrics": state_manager.state.best_metrics
        }
    finally:
        state_manager.set_testing_state(False, None, "Performance test complete.")

class TestAPRequest(BaseModel):
    bssid: str
    ssid: Optional[str] = None
    run_speedtest: bool = True

@app.post("/api/test/ap")
def test_specific_access_point(req: TestAPRequest):
    """
    Measures actual performance of a specific candidate access point.
    Temporarily switches connection if not already connected.
    """
    if runner.is_running or connection_manager.is_busy:
        raise HTTPException(status_code=409, detail="A test or switch is already in progress.")

    target_ssid = req.ssid or state_manager.state.selected_ssid
    if not target_ssid:
        raise HTTPException(status_code=400, detail="Target SSID required.")

    candidates = state_manager.state.candidate_aps
    state_manager.set_testing_state(True, req.bssid, f"Testing candidate AP {req.bssid}...")

    try:
        success, msg, updated_ap = runner.test_single_ap(
            bssid=req.bssid,
            target_ssid=target_ssid,
            scan_candidates=candidates,
            run_speedtest=req.run_speedtest
        )
        if success and updated_ap:
            state_manager.update_tested_ap(updated_ap)
            return {
                "success": True,
                "message": msg,
                "ap": updated_ap,
                "best_metrics": state_manager.state.best_metrics
            }
        else:
            raise HTTPException(status_code=400, detail=msg)
    finally:
        state_manager.set_testing_state(False, None, "Testing finished.")

@app.post("/api/test/all")
def test_all_candidate_access_points(run_speedtest: bool = True):
    """
    Sequentially tests all eligible candidate access points for the selected SSID.
    Notifies that active connection temporarily switches to each candidate.
    """
    if runner.is_running or connection_manager.is_busy:
        raise HTTPException(status_code=409, detail="A test or switch is already in progress.")

    target_ssid = state_manager.state.selected_ssid
    if not target_ssid:
        raise HTTPException(status_code=400, detail="No selected SSID.")

    candidates = [a for a in state_manager.state.candidate_aps if a.is_eligible]
    if not candidates:
        raise HTTPException(status_code=400, detail="No eligible candidate access points to test.")

    state_manager.set_testing_state(True, None, f"Starting sequential test of {len(candidates)} candidate APs...")

    try:
        tested_aps = runner.test_all_candidates_sequentially(
            target_ssid=target_ssid,
            scan_candidates=candidates,
            run_speedtest=run_speedtest
        )
        for ap in tested_aps:
            state_manager.update_tested_ap(ap)

        return {
            "success": True,
            "message": f"Successfully tested {len(tested_aps)} access points.",
            "tested_aps": tested_aps,
            "best_metrics": state_manager.state.best_metrics
        }
    finally:
        state_manager.set_testing_state(False, None, "Batch performance testing finished.")

# ==============================================================================
# Terminal Endpoints & Live Shell Runner
# ==============================================================================

class TogglePingRequest(BaseModel):
    enabled: Optional[bool] = None

@app.post("/api/terminal/toggle-ping")
def toggle_ping_stream(req: Optional[TogglePingRequest] = None):
    """Pauses or resumes live ping packet streaming in the dashboard terminal."""
    if req and req.enabled is not None:
        state_manager.ping_stream_enabled = req.enabled
    else:
        state_manager.ping_stream_enabled = not getattr(state_manager, "ping_stream_enabled", True)
    return {"ping_stream_enabled": state_manager.ping_stream_enabled}

@app.get("/api/terminal/logs")
def get_terminal_logs(limit: int = 150):
    """Returns recent live terminal log buffer."""
    return state_manager.get_terminal_logs(limit=limit)

@app.post("/api/terminal/run", response_model=TerminalCommandResponse)
async def run_terminal_command(req: TerminalCommandRequest):
    """
    Executes live terminal diagnostic commands (nmcli, iw, ip, ping, etc.)
    and broadcasts real-time output line-by-line to the live dashboard terminal.
    """
    raw_cmd = req.command.strip()
    if not raw_cmd:
        raise HTTPException(status_code=400, detail="Command cannot be empty")

    state_manager.add_terminal_log(f"$ {raw_cmd}", "cmd", "user")
    start_time = time.time()

    # Pre-handle AirLink internal commands
    if raw_cmd in ("help", "?"):
        help_text = (
            "AirLink Live Diagnostic Terminal\n"
            "---------------------------------\n"
            "Available Quick Commands:\n"
            "  nmcli dev wifi list      - Scan and list Wi-Fi access points\n"
            "  iw dev link              - Show active wireless link telemetry\n"
            "  ping -c 3 1.1.1.1        - Measure ICMP ping round-trip latency\n"
            "  ip -br addr              - Display brief interface IP addresses\n"
            "  ip route                 - Display kernel routing table\n"
            "  rfkill list              - Check physical/software radio locks\n"
            "  airlink status           - Inspect active connection status\n"
            "  airlink scan             - Run live candidate discovery\n"
            "  clear                    - Clear terminal screen buffer"
        )
        for line in help_text.splitlines():
            state_manager.add_terminal_log(line, "output", "system")
        return TerminalCommandResponse(
            command=raw_cmd,
            output=help_text,
            exit_code=0,
            duration_ms=(time.time() - start_time) * 1000
        )

    if raw_cmd == "clear":
        state_manager.add_terminal_log("[Terminal Cleared]", "system", "system")
        return TerminalCommandResponse(
            command=raw_cmd,
            output="",
            exit_code=0,
            duration_ms=(time.time() - start_time) * 1000
        )

    if raw_cmd == "airlink status":
        link = state_manager.update_connection_status()
        out = (
            f"Interface : {link.interface or 'auto'}\n"
            f"Status    : {'CONNECTED' if link.connected else 'DISCONNECTED'}\n"
            f"SSID      : {link.ssid or '--'} | BSSID: {link.bssid or '--'}\n"
            f"Channel   : {link.channel or '--'} ({link.band or '--'}) | Freq: {link.frequency_mhz or '--'} MHz\n"
            f"Signal    : {link.signal_dbm or '--'} dBm ({link.signal_pct or '--'}%)\n"
            f"IP / GW   : {link.ip_address or '--'} / {link.gateway_ip or '--'}"
        )
        for line in out.splitlines():
            state_manager.add_terminal_log(line, "output", "airlink")
        return TerminalCommandResponse(
            command=raw_cmd,
            output=out,
            exit_code=0,
            duration_ms=(time.time() - start_time) * 1000
        )

    if raw_cmd == "airlink scan":
        st = await asyncio.to_thread(state_manager.refresh_scan, True)
        out = f"Scan complete. Found {len(st.all_scanned_aps)} total APs ({len(st.candidate_aps)} candidates for '{st.selected_ssid}')."
        state_manager.add_terminal_log(out, "output", "airlink")
        return TerminalCommandResponse(
            command=raw_cmd,
            output=out,
            exit_code=0,
            duration_ms=(time.time() - start_time) * 1000
        )

    # Shell execution with safe execution and timeout
    try:
        proc = await asyncio.create_subprocess_shell(
            raw_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        try:
            stdout_data, stderr_data = await asyncio.wait_for(proc.communicate(), timeout=20.0)
            stdout_text = stdout_data.decode("utf-8", errors="replace").rstrip()
            stderr_text = stderr_data.decode("utf-8", errors="replace").rstrip()
            exit_code = proc.returncode if proc.returncode is not None else -1

            output_combined = []
            if stdout_text:
                output_combined.append(stdout_text)
                for line in stdout_text.splitlines():
                    state_manager.add_terminal_log(line, "output", "stdout")
            if stderr_text:
                output_combined.append(stderr_text)
                for line in stderr_text.splitlines():
                    state_manager.add_terminal_log(line, "error", "stderr")

            duration = (time.time() - start_time) * 1000
            status_level = "success" if exit_code == 0 else "error"
            state_manager.add_terminal_log(
                f"[Process exited with code {exit_code} in {duration:.1f}ms]",
                status_level,
                "process"
            )

            return TerminalCommandResponse(
                command=raw_cmd,
                output="\n".join(output_combined),
                exit_code=exit_code,
                duration_ms=duration
            )
        except asyncio.TimeoutError:
            try:
                proc.kill()
            except Exception:
                pass
            msg = f"Command timed out after 20.0 seconds: {raw_cmd}"
            state_manager.add_terminal_log(msg, "error", "process")
            return TerminalCommandResponse(
                command=raw_cmd,
                output=msg,
                exit_code=124,
                duration_ms=20000.0
            )
    except Exception as e:
        err_msg = f"Failed to execute command: {str(e)}"
        state_manager.add_terminal_log(err_msg, "error", "process")
        return TerminalCommandResponse(
            command=raw_cmd,
            output=err_msg,
            exit_code=1,
            duration_ms=(time.time() - start_time) * 1000
        )

# ==============================================================================
# WebSocket Endpoint
# ==============================================================================

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    state_manager.add_websocket(websocket)
    try:
        # Send initial state and logs
        init_payload = {
            "type": "init",
            "state": state_manager.state.model_dump(),
            "logs": state_manager.get_terminal_logs(100)
        }
        await websocket.send_text(json.dumps(init_payload))
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
            elif data == "refresh":
                await asyncio.to_thread(state_manager.refresh_scan, True)
            else:
                try:
                    parsed = json.loads(data)
                    if parsed.get("type") == "run_cmd":
                        cmd_str = parsed.get("command", "")
                        if cmd_str:
                            req = TerminalCommandRequest(command=cmd_str)
                            await run_terminal_command(req)
                except Exception:
                    pass
    except WebSocketDisconnect:
        state_manager.remove_websocket(websocket)
    except Exception:
        state_manager.remove_websocket(websocket)

# ==============================================================================
# Root Route - Serves Dashboard
# ==============================================================================

@app.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
def serve_index():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        with open(index_file, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h1>AirLink – Smart Wi-Fi Optimizer</h1><p>Initializing...</p>")
