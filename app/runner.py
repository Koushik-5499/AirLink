"""
Live Performance Runner & Testing Orchestrator
Location: /data/AirLink/app/runner.py
Orchestrates live measurements on active or candidate access points.
All data is stored in-memory. No database is used.
Clearly manages temporary connection switches when testing candidate BSSIDs.
"""

import logging
import threading
import time
from typing import Optional, List, Dict, Any, Callable, Tuple

from app.models import WifiAP, CurrentConnectionInfo
from app.scanner import get_wifi_interface, get_current_link_status, scan_wifi
from app.connection_manager import ConnectionManager
from app.performance import (
    get_default_gateway,
    ping_target,
    test_dns_latency,
    measure_download_speed,
    measure_upload_speed
)
from app.optimizer import calculate_ap_quality_score, rank_best_metrics
from app.models import now_iso

logger = logging.getLogger("airlink.runner")

class LivePerformanceRunner:
    """
    Manages live performance benchmarking of discovered access points.
    Sequential execution ensures accurate results without network congestion contention.
    """
    _instance: Optional["LivePerformanceRunner"] = None
    _lock = threading.Lock()

    def __init__(self):
        self.cm = ConnectionManager.get_instance()
        self.interface = self.cm.interface
        self._is_running = False
        self._stop_requested = False
        self.current_testing_bssid: Optional[str] = None
        self.progress_callback: Optional[Callable[[str, Dict[str, Any]], None]] = None

    @classmethod
    def get_instance(cls) -> "LivePerformanceRunner":
        with cls._lock:
            if cls._instance is None:
                cls._instance = LivePerformanceRunner()
            return cls._instance

    @property
    def is_running(self) -> bool:
        return self._is_running

    def request_stop(self):
        self._stop_requested = True

    def emit(self, event_type: str, data: Dict[str, Any]):
        if self.progress_callback:
            try:
                self.progress_callback(event_type, data)
            except Exception as e:
                logger.debug(f"Progress callback error: {e}")

    def measure_active_link(self, ap: WifiAP, run_speedtest: bool = True) -> WifiAP:
        """
        Runs empirical network measurements against the currently connected AP.
        Does not simulate or invent values.
        """
        logger.info(f"Measuring performance for active AP: {ap.bssid} ({ap.band}, Ch {ap.channel})")
        self.emit("test_start", {"bssid": ap.bssid, "step": "latency"})

        # 1. Gateway Latency & Jitter
        gw = get_default_gateway(self.interface)
        if gw:
            gw_res = ping_target(gw, count=5, interval_sec=0.15)
            if gw_res["success"]:
                ap.latency_ms = gw_res["avg_ms"]
                ap.jitter_ms = gw_res["jitter_ms"]
                ap.packet_loss_pct = gw_res["packet_loss_pct"]
            else:
                ap.packet_loss_pct = 100.0

        # Fallback to internet target if gateway ping had issues
        if ap.latency_ms is None:
            net_res = ping_target("1.1.1.1", count=4, interval_sec=0.2)
            if net_res["success"]:
                ap.latency_ms = net_res["avg_ms"]
                ap.jitter_ms = net_res["jitter_ms"]
                ap.packet_loss_pct = net_res["packet_loss_pct"]

        # 2. Live Throughput (Download & Upload)
        if run_speedtest:
            self.emit("test_progress", {"bssid": ap.bssid, "step": "download"})
            dl_mbps, dl_err = measure_download_speed(bytes_to_fetch=10_000_000, max_time_sec=6.0)
            ap.download_speed_mbps = dl_mbps
            if dl_err:
                logger.debug(f"Download speed test notice for {ap.bssid}: {dl_err}")

            self.emit("test_progress", {"bssid": ap.bssid, "step": "upload"})
            ul_mbps, ul_err = measure_upload_speed(payload_bytes=2_000_000, max_time_sec=6.0)
            ap.upload_speed_mbps = ul_mbps
            if ul_err:
                logger.debug(f"Upload speed test notice for {ap.bssid}: {ul_err}")

        # 3. Calculate Composite Quality Score
        ap.quality_score = calculate_ap_quality_score(ap)
        ap.last_tested = now_iso()
        self.emit("test_complete", {"bssid": ap.bssid, "ap": ap.model_dump()})

        return ap

    def test_single_ap(
        self,
        bssid: str,
        target_ssid: str,
        scan_candidates: List[WifiAP],
        run_speedtest: bool = True
    ) -> Tuple[bool, str, Optional[WifiAP]]:
        """
        Tests a specific access point. If not currently connected, temporarily
        switches to it, runs measurements, and returns the result.
        """
        if self._is_running:
            return False, "Another performance test is currently in progress.", None

        with self._lock:
            self._is_running = True
            self.current_testing_bssid = bssid
            self._stop_requested = False

        try:
            link = get_current_link_status(self.interface)
            is_already_connected = (
                link.connected and link.bssid and link.bssid.upper() == bssid.upper()
            )

            # Find matching candidate
            target_ap = next((a for a in scan_candidates if a.bssid.upper() == bssid.upper()), None)
            if not target_ap:
                return False, f"BSSID {bssid} not found in candidate list.", None

            if is_already_connected:
                # Test in place
                updated_ap = self.measure_active_link(target_ap, run_speedtest=run_speedtest)
                return True, f"Performance test completed for active AP {bssid}.", updated_ap

            # Temporarily switch to target BSSID
            self.emit("switching", {"bssid": bssid, "message": f"Temporarily connecting to {bssid} to conduct performance tests..."})
            switch_res = self.cm.switch_to_bssid(bssid, target_ssid, scan_candidates, timeout=14.0)
            if not switch_res.success:
                return False, f"Failed to connect to AP {bssid} for testing: {switch_res.message}", None

            # Test connection
            updated_ap = self.measure_active_link(target_ap, run_speedtest=run_speedtest)
            return True, f"Performance test completed for AP {bssid}.", updated_ap

        finally:
            with self._lock:
                self._is_running = False
                self.current_testing_bssid = None

    def test_all_candidates_sequentially(
        self,
        target_ssid: str,
        scan_candidates: List[WifiAP],
        run_speedtest: bool = True
    ) -> List[WifiAP]:
        """
        Tests all eligible candidate access points sequentially.
        Notifies user that testing requires temporarily switching active connection.
        """
        if self._is_running:
            raise RuntimeError("Performance testing is already running.")

        with self._lock:
            self._is_running = True
            self._stop_requested = False

        link_orig = get_current_link_status(self.interface)
        initial_bssid = link_orig.bssid
        tested_results: List[WifiAP] = []

        try:
            total = len(scan_candidates)
            for idx, candidate in enumerate(scan_candidates):
                if self._stop_requested:
                    logger.info("Test-all sequence cancelled by user.")
                    break

                self.current_testing_bssid = candidate.bssid
                self.emit("batch_progress", {
                    "current_index": idx + 1,
                    "total": total,
                    "bssid": candidate.bssid,
                    "message": f"Testing candidate {idx + 1} of {total}: BSSID {candidate.bssid} ({candidate.band})"
                })

                # Check if already connected
                current_link = get_current_link_status(self.interface)
                if not (current_link.connected and current_link.bssid and current_link.bssid.upper() == candidate.bssid.upper()):
                    # Switch to candidate
                    sw = self.cm.switch_to_bssid(candidate.bssid, target_ssid, scan_candidates, timeout=14.0)
                    if not sw.success:
                        logger.warning(f"Failed to switch to {candidate.bssid} for testing: {sw.message}")
                        candidate.packet_loss_pct = 100.0
                        candidate.last_tested = now_iso()
                        tested_results.append(candidate)
                        continue

                # Run live measurements
                updated = self.measure_active_link(candidate, run_speedtest=run_speedtest)
                tested_results.append(updated)

                # Cooldown pause
                time.sleep(1.5)

            # If initial_bssid exists and wasn't the last tested, ask if we should restore or stay
            # We preserve current connection or safely unlock automatic selection if requested
            return tested_results

        finally:
            with self._lock:
                self._is_running = False
                self.current_testing_bssid = None
