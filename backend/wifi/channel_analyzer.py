"""
Live Channel Utilization Analyzer
Uses Linux wireless driver statistics via 'iw dev <iface> survey dump'.
Strictly adheres to scientific truth: displays unavailable message if driver does not expose survey data.
"""

import re
import subprocess
import logging
from typing import Dict, Any

logger = logging.getLogger("wifi_analyzer.channel_analyzer")

def get_iw_survey_statistics(iface: str) -> Dict[str, Any]:
    """
    Queries 'iw dev <iface> survey dump' for hardware channel survey telemetry.
    If the driver does not provide usable survey data, reports unavailable.
    Does NOT invent or estimate utilization based on nearby SSIDs.
    """
    result = {
        "supported": False,
        "text": "Channel utilization unavailable on this Wi-Fi adapter/driver.",
        "active_ms": None,
        "busy_ms": None,
        "receive_ms": None,
        "transmit_ms": None,
        "utilization_pct": None,
        "noise_dbm": None
    }

    if not iface:
        return result

    try:
        proc = subprocess.run(
            ["iw", "dev", iface, "survey", "dump"],
            capture_output=True, text=True, timeout=3
        )
        output = proc.stdout.strip()
        if not output or proc.returncode != 0:
            return result

        # Look for [in use] frequency or the latest entry with active time
        in_use_block = False
        parsed_data = {}
        for line in output.splitlines():
            line = line.strip()
            if line.startswith("Survey data for"):
                in_use_block = "[in use]" in line
            elif in_use_block or not parsed_data:
                if "channel active time:" in line:
                    m = re.search(r"(\d+)\s*ms", line)
                    if m:
                        parsed_data["active_ms"] = int(m.group(1))
                elif "channel busy time:" in line:
                    m = re.search(r"(\d+)\s*ms", line)
                    if m:
                        parsed_data["busy_ms"] = int(m.group(1))
                elif "channel receive time:" in line:
                    m = re.search(r"(\d+)\s*ms", line)
                    if m:
                        parsed_data["receive_ms"] = int(m.group(1))
                elif "channel transmit time:" in line:
                    m = re.search(r"(\d+)\s*ms", line)
                    if m:
                        parsed_data["transmit_ms"] = int(m.group(1))
                elif "noise:" in line:
                    m = re.search(r"(-?\d+)\s*dBm", line)
                    if m:
                        parsed_data["noise_dbm"] = int(m.group(1))

        if parsed_data.get("active_ms") and parsed_data["active_ms"] > 0:
            result["supported"] = True
            result["active_ms"] = parsed_data.get("active_ms")
            result["busy_ms"] = parsed_data.get("busy_ms")
            result["receive_ms"] = parsed_data.get("receive_ms")
            result["transmit_ms"] = parsed_data.get("transmit_ms")
            result["noise_dbm"] = parsed_data.get("noise_dbm")

            busy = parsed_data.get("busy_ms", 0) or 0
            active = parsed_data["active_ms"]
            pct = round((busy / float(active)) * 100.0, 1)
            result["utilization_pct"] = min(100.0, max(0.0, pct))
            result["text"] = f"{result['utilization_pct']}% (Active: {active}ms, Busy: {busy}ms)"
    except Exception as e:
        logger.debug(f"iw survey dump failed: {e}")

    return result
