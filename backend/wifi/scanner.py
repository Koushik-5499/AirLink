"""
Real-time Wi-Fi Scanner and Interface Discovery
Location: /data/AirLink/backend/wifi/scanner.py
Dynamically discovers wireless interfaces and scans live Wi-Fi networks using nmcli and iw.
"""

import re
import subprocess
import logging
from typing import List, Optional, Tuple, Dict
from pathlib import Path

from backend.config import CONFIGURED_INTERFACE
from backend.models import WifiAP, CurrentConnectionInfo
from backend.wifi.channel_analyzer import get_iw_survey_statistics
from backend.wifi.client_research import get_client_count_for_bssid

logger = logging.getLogger("wifi_analyzer.scanner")

_DISCOVERED_IFACE: Optional[str] = None

def get_wifi_interface(force_refresh: bool = False) -> str:
    """
    Dynamically discovers the active Wi-Fi interface.
    Never hardcodes any interface name.
    Priority:
    1. CONFIGURED_INTERFACE env var (if explicitly provided)
    2. nmcli wifi devices
    3. iw dev interfaces
    4. /sys/class/net/*/wireless
    """
    global _DISCOVERED_IFACE
    if _DISCOVERED_IFACE and not force_refresh:
        return _DISCOVERED_IFACE

    # 1. Environment variable override
    if CONFIGURED_INTERFACE:
        _DISCOVERED_IFACE = CONFIGURED_INTERFACE
        return _DISCOVERED_IFACE

    # 2. Check nmcli for wifi devices
    try:
        proc = subprocess.run(
            ["nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "dev"],
            capture_output=True, text=True, timeout=5
        )
        if proc.returncode == 0:
            connected_iface = None
            any_wifi_iface = None
            for line in proc.stdout.strip().splitlines():
                parts = line.split(":")
                if len(parts) >= 2 and parts[1].strip() == "wifi":
                    dev = parts[0].strip()
                    state = parts[2].strip() if len(parts) > 2 else ""
                    if "p2p-dev" in dev:
                        continue
                    if state == "connected":
                        connected_iface = dev
                        break
                    elif not any_wifi_iface:
                        any_wifi_iface = dev
            if connected_iface:
                _DISCOVERED_IFACE = connected_iface
                return _DISCOVERED_IFACE
            if any_wifi_iface:
                _DISCOVERED_IFACE = any_wifi_iface
                return _DISCOVERED_IFACE
    except Exception as e:
        logger.debug(f"nmcli dev check failed: {e}")

    # 3. Check iw dev
    try:
        proc = subprocess.run(["iw", "dev"], capture_output=True, text=True, timeout=5)
        if proc.returncode == 0:
            for line in proc.stdout.splitlines():
                line = line.strip()
                if line.startswith("Interface "):
                    candidate = line.split()[1]
                    if "p2p" not in candidate:
                        _DISCOVERED_IFACE = candidate
                        return _DISCOVERED_IFACE
    except Exception as e:
        logger.debug(f"iw dev check failed: {e}")

    # 4. Check /sys/class/net/*/wireless
    try:
        sys_net = Path("/sys/class/net")
        if sys_net.exists():
            for iface_path in sys_net.iterdir():
                if (iface_path / "wireless").exists() or (iface_path / "phy80211").exists():
                    name = iface_path.name
                    if "p2p" not in name:
                        _DISCOVERED_IFACE = name
                        return _DISCOVERED_IFACE
    except Exception as e:
        logger.debug(f"sysfs check failed: {e}")

    raise RuntimeError("No Wi-Fi wireless interface detected on this system. Please check wireless hardware.")

def freq_to_band(freq_mhz: int) -> str:
    """Classifies frequency in MHz to Wi-Fi band."""
    if freq_mhz < 3000:
        return "2.4 GHz"
    elif 5000 <= freq_mhz < 5935:
        return "5 GHz"
    elif freq_mhz >= 5935:
        return "6 GHz"
    return "Unknown"

def freq_to_channel(freq: int) -> int:
    """Converts RF frequency (MHz) to IEEE 802.11 channel number."""
    if freq == 2484:
        return 14
    elif 2412 <= freq <= 2472:
        return (freq - 2412) // 5 + 1
    elif 5170 <= freq <= 5825:
        return (freq - 5170) // 5 + 34
    elif 5955 <= freq <= 7115:
        return (freq - 5950) // 5
    return 0

def split_nmcli_line(line: str) -> List[str]:
    """Splits nmcli terse line honoring escaped colons."""
    tokens = re.split(r"(?<!\\):", line)
    return [t.replace(r"\:", ":").strip() for t in tokens]

def get_current_link_status(iface: Optional[str] = None) -> CurrentConnectionInfo:
    """
    Collects live Wi-Fi link parameters, signal, bitrates, IP route,
    and channel survey utilization using Linux system utilities.
    """
    try:
        iface = iface or get_wifi_interface()
    except Exception:
        return CurrentConnectionInfo(interface="", connected=False)

    info = CurrentConnectionInfo(interface=iface)

    # 1. Query 'iw dev <iface> link'
    try:
        proc = subprocess.run(["iw", "dev", iface, "link"], capture_output=True, text=True, timeout=4)
        if proc.returncode == 0 and "Connected to" in proc.stdout:
            info.connected = True
            for line in proc.stdout.splitlines():
                line = line.strip()
                if line.startswith("Connected to"):
                    parts = line.split()
                    if len(parts) >= 3:
                        info.bssid = parts[2].upper()
                elif line.startswith("SSID:"):
                    info.ssid = line.split("SSID:", 1)[1].strip()
                elif line.startswith("freq:"):
                    try:
                        freq_val = float(line.split("freq:", 1)[1].strip())
                        info.frequency_mhz = freq_val
                        info.band = freq_to_band(int(freq_val))
                    except ValueError:
                        pass
                elif line.startswith("signal:"):
                    m = re.search(r"(-?\d+)\s*dBm", line)
                    if m:
                        info.signal_dbm = int(m.group(1))
                        # dBm to % approximation: % = 2 * (dBm + 100)
                        pct = int(round(2 * (info.signal_dbm + 100)))
                        info.signal_pct = max(0, min(100, pct))
                elif line.startswith("rx bitrate:"):
                    info.rx_bitrate = line.split("rx bitrate:", 1)[1].strip()
                elif line.startswith("tx bitrate:"):
                    info.tx_bitrate = line.split("tx bitrate:", 1)[1].strip()
    except Exception as e:
        logger.debug(f"iw link failed: {e}")

    # 2. Query 'iw dev <iface> info' for channel & channel width
    try:
        proc_info = subprocess.run(["iw", "dev", iface, "info"], capture_output=True, text=True, timeout=4)
        if proc_info.returncode == 0:
            for line in proc_info.stdout.splitlines():
                line = line.strip()
                if line.startswith("channel"):
                    m_chan = re.search(r"channel\s+(\d+)", line)
                    if m_chan:
                        info.channel = int(m_chan.group(1))
                    m_width = re.search(r"width:\s*([\d\w\s]+?)(?:,|$)", line)
                    if m_width:
                        info.channel_width = m_width.group(1).strip()
    except Exception as e:
        logger.debug(f"iw info failed: {e}")

    # Compute channel from frequency if still missing
    if not info.channel and info.frequency_mhz:
        info.channel = freq_to_channel(int(info.frequency_mhz))

    # 3. Query nmcli dev show for connection profile name, IP and gateway
    try:
        proc_nm = subprocess.run(
            ["nmcli", "-t", "-f", "GENERAL.CONNECTION,IP4.ADDRESS,IP4.GATEWAY", "dev", "show", iface],
            capture_output=True, text=True, timeout=4
        )
        if proc_nm.returncode == 0:
            for line in proc_nm.stdout.splitlines():
                parts = line.split(":", 1)
                if len(parts) == 2:
                    k, v = parts[0].strip(), parts[1].strip()
                    if k == "GENERAL.CONNECTION" and v and v != "--":
                        info.connection_name = v
                    elif k.startswith("IP4.ADDRESS") and not info.ip_address:
                        info.ip_address = v.split("/")[0]
                    elif k.startswith("IP4.GATEWAY") and not info.gateway_ip and v:
                        info.gateway_ip = v
    except Exception as e:
        logger.debug(f"nmcli dev show failed: {e}")

    # 4. Collect live channel survey statistics (iw survey dump)
    survey = get_iw_survey_statistics(iface)
    info.channel_utilization_supported = survey.get("supported", False)
    info.channel_utilization_text = survey.get("text", "Channel utilization unavailable on this Wi-Fi adapter/driver.")
    info.channel_active_ms = survey.get("active_ms")
    info.channel_busy_ms = survey.get("busy_ms")
    info.channel_receive_ms = survey.get("receive_ms")
    info.channel_transmit_ms = survey.get("transmit_ms")
    info.channel_utilization_pct = survey.get("utilization_pct")

    return info

def scan_wifi(rescan: bool = True, iface: Optional[str] = None) -> List[WifiAP]:
    """
    Executes live Wi-Fi discovery using nmcli.
    Collects SSID, BSSID, Channel, Frequency, Band, Signal dBm, Signal %, Rate, Security.
    """
    iface = iface or get_wifi_interface()
    rescan_arg = "yes" if rescan else "no"

    cmd = [
        "nmcli", "-t",
        "-f", "IN-USE,BSSID,SSID,MODE,CHAN,FREQ,RATE,SIGNAL,BARS,SECURITY",
        "dev", "wifi", "list",
        "--rescan", rescan_arg,
        "ifname", iface
    ]

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=12)
        if proc.returncode != 0:
            # Fallback without --rescan
            proc = subprocess.run(
                ["nmcli", "-t", "-f", "IN-USE,BSSID,SSID,MODE,CHAN,FREQ,RATE,SIGNAL,BARS,SECURITY", "dev", "wifi", "list", "ifname", iface],
                capture_output=True, text=True, timeout=8
            )
    except subprocess.TimeoutExpired:
        proc = subprocess.run(
            ["nmcli", "-t", "-f", "IN-USE,BSSID,SSID,MODE,CHAN,FREQ,RATE,SIGNAL,BARS,SECURITY", "dev", "wifi", "list"],
            capture_output=True, text=True, timeout=6
        )
    except Exception as e:
        logger.error(f"Wi-Fi scan failed: {e}")
        return []

    link = get_current_link_status(iface)
    results: List[WifiAP] = []
    seen_bssids = set()

    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        fields = split_nmcli_line(line)
        if len(fields) < 10:
            continue

        in_use_str, bssid, ssid, mode, chan_str, freq_str, rate, signal_str, bars, security = fields[:10]
        bssid = bssid.upper()
        if not bssid or bssid in seen_bssids:
            continue
        seen_bssids.add(bssid)

        in_use = (in_use_str == "*") or (link.connected and link.bssid and link.bssid.upper() == bssid)

        try:
            channel = int(chan_str)
        except ValueError:
            channel = 0

        # Frequency parsing: e.g. "5745 MHz"
        freq_mhz = 0
        m_freq = re.search(r"(\d+)", freq_str)
        if m_freq:
            freq_mhz = int(m_freq.group(1))

        if freq_mhz > 0:
            band = freq_to_band(freq_mhz)
        else:
            band = "5 GHz" if channel > 14 else "2.4 GHz"

        try:
            signal_pct = int(signal_str)
        except ValueError:
            signal_pct = 0

        # Approximate dBm from signal %: dBm = (pct / 2) - 100
        signal_dbm = int(round((signal_pct / 2.0) - 100))
        signal_dbm = max(-100, min(-20, signal_dbm))

        # Check authorized client count telemetry
        client_count, client_note = get_client_count_for_bssid(bssid)

        ap = WifiAP(
            bssid=bssid,
            ssid=ssid if ssid else "<Hidden SSID>",
            band=band,
            channel=channel,
            frequency_mhz=freq_mhz,
            signal_pct=signal_pct,
            signal_dbm=signal_dbm,
            rate=rate if rate else None,
            security=security if security else "Open",
            in_use=in_use,
            mode=mode if mode else "Infra",
            bars=bars if bars else "",
            connected_clients=client_count,
            client_count_note=client_note
        )
        results.append(ap)

    return results

def group_same_ssid_candidates(aps: List[WifiAP], target_ssid: Optional[str] = None) -> Tuple[str, List[WifiAP], bool, str]:
    """
    Identifies candidate access points sharing the exact same SSID.
    Returns:
    (selected_ssid, candidate_aps, can_switch, explanation)
    Eligibility requires:
    1. Same SSID
    2. At least 2 distinct BSSIDs discovered in scan
    3. Valid BSSIDs available in latest scan
    """
    if not aps:
        return "", [], False, "No access points discovered in the latest scan."

    # Determine target SSID: provided > currently connected > SSID with most APs
    if not target_ssid:
        # Find in-use AP
        in_use_ap = next((a for a in aps if a.in_use and a.ssid and "<Hidden" not in a.ssid), None)
        if in_use_ap:
            target_ssid = in_use_ap.ssid
        else:
            # Count frequencies of each SSID
            counts: Dict[str, int] = {}
            for a in aps:
                if a.ssid and "<Hidden" not in a.ssid:
                    counts[a.ssid] = counts.get(a.ssid, 0) + 1
            if counts:
                target_ssid = max(counts, key=counts.get)
            else:
                target_ssid = aps[0].ssid

    target_ssid_clean = target_ssid.strip()
    candidates = [a for a in aps if a.ssid.strip() == target_ssid_clean]

    # Deduplicate by BSSID
    unique_candidates: List[WifiAP] = []
    seen = set()
    for c in candidates:
        if c.bssid not in seen:
            unique_candidates.append(c)
            seen.add(c.bssid)

    # Sort candidates: in-use first, then by signal strength descending
    unique_candidates.sort(key=lambda x: (not x.in_use, -x.signal_pct))

    distinct_count = len(unique_candidates)
    if distinct_count >= 2:
        can_switch = True
        explanation = (
            f"Found {distinct_count} candidate access points/radios broadcasting SSID '{target_ssid_clean}'. "
            "One-click switching is enabled. Note: These candidates may be multiple radios (2.4 GHz/5 GHz) "
            "on the same physical access point or distinct access points."
        )
        for c in unique_candidates:
            c.is_eligible = True
    else:
        can_switch = False
        if distinct_count == 1:
            explanation = (
                f"Only 1 access point detected for SSID '{target_ssid_clean}' ({unique_candidates[0].bssid}). "
                "Same-SSID switching requires at least two distinct BSSIDs broadcasting the same network."
            )
        else:
            explanation = f"No access points discovered matching SSID '{target_ssid_clean}'."

    return target_ssid_clean, unique_candidates, can_switch, explanation
