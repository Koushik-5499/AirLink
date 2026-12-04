"""
Live In-Memory Dashboard State Manager
Location: /data/AirLink/app/state.py
Maintains real-time ephemeral state for the dashboard and active WebSocket connections.
No persistent storage or database. Discarded cleanly on exit.
"""

import asyncio
import json
import logging
import threading
from typing import Optional, List, Dict, Set
from fastapi import WebSocket

from app.models import (
    WifiAP,
    CurrentConnectionInfo,
    BestNetworkMetrics,
    DashboardState,
    TerminalLogEntry,
    now_iso
)
from app.scanner import (
    get_wifi_interface,
    get_current_link_status,
    scan_wifi,
    group_same_ssid_candidates
)
from app.optimizer import rank_best_metrics

logger = logging.getLogger("wifi_analyzer.state")

class StateManager:
    _instance: Optional["StateManager"] = None
    _lock = threading.RLock()

    def __init__(self):
        self.state = DashboardState(
            current_connection=CurrentConnectionInfo(),
            last_updated=now_iso()
        )
        self.cached_aps_by_bssid: Dict[str, WifiAP] = {}
        self.active_websockets: Set[WebSocket] = set()
        self.last_connected_channel: Optional[int] = None
        self.last_connected_band: Optional[str] = None
        self.last_connected_bssid: Optional[str] = None
        self.ping_stream_enabled: bool = True
        self.terminal_logs: List[Dict[str, Any]] = [
            {
                "text": "AirLink Live Channel & Ping Monitor started. Tracking packets...",
                "level": "system",
                "timestamp": now_iso(),
                "source": "monitor"
            }
        ]
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    @classmethod
    def get_instance(cls) -> "StateManager":
        with cls._lock:
            if cls._instance is None:
                cls._instance = StateManager()
            return cls._instance

    def set_event_loop(self, loop: asyncio.AbstractEventLoop):
        self._loop = loop

    def add_websocket(self, ws: WebSocket):
        self.active_websockets.add(ws)

    def remove_websocket(self, ws: WebSocket):
        self.active_websockets.discard(ws)

    def add_terminal_log(self, text: str, level: str = "info", source: str = "system") -> Dict[str, Any]:
        """Appends log entry and broadcasts to live terminal subscribers."""
        entry = {
            "text": text,
            "level": level,
            "timestamp": now_iso(),
            "source": source
        }
        with self._lock:
            self.terminal_logs.append(entry)
            if len(self.terminal_logs) > 500:
                self.terminal_logs.pop(0)

        if self.active_websockets and self._loop and self._loop.is_running():
            msg = json.dumps({"type": "terminal_log", "log": entry})
            dead_sockets = set()

            async def _send_log():
                for ws in list(self.active_websockets):
                    try:
                        await ws.send_text(msg)
                    except Exception:
                        dead_sockets.add(ws)
                for ws in dead_sockets:
                    self.active_websockets.discard(ws)

            asyncio.run_coroutine_threadsafe(_send_log(), self._loop)
        return entry

    def get_terminal_logs(self, limit: int = 150) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self.terminal_logs[-limit:])

    def broadcast_state(self):
        """Asynchronously sends state update to all active WebSocket clients."""
        if not self.active_websockets:
            return

        payload = self.state.model_dump_json()
        dead_sockets = set()

        async def _send_all():
            for ws in list(self.active_websockets):
                try:
                    await ws.send_text(payload)
                except Exception:
                    dead_sockets.add(ws)
            for ws in dead_sockets:
                self.active_websockets.discard(ws)

        if self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(_send_all(), self._loop)

    def check_channel_transition(self, link: CurrentConnectionInfo):
        """Notifies terminal whenever the connected Wi-Fi channel or BSSID changes."""
        if not link.connected or not link.channel:
            return
        if link.channel != self.last_connected_channel or link.bssid != self.last_connected_bssid:
            self.last_connected_channel = link.channel
            self.last_connected_band = link.band
            self.last_connected_bssid = link.bssid
            self.add_terminal_log(
                f"[CHANNEL CONNECTED] Active on Channel {link.channel} ({link.band or 'Wi-Fi'}) • BSSID: {link.bssid or '--'} • Freq: {link.frequency_mhz or '--'} MHz",
                "channel",
                "channel"
            )

    def update_connection_status(self) -> CurrentConnectionInfo:
        """Fetches live connection and channel survey telemetry."""
        link = get_current_link_status()
        self.check_channel_transition(link)
        with self._lock:
            self.state.current_connection = link
            self.state.last_updated = now_iso()
            # If no selected SSID yet, default to connected SSID
            if not self.state.selected_ssid and link.ssid:
                self.state.selected_ssid = link.ssid
        return link

    def refresh_scan(self, rescan: bool = True, target_ssid: Optional[str] = None) -> DashboardState:
        """Runs live scan, groups candidates for selected SSID, and updates best metrics."""
        with self._lock:
            self.state.is_scanning = True
            self.state.status_message = "Scanning wireless networks..."

        self.broadcast_state()

        try:
            # 1. Update active connection
            link = get_current_link_status()
            self.check_channel_transition(link)

            # 2. Discover live Wi-Fi networks
            scanned = scan_wifi(rescan=rescan)

            # Preserve prior live performance measurements for known BSSIDs
            for ap in scanned:
                if ap.bssid in self.cached_aps_by_bssid:
                    cached = self.cached_aps_by_bssid[ap.bssid]
                    ap.download_speed_mbps = cached.download_speed_mbps
                    ap.upload_speed_mbps = cached.upload_speed_mbps
                    ap.latency_ms = cached.latency_ms
                    ap.jitter_ms = cached.jitter_ms
                    ap.packet_loss_pct = cached.packet_loss_pct
                    ap.quality_score = cached.quality_score
                    ap.last_tested = cached.last_tested
                self.cached_aps_by_bssid[ap.bssid] = ap

            # Distinct SSIDs in range (excluding hidden)
            available_ssids = sorted(list({a.ssid for a in scanned if a.ssid and "<Hidden" not in a.ssid}))

            # Group candidates for target SSID
            ssid_to_use = target_ssid or self.state.selected_ssid or (link.ssid if link.connected else None)
            sel_ssid, candidates, can_switch, explanation = group_same_ssid_candidates(scanned, ssid_to_use)

            # Calculate best metrics among candidates
            best_metrics = rank_best_metrics(candidates)

            with self._lock:
                self.state.current_connection = link
                self.state.selected_ssid = sel_ssid
                self.state.available_ssids = available_ssids
                self.state.candidate_aps = candidates
                self.state.all_scanned_aps = scanned
                self.state.same_ssid_count = len(candidates)
                self.state.can_switch = can_switch
                self.state.best_metrics = best_metrics
                self.state.status_message = explanation
                self.state.is_scanning = False
                self.state.last_updated = now_iso()

            self.broadcast_state()
            return self.state

        finally:
            with self._lock:
                self.state.is_scanning = False

    def update_tested_ap(self, tested_ap: WifiAP):
        """Updates in-memory measurement for an AP and recalculates best metrics."""
        with self._lock:
            self.cached_aps_by_bssid[tested_ap.bssid] = tested_ap

            # Update in candidate list
            for idx, c in enumerate(self.state.candidate_aps):
                if c.bssid == tested_ap.bssid:
                    self.state.candidate_aps[idx] = tested_ap
                    break

            # Recalculate best metrics
            self.state.best_metrics = rank_best_metrics(self.state.candidate_aps)
            self.state.last_updated = now_iso()

        self.broadcast_state()

    def set_switching_state(self, is_switching: bool, message: str):
        with self._lock:
            self.state.is_switching = is_switching
            self.state.status_message = message
            self.state.last_updated = now_iso()
        self.broadcast_state()

    def set_testing_state(self, is_testing: bool, bssid: Optional[str], message: str):
        with self._lock:
            self.state.is_testing = is_testing
            self.state.testing_bssid = bssid
            self.state.status_message = message
            self.state.last_updated = now_iso()
        self.broadcast_state()

