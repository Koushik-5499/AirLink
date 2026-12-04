"""
Live Performance Testing Engine
Location: /data/AirLink/app/performance.py
Measures actual network performance (latency, jitter, packet loss, download, upload).
Strictly real measurements: no invented results, no simulated speed, no PHY bitrate substitutes.
"""

import logging
import re
import socket
import subprocess
import time
from typing import Dict, Any, Optional, Tuple
import httpx

from app.config import (
    DEFAULT_PING_TARGET,
    FALLBACK_PING_TARGET,
    DEFAULT_DNS_TARGET,
    DEFAULT_PING_COUNT,
    DEFAULT_PING_TIMEOUT_SEC,
    DEFAULT_SPEEDTEST_BYTES,
    DEFAULT_UPLOAD_BYTES,
    DOWNLOAD_TEST_ENDPOINTS,
    UPLOAD_TEST_ENDPOINTS
)

logger = logging.getLogger("wifi_analyzer.performance")

def get_default_gateway(iface: Optional[str] = None) -> Optional[str]:
    """Retrieves the default IPv4 gateway address via ip route."""
    cmd = ["ip", "route", "show", "default"]
    if iface:
        cmd.extend(["dev", iface])
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        for line in proc.stdout.splitlines():
            parts = line.strip().split()
            if len(parts) >= 3 and parts[0] == "default" and parts[1] == "via":
                return parts[2]
    except Exception as e:
        logger.debug(f"Failed to get default gateway: {e}")
    return None

def ping_target(
    host: str,
    count: int = DEFAULT_PING_COUNT,
    timeout_sec: int = DEFAULT_PING_TIMEOUT_SEC,
    interval_sec: float = 0.2
) -> Dict[str, Any]:
    """
    Executes Linux ping against target host.
    Returns:
        success: bool
        host: str
        packets_sent: int
        packets_received: int
        packet_loss_pct: float
        min_ms: Optional[float]
        avg_ms: Optional[float]
        max_ms: Optional[float]
        jitter_ms: Optional[float] (represented by ping mdev / mean deviation)
        error: Optional[str]
    """
    result = {
        "success": False,
        "host": host,
        "packets_sent": count,
        "packets_received": 0,
        "packet_loss_pct": 100.0,
        "min_ms": None,
        "avg_ms": None,
        "max_ms": None,
        "jitter_ms": None,
        "error": None
    }

    if not host:
        result["error"] = "No host provided"
        return result

    cmd = ["ping", "-c", str(count), "-W", str(timeout_sec), "-i", str(interval_sec), host]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_sec * count + 4)
        stdout = proc.stdout

        loss_match = re.search(r"(\d+)\s+packets transmitted,\s*(\d+)\s+(?:received|packets received),\s*([\d\.]+)%\s*packet loss", stdout)
        if loss_match:
            result["packets_sent"] = int(loss_match.group(1))
            result["packets_received"] = int(loss_match.group(2))
            result["packet_loss_pct"] = float(loss_match.group(3))

        rtt_match = re.search(r"rtt\s+min/avg/max/mdev\s*=\s*([\d\.]+)/([\d\.]+)/([\d\.]+)/([\d\.]+)\s*ms", stdout)
        if rtt_match:
            result["min_ms"] = round(float(rtt_match.group(1)), 2)
            result["avg_ms"] = round(float(rtt_match.group(2)), 2)
            result["max_ms"] = round(float(rtt_match.group(3)), 2)
            result["jitter_ms"] = round(float(rtt_match.group(4)), 2)
            result["success"] = (result["packets_received"] > 0)
        else:
            if result["packets_received"] > 0:
                result["success"] = True
            else:
                result["error"] = "100% packet loss / host unreachable"
    except subprocess.TimeoutExpired:
        result["error"] = "Ping timed out"
    except Exception as e:
        result["error"] = str(e)

    return result

def test_dns_latency(domain: str = DEFAULT_DNS_TARGET) -> Optional[float]:
    """Measures DNS query resolution latency in milliseconds."""
    try:
        t0 = time.time()
        socket.getaddrinfo(domain, 80)
        t1 = time.time()
        return round((t1 - t0) * 1000.0, 2)
    except Exception as e:
        logger.debug(f"DNS resolution failed: {e}")
        return None

def measure_download_speed(bytes_to_fetch: int = DEFAULT_SPEEDTEST_BYTES, max_time_sec: float = 8.0) -> Tuple[Optional[float], Optional[str]]:
    """
    Measures actual HTTP download throughput in Mbps by streaming bytes from CDN.
    Calculates: (bytes_transferred * 8) / (elapsed_seconds * 1_000_000)
    Never fakes or simulates download speed.
    """
    endpoints = [
        f"https://speed.cloudflare.com/__down?bytes={bytes_to_fetch}",
        "https://proof.ovh.net/files/10Mb.dat",
        "https://speedtest.tele2.net/10MB.zip"
    ]

    last_error = None
    for url in endpoints:
        try:
            total_bytes = 0
            start_time = time.time()
            with httpx.Client(timeout=max_time_sec + 2, follow_redirects=True) as client:
                with client.stream("GET", url) as response:
                    if response.status_code != 200:
                        continue
                    for chunk in response.iter_bytes(chunk_size=65536):
                        total_bytes += len(chunk)
                        now = time.time()
                        if now - start_time >= max_time_sec or total_bytes >= bytes_to_fetch:
                            break

            elapsed = time.time() - start_time
            if elapsed > 0.05 and total_bytes > 50000:
                mbps = round((total_bytes * 8.0) / (elapsed * 1_000_000.0), 2)
                return mbps, None
        except Exception as e:
            last_error = str(e)
            logger.debug(f"Download test failed on {url}: {e}")

    return None, last_error or "Download test failed on all endpoints"

def measure_upload_speed(payload_bytes: int = DEFAULT_UPLOAD_BYTES, max_time_sec: float = 8.0) -> Tuple[Optional[float], Optional[str]]:
    """
    Measures actual HTTP upload throughput in Mbps by posting raw payload to CDN.
    Calculates: (bytes_transferred * 8) / (elapsed_seconds * 1_000_000)
    """
    payload = b"0" * payload_bytes
    endpoints = [
        "https://speed.cloudflare.com/__up",
        "https://httpbin.org/post"
    ]

    last_error = None
    for url in endpoints:
        try:
            start_time = time.time()
            with httpx.Client(timeout=max_time_sec + 2) as client:
                resp = client.post(url, content=payload)
                if resp.status_code in (200, 204):
                    elapsed = time.time() - start_time
                    if elapsed > 0.05:
                        mbps = round((len(payload) * 8.0) / (elapsed * 1_000_000.0), 2)
                        return mbps, None
        except Exception as e:
            last_error = str(e)
            logger.debug(f"Upload test failed on {url}: {e}")

    return None, last_error or "Upload test failed on all endpoints"
