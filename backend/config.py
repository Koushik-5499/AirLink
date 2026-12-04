"""
Configuration for AirLink – Smart Wi-Fi Optimizer
Location: /data/AirLink/backend/config.py
All measurements and operations are live. No database is used.
"""

import os
from pathlib import Path

# Base Paths
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# Server Configuration (Strictly bound to localhost by default)
SERVER_HOST = os.getenv("AIRLINK_HOST", os.getenv("WIFI_ANALYZER_HOST", "127.0.0.1"))
SERVER_PORT = int(os.getenv("AIRLINK_PORT", os.getenv("WIFI_ANALYZER_PORT", "8000")))

# Dynamic Interface Discovery (defaults to None to trigger auto-detection)
CONFIGURED_INTERFACE = os.getenv("AIRLINK_INTERFACE", os.getenv("WIFI_INTERFACE", None))

# Default Target SSID (can be dynamically overridden by user or current connection)
DEFAULT_TARGET_SSID = os.getenv("AIRLINK_TARGET_SSID", os.getenv("WIFI_TARGET_SSID", ""))

# Latency & Stability Targets
DEFAULT_PING_TARGET = os.getenv("AIRLINK_PING_TARGET", os.getenv("WIFI_PING_TARGET", "1.1.1.1"))
FALLBACK_PING_TARGET = "8.8.8.8"
DEFAULT_DNS_TARGET = "cloudflare.com"

# Live Performance Testing Parameters
DEFAULT_PING_COUNT = 5
DEFAULT_PING_TIMEOUT_SEC = 2
DEFAULT_SWITCH_TIMEOUT_SEC = 15.0
DEFAULT_SPEEDTEST_BYTES = 10_000_000   # 10 MB payload for download test
DEFAULT_UPLOAD_BYTES = 2_000_000       # 2 MB payload for upload test

# Composite Quality Scoring Weights (Must sum to 1.0)
WEIGHT_DOWNLOAD = 0.35
WEIGHT_UPLOAD = 0.15
WEIGHT_GATEWAY_LATENCY = 0.15
WEIGHT_INTERNET_LATENCY = 0.10
WEIGHT_PACKET_LOSS = 0.15
WEIGHT_JITTER = 0.05
WEIGHT_SIGNAL = 0.05

# Reliable Live Speedtest Endpoints
DOWNLOAD_TEST_ENDPOINTS = [
    "https://speed.cloudflare.com/__down?bytes=",
    "https://proof.ovh.net/files/10Mb.dat",
    "https://speedtest.tele2.net/10MB.zip"
]

UPLOAD_TEST_ENDPOINTS = [
    "https://speed.cloudflare.com/__up",
    "https://httpbin.org/post"
]

# Optional Authorized Administrator Client Count Data File
# Only loaded if an authorized network administrator provides it.
ADMIN_DATA_FILE = BASE_DIR / "admin_client_data.json"

