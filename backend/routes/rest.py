"""
REST API Endpoints for AirLink – Smart Wi-Fi Optimizer
Location: /data/AirLink/backend/routes/rest.py
"""

import asyncio
import time
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.models import (
    WifiAP,
    CurrentConnectionInfo,
    DashboardState,
    SwitchRequest,
    SwitchResult,
    AutoSelectResponse,
    TerminalCommandRequest,
    TerminalCommandResponse,
)
from backend.wifi.connection_manager import ConnectionManager
from backend.services.optimizer import recommend_best_candidate
from backend.services.runner import LivePerformanceRunner
from backend.state import StateManager

router = APIRouter()

state_manager = StateManager.get_instance()
connection_manager = ConnectionManager.get_instance()
runner = LivePerformanceRunner.get_instance()


class SelectSSIDRequest(BaseModel):
    ssid: str = Field(..., min_length=1, max_length=64)


class ReturnAutomaticRequest(BaseModel):
    ssid: Optional[str] = None


class TestAPRequest(BaseModel):
    bssid: str
    ssid: Optional[str] = None
    run_speedtest: bool = True


class TogglePingRequest(BaseModel):
    enabled: Optional[bool] = None


@router.get("/api/dashboard", response_model=DashboardState)
def get_dashboard_state():
    """Returns complete real-time in-memory dashboard state."""
    state_manager.update_connection_status()
    return state_manager.state


@router.get("/api/status", response_model=CurrentConnectionInfo)
def get_current_status():
    """Returns current active Wi-Fi link parameters, PHY bitrates, and routing."""
    return state_manager.update_connection_status()


@router.post("/api/scan", response_model=DashboardState)
def trigger_scan(rescan: bool = True, ssid: Optional[str] = None):
    """Triggers live Wi-Fi discovery scan and groups same-SSID candidates."""
    return state_manager.refresh_scan(rescan=rescan, target_ssid=ssid)


@router.post("/api/select-ssid", response_model=DashboardState)
def select_ssid(req: SelectSSIDRequest):
    """Selects which SSID to focus on for candidate discovery and switching."""
    return state_manager.refresh_scan(rescan=False, target_ssid=req.ssid)


@router.post("/api/connect", response_model=SwitchResult)
@router.post("/api/switch", response_model=SwitchResult)
def connect_to_access_point(req: SwitchRequest):
    """
    Executes real one-click switching to candidate BSSID via NetworkManager.
    Strictly performs 10-step verification and failure rollback.
    """
    if connection_manager.is_busy or runner.is_running:
        raise HTTPException(
            status_code=409,
            detail="A network switch or performance test is currently in progress.",
        )

    target_ssid = req.ssid or state_manager.state.selected_ssid
    if not target_ssid:
        raise HTTPException(
            status_code=400,
            detail="Target SSID must be specified or selected.",
        )

    candidates = state_manager.state.candidate_aps
    state_manager.set_switching_state(
        True, f"Connecting to BSSID {req.bssid} on network '{target_ssid}'..."
    )

    try:
        result = connection_manager.switch_to_bssid(
            bssid=req.bssid,
            target_ssid=target_ssid,
            scan_candidates=candidates,
        )
        state_manager.refresh_scan(rescan=False, target_ssid=target_ssid)
        return result
    finally:
        state_manager.set_switching_state(
            False, result.message if "result" in locals() else "Ready"
        )


@router.post("/api/return-automatic", response_model=SwitchResult)
@router.post("/api/roam", response_model=SwitchResult)
def return_to_automatic_roaming(req: Optional[ReturnAutomaticRequest] = None):
    """
    Clears the BSSID restriction on NetworkManager profile, allowing
    automatic roaming to the best access point.
    """
    if connection_manager.is_busy or runner.is_running:
        raise HTTPException(status_code=409, detail="Operation in progress.")

    target_ssid = (req.ssid if req else None) or state_manager.state.selected_ssid
    state_manager.set_switching_state(
        True, "Clearing BSSID lock and restoring automatic roaming..."
    )

    try:
        result = connection_manager.return_to_automatic_selection(target_ssid)
        state_manager.refresh_scan(rescan=False, target_ssid=target_ssid)
        return result
    finally:
        state_manager.set_switching_state(
            False, result.message if "result" in locals() else "Ready"
        )


@router.get("/api/auto-select", response_model=AutoSelectResponse)
def get_auto_select_recommendation():
    """
    Evaluates candidate access points based on live measurements (or signal fallback).
    Always requires user confirmation before switching!
    """
    current_bssid = state_manager.state.current_connection.bssid
    candidates = state_manager.state.candidate_aps
    return recommend_best_candidate(candidates, current_bssid)


@router.post("/api/test/current")
def test_current_connection(run_speedtest: bool = True):
    """Measures actual performance of currently connected access point."""
    if runner.is_running or connection_manager.is_busy:
        raise HTTPException(
            status_code=409, detail="A test or switch is already in progress."
        )

    link = state_manager.update_connection_status()
    if not link.connected or not link.bssid:
        raise HTTPException(
            status_code=400, detail="Cannot test: Wi-Fi is currently disconnected."
        )

    current_ap = next(
        (a for a in state_manager.state.candidate_aps if a.bssid == link.bssid), None
    )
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
            in_use=True,
        )

    state_manager.set_testing_state(
        True, link.bssid, f"Measuring live performance on active AP {link.bssid}..."
    )
    try:
        updated_ap = runner.measure_active_link(
            current_ap, run_speedtest=run_speedtest
        )
        state_manager.update_tested_ap(updated_ap)
        return {
            "success": True,
            "message": f"Completed performance test for {updated_ap.bssid}",
            "ap": updated_ap,
            "best_metrics": state_manager.state.best_metrics,
        }
    finally:
        state_manager.set_testing_state(False, None, "Performance test complete.")


@router.post("/api/test/ap")
def test_specific_access_point(req: TestAPRequest):
    """
    Measures actual performance of a specific candidate access point.
    Temporarily switches connection if not already connected.
    """
    if runner.is_running or connection_manager.is_busy:
        raise HTTPException(
            status_code=409, detail="A test or switch is already in progress."
        )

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
            run_speedtest=req.run_speedtest,
        )
        if success and updated_ap:
            state_manager.update_tested_ap(updated_ap)
            return {
                "success": True,
                "message": msg,
                "ap": updated_ap,
                "best_metrics": state_manager.state.best_metrics,
            }
        else:
            raise HTTPException(status_code=400, detail=msg)
    finally:
        state_manager.set_testing_state(False, None, "Testing finished.")


@router.post("/api/test/all")
def test_all_candidate_access_points(run_speedtest: bool = True):
    """
    Sequentially tests all eligible candidate access points for the selected SSID.
    Notifies that active connection temporarily switches to each candidate.
    """
    if runner.is_running or connection_manager.is_busy:
        raise HTTPException(
            status_code=409, detail="A test or switch is already in progress."
        )

    target_ssid = state_manager.state.selected_ssid
    if not target_ssid:
        raise HTTPException(status_code=400, detail="No selected SSID.")

    candidates = [a for a in state_manager.state.candidate_aps if a.is_eligible]
    if not candidates:
        raise HTTPException(
            status_code=400, detail="No eligible candidate access points to test."
        )

    state_manager.set_testing_state(
        True, None, f"Starting sequential test of {len(candidates)} candidate APs..."
    )

    try:
        tested_aps = runner.test_all_candidates_sequentially(
            target_ssid=target_ssid,
            scan_candidates=candidates,
            run_speedtest=run_speedtest,
        )
        for ap in tested_aps:
            state_manager.update_tested_ap(ap)

        return {
            "success": True,
            "message": f"Successfully tested {len(tested_aps)} access points.",
            "tested_aps": tested_aps,
            "best_metrics": state_manager.state.best_metrics,
        }
    finally:
        state_manager.set_testing_state(
            False, None, "Batch performance testing finished."
        )


@router.post("/api/terminal/toggle-ping")
def toggle_ping_stream(req: Optional[TogglePingRequest] = None):
    """Pauses or resumes live ping packet streaming in the dashboard terminal."""
    if req and req.enabled is not None:
        state_manager.ping_stream_enabled = req.enabled
    else:
        state_manager.ping_stream_enabled = not getattr(
            state_manager, "ping_stream_enabled", True
        )
    return {"ping_stream_enabled": state_manager.ping_stream_enabled}


@router.get("/api/terminal/logs")
def get_terminal_logs(limit: int = 150):
    """Returns recent live terminal log buffer."""
    return state_manager.get_terminal_logs(limit=limit)


@router.post("/api/terminal/run", response_model=TerminalCommandResponse)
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
            duration_ms=(time.time() - start_time) * 1000,
        )

    if raw_cmd == "clear":
        state_manager.add_terminal_log("[Terminal Cleared]", "system", "system")
        return TerminalCommandResponse(
            command=raw_cmd,
            output="",
            exit_code=0,
            duration_ms=(time.time() - start_time) * 1000,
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
            duration_ms=(time.time() - start_time) * 1000,
        )

    if raw_cmd == "airlink scan":
        st = await asyncio.to_thread(state_manager.refresh_scan, True)
        out = (
            f"Scan complete. Found {len(st.all_scanned_aps)} total APs "
            f"({len(st.candidate_aps)} candidates for '{st.selected_ssid}')."
        )
        state_manager.add_terminal_log(out, "output", "airlink")
        return TerminalCommandResponse(
            command=raw_cmd,
            output=out,
            exit_code=0,
            duration_ms=(time.time() - start_time) * 1000,
        )

    try:
        proc = await asyncio.create_subprocess_shell(
            raw_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout_data, stderr_data = await asyncio.wait_for(
                proc.communicate(), timeout=20.0
            )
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
                "process",
            )

            return TerminalCommandResponse(
                command=raw_cmd,
                output="\n".join(output_combined),
                exit_code=exit_code,
                duration_ms=duration,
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
                duration_ms=20000.0,
            )
    except Exception as e:
        err_msg = f"Failed to execute command: {str(e)}"
        state_manager.add_terminal_log(err_msg, "error", "process")
        return TerminalCommandResponse(
            command=raw_cmd,
            output=err_msg,
            exit_code=1,
            duration_ms=(time.time() - start_time) * 1000,
        )

