"""
Client Population Telemetry Module
Enforces authorized access rules: only reports connected client counts when provided
by an authorized administrator API or authorized data export.
No unauthorized ARP scanning, packet sniffing, or MAC probing.
"""

import json
import logging
from typing import Tuple, Optional
from backend.config import ADMIN_DATA_FILE

logger = logging.getLogger("wifi_analyzer.client_research")

UNAVAILABLE_MSG = "Connected device count unavailable – administrator access required."

def get_client_count_for_bssid(bssid: str) -> Tuple[Optional[int], str]:
    """
    Checks if authorized administrator client count telemetry exists for the given BSSID.
    If no authorized data exists, strictly returns (None, UNAVAILABLE_MSG).
    """
    if not ADMIN_DATA_FILE.exists():
        return None, UNAVAILABLE_MSG

    try:
        with open(ADMIN_DATA_FILE, "r") as f:
            data = json.load(f)
            counts = data.get("station_counts", {})
            bssid_upper = bssid.upper()
            if bssid_upper in counts:
                count = int(counts[bssid_upper])
                return count, f"{count} devices (Authorized Admin Telemetry)"
    except Exception as e:
        logger.warning(f"Failed to read admin client data: {e}")

    return None, UNAVAILABLE_MSG
