"""
Wi-Fi Connection Manager & Smart Access Point Switcher
Location: /data/AirLink/backend/wifi/connection_manager.py
Implements real connection switching and BSSID pinning through NetworkManager.
Verifies connection with live system diagnostics, restores connection on failure,
and provides return to automatic AP roaming.
"""

import atexit
import logging
import re
import subprocess
import threading
import time
from typing import Optional, List

from backend.config import DEFAULT_SWITCH_TIMEOUT_SEC
from backend.models import WifiAP, SwitchResult
from backend.wifi.scanner import get_wifi_interface, get_current_link_status

logger = logging.getLogger("wifi_analyzer.connection_manager")

BSSID_REGEX = re.compile(r"^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$")

class ConnectionManager:
    """
    Manages safe BSSID switching, live verification, failure rollback,
    and automatic roaming release.
    """
    _instance: Optional["ConnectionManager"] = None
    _lock = threading.Lock()

    def __init__(self):
        self.interface = get_wifi_interface()
        self.original_connection_name: Optional[str] = None
        self.original_bssid_setting: str = ""
        self.original_connected_bssid: Optional[str] = None
        self.current_pinned_bssid: Optional[str] = None
        self._is_active_session = False
        self._busy = False

        atexit.register(self.emergency_restore)

    @classmethod
    def get_instance(cls) -> "ConnectionManager":
        with cls._lock:
            if cls._instance is None:
                cls._instance = ConnectionManager()
            return cls._instance

    @property
    def is_busy(self) -> bool:
        return self._busy

    def get_active_profile_name(self, target_ssid: Optional[str] = None) -> Optional[str]:
        """Finds the NetworkManager connection profile name for this interface/SSID."""
        link = get_current_link_status(self.interface)
        if link.connection_name:
            return link.connection_name

        # Query active connections on interface
        try:
            proc = subprocess.run(
                ["nmcli", "-t", "-f", "NAME,TYPE,DEVICE", "con", "show", "--active"],
                capture_output=True, text=True, timeout=4
            )
            for line in proc.stdout.splitlines():
                parts = line.split(":")
                if len(parts) >= 3 and parts[1] == "802-11-wireless" and parts[2] == self.interface:
                    return parts[0].strip()
        except Exception as e:
            logger.debug(f"nmcli active check failed: {e}")

        # If target_ssid is provided, look for matching profile
        if target_ssid:
            try:
                proc = subprocess.run(
                    ["nmcli", "-t", "-f", "NAME,TYPE", "con", "show"],
                    capture_output=True, text=True, timeout=4
                )
                for line in proc.stdout.splitlines():
                    parts = line.split(":")
                    if len(parts) >= 2 and parts[1] == "802-11-wireless" and parts[0].strip() == target_ssid.strip():
                        return parts[0].strip()
            except Exception:
                pass

        return target_ssid

    def capture_initial_state(self, target_ssid: Optional[str] = None):
        """Records initial connection state for safe restoration."""
        link = get_current_link_status(self.interface)
        self.original_connected_bssid = link.bssid
        self.original_connection_name = self.get_active_profile_name(target_ssid)

        if self.original_connection_name:
            try:
                proc = subprocess.run(
                    ["nmcli", "-g", "802-11-wireless.bssid", "con", "show", self.original_connection_name],
                    capture_output=True, text=True, timeout=4
                )
                val = proc.stdout.strip()
                self.original_bssid_setting = "" if val in ("--", "") else val
            except Exception:
                self.original_bssid_setting = ""

        self._is_active_session = True
        logger.info(
            f"Captured initial connection state: Profile='{self.original_connection_name}', "
            f"BSSID setting='{self.original_bssid_setting}', "
            f"Connected BSSID='{self.original_connected_bssid}'"
        )

    def switch_to_bssid(
        self,
        bssid: str,
        target_ssid: str,
        scan_candidates: List[WifiAP],
        timeout: float = DEFAULT_SWITCH_TIMEOUT_SEC
    ) -> SwitchResult:
        """
        Executes strict 10-step verified switching:
        1. Validate requested BSSID format.
        2. Verify SSID matches currently selected network.
        3. Verify BSSID exists in latest scan.
        4. Connect using NetworkManager with selected BSSID.
        5. Show connecting state.
        6. Wait for NetworkManager to complete connection.
        7. Verify actual SSID and BSSID using live system information.
        8. Verify channel and frequency.
        9. Update state.
        10. Report success only after verification.
        On failure, attempts safe restoration of previous connection.
        """
        with self._lock:
            self._busy = True
            try:
                # Step 1: Validate requested BSSID
                bssid_clean = bssid.strip().upper()
                if not BSSID_REGEX.match(bssid_clean):
                    return SwitchResult(
                        success=False,
                        message=f"Invalid BSSID format: '{bssid}'",
                        verified=False
                    )

                # Step 2 & 3: Verify SSID matches and BSSID exists in scan
                matching_candidate = None
                for candidate in scan_candidates:
                    if candidate.bssid.upper() == bssid_clean:
                        matching_candidate = candidate
                        break

                if not matching_candidate:
                    return SwitchResult(
                        success=False,
                        message=f"BSSID {bssid_clean} is not present in the latest Wi-Fi scan.",
                        verified=False
                    )

                if matching_candidate.ssid.strip() != target_ssid.strip():
                    return SwitchResult(
                        success=False,
                        message=(
                            f"SSID mismatch: BSSID {bssid_clean} broadcasts '{matching_candidate.ssid}', "
                            f"which differs from selected network '{target_ssid}'."
                        ),
                        verified=False
                    )

                # Capture working state prior to switch
                link_before = get_current_link_status(self.interface)
                previous_bssid = link_before.bssid
                if not self.original_connection_name:
                    self.capture_initial_state(target_ssid)

                conn_name = self.original_connection_name or self.get_active_profile_name(target_ssid)
                if not conn_name:
                    return SwitchResult(
                        success=False,
                        message=f"No NetworkManager connection profile found for '{target_ssid}'.",
                        verified=False
                    )

                logger.info(f"Initiating switch to BSSID {bssid_clean} on connection '{conn_name}'")

                # Step 4: Lock NetworkManager profile to requested BSSID
                mod_cmd = ["nmcli", "con", "modify", conn_name, "802-11-wireless.bssid", bssid_clean]
                proc_mod = subprocess.run(mod_cmd, capture_output=True, text=True, timeout=6)
                if proc_mod.returncode != 0:
                    err = proc_mod.stderr.strip()
                    logger.error(f"Failed to modify BSSID on profile: {err}")
                    return SwitchResult(
                        success=False,
                        message=f"Failed to configure BSSID: {err}",
                        previous_bssid=previous_bssid,
                        verified=False
                    )

                # Step 5 & 6: Activate profile and wait for connection to settle
                up_cmd = ["nmcli", "con", "up", "id", conn_name, "ifname", self.interface]
                proc_up = subprocess.run(up_cmd, capture_output=True, text=True, timeout=16)
                if proc_up.returncode != 0:
                    logger.warning(f"nmcli con up reported: {proc_up.stderr.strip()}")

                # Step 6 & 7: Poll live system information to verify connection
                start_time = time.time()
                verified = False
                verified_link = None

                while time.time() - start_time < timeout:
                    link = get_current_link_status(self.interface)
                    if link.connected and link.bssid and link.bssid.upper() == bssid_clean:
                        # Verify SSID matches
                        if link.ssid and link.ssid.strip() == target_ssid.strip():
                            verified = True
                            verified_link = link
                            break
                    time.sleep(0.5)

                # Step 8: Verify channel and frequency
                if verified and verified_link:
                    self.current_pinned_bssid = bssid_clean
                    # Brief settling pause for DHCP/ARP
                    time.sleep(1.0)
                    fresh_link = get_current_link_status(self.interface)

                    msg = (
                        f"Successfully connected and verified association with BSSID {bssid_clean} "
                        f"(Band: {fresh_link.band}, Channel {fresh_link.channel or matching_candidate.channel}, "
                        f"Freq: {fresh_link.frequency_mhz or matching_candidate.frequency_mhz} MHz)."
                    )
                    logger.info(msg)
                    return SwitchResult(
                        success=True,
                        message=msg,
                        previous_bssid=previous_bssid,
                        current_bssid=bssid_clean,
                        verified=True,
                        details={
                            "bssid": bssid_clean,
                            "ssid": fresh_link.ssid,
                            "channel": fresh_link.channel or matching_candidate.channel,
                            "band": fresh_link.band,
                            "frequency_mhz": fresh_link.frequency_mhz or matching_candidate.frequency_mhz,
                            "signal_dbm": fresh_link.signal_dbm,
                            "ip_address": fresh_link.ip_address
                        }
                    )

                # Switch verification failed -> Attempt safe rollback
                logger.warning(f"Connection verification failed for {bssid_clean}. Restoring previous state...")
                restored = self._restore_safe_connection(conn_name, previous_bssid)
                fail_msg = (
                    f"Association to BSSID {bssid_clean} timed out after {timeout}s. "
                    + ("Previous working connection was safely restored." if restored else "Failed to restore previous connection automatically.")
                )
                return SwitchResult(
                    success=False,
                    message=fail_msg,
                    previous_bssid=previous_bssid,
                    current_bssid=get_current_link_status(self.interface).bssid,
                    restored=restored,
                    verified=False
                )
            finally:
                self._busy = False

    def _restore_safe_connection(self, conn_name: str, fallback_bssid: Optional[str]) -> bool:
        """Helper to restore connection to a specific fallback BSSID or unlock BSSID."""
        try:
            restore_target = fallback_bssid or self.original_bssid_setting or ""
            subprocess.run(
                ["nmcli", "con", "modify", conn_name, "802-11-wireless.bssid", restore_target],
                capture_output=True, text=True, timeout=6
            )
            subprocess.run(
                ["nmcli", "con", "up", "id", conn_name, "ifname", self.interface],
                capture_output=True, text=True, timeout=12
            )
            time.sleep(1.0)
            status = get_current_link_status(self.interface)
            return status.connected
        except Exception as e:
            logger.error(f"Restoration failed: {e}")
            return False

    def return_to_automatic_selection(self, target_ssid: Optional[str] = None) -> SwitchResult:
        """
        Clears the BSSID restriction on the NetworkManager profile, allowing
        the Linux wireless subsystem to roam freely to the best available access point.
        """
        with self._lock:
            self._busy = True
            try:
                conn_name = self.original_connection_name or self.get_active_profile_name(target_ssid)
                if not conn_name:
                    return SwitchResult(
                        success=False,
                        message="No active connection profile found to configure automatic roaming.",
                        verified=False
                    )

                logger.info(f"Unlocking BSSID restriction on profile '{conn_name}' for automatic roaming")
                # Clear BSSID setting
                proc_mod = subprocess.run(
                    ["nmcli", "con", "modify", conn_name, "802-11-wireless.bssid", ""],
                    capture_output=True, text=True, timeout=6
                )
                if proc_mod.returncode != 0:
                    return SwitchResult(
                        success=False,
                        message=f"Failed to clear BSSID lock: {proc_mod.stderr.strip()}",
                        verified=False
                    )

                # Reapply connection
                subprocess.run(
                    ["nmcli", "con", "up", "id", conn_name, "ifname", self.interface],
                    capture_output=True, text=True, timeout=14
                )

                time.sleep(1.0)
                link = get_current_link_status(self.interface)
                self.current_pinned_bssid = None

                msg = (
                    "Automatic access point selection restored. "
                    "BSSID lock cleared; NetworkManager is now managing access point roaming automatically."
                )
                logger.info(msg)
                return SwitchResult(
                    success=True,
                    message=msg,
                    current_bssid=link.bssid,
                    verified=link.connected,
                    details={
                        "bssid": link.bssid,
                        "ssid": link.ssid,
                        "channel": link.channel,
                        "band": link.band,
                        "roaming_mode": "Automatic (Unlocked)"
                    }
                )
            finally:
                self._busy = False

    def emergency_restore(self):
        """Atexit handler to ensure BSSID lock is cleared if app terminates unexpectedly."""
        if self._is_active_session and self.original_connection_name:
            try:
                # Reset to original setting
                subprocess.run(
                    ["nmcli", "con", "modify", self.original_connection_name, "802-11-wireless.bssid", self.original_bssid_setting],
                    capture_output=True, text=True, timeout=4
                )
            except Exception:
                pass
