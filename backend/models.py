"""
Pydantic Models for AirLink – Smart Wi-Fi Optimizer
Location: /data/AirLink/backend/models.py
No database models. In-memory data structures only.
"""

from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

class WifiAP(BaseModel):
    bssid: str
    ssid: str
    band: str                         # "2.4 GHz", "5 GHz", "6 GHz"
    channel: int
    frequency_mhz: int
    channel_width: Optional[str] = None
    signal_pct: int                   # 0 - 100%
    signal_dbm: int                   # e.g. -56 dBm
    rate: Optional[str] = None        # e.g. "1170 Mbit/s"
    security: str                     # e.g. "WPA2", "Open"
    in_use: bool = False
    mode: Optional[str] = "Infra"
    bars: Optional[str] = ""
    
    # Authorized client count or explanation
    connected_clients: Optional[int] = None
    client_count_note: str = "Connected device count unavailable – administrator access required."
    
    # Live measured performance (in-memory)
    download_speed_mbps: Optional[float] = None
    upload_speed_mbps: Optional[float] = None
    latency_ms: Optional[float] = None
    jitter_ms: Optional[float] = None
    packet_loss_pct: Optional[float] = None
    quality_score: Optional[float] = None
    last_tested: Optional[str] = None
    
    # Eligibility for same-SSID switching
    is_eligible: bool = False

class CurrentConnectionInfo(BaseModel):
    interface: str = ""
    connected: bool = False
    ssid: Optional[str] = None
    bssid: Optional[str] = None
    frequency_mhz: Optional[float] = None
    channel: Optional[int] = None
    band: Optional[str] = None
    channel_width: Optional[str] = None
    signal_dbm: Optional[int] = None
    signal_pct: Optional[int] = None
    rx_bitrate: Optional[str] = None
    tx_bitrate: Optional[str] = None
    ip_address: Optional[str] = None
    gateway_ip: Optional[str] = None
    connection_name: Optional[str] = None
    
    # Live channel utilization statistics (iw survey dump)
    channel_utilization_supported: bool = False
    channel_utilization_text: str = "Channel utilization unavailable on this Wi-Fi adapter/driver."
    channel_active_ms: Optional[int] = None
    channel_busy_ms: Optional[int] = None
    channel_receive_ms: Optional[int] = None
    channel_transmit_ms: Optional[int] = None
    channel_utilization_pct: Optional[float] = None
    
    timestamp: str = Field(default_factory=now_iso)

class BestNetworkMetrics(BaseModel):
    best_download: Optional[WifiAP] = None
    best_upload: Optional[WifiAP] = None
    lowest_latency: Optional[WifiAP] = None
    best_overall: Optional[WifiAP] = None
    recommendation_reason: Optional[str] = None

class SwitchRequest(BaseModel):
    bssid: str
    ssid: Optional[str] = None

class SwitchResult(BaseModel):
    success: bool
    message: str
    previous_bssid: Optional[str] = None
    current_bssid: Optional[str] = None
    restored: bool = False
    verified: bool = False
    details: Optional[Dict[str, Any]] = None

class AutoSelectResponse(BaseModel):
    candidate: Optional[WifiAP] = None
    reason: str
    requires_confirmation: bool = True

class TerminalCommandRequest(BaseModel):
    command: str = Field(..., min_length=1, max_length=500)

class TerminalLogEntry(BaseModel):
    text: str
    level: str = "info"  # "info", "success", "warn", "error", "cmd", "output"
    timestamp: str = Field(default_factory=now_iso)
    source: str = "system"

class TerminalCommandResponse(BaseModel):
    command: str
    output: str
    exit_code: int
    duration_ms: float
    timestamp: str = Field(default_factory=now_iso)

class DashboardState(BaseModel):
    current_connection: CurrentConnectionInfo
    selected_ssid: Optional[str] = None
    available_ssids: List[str] = []
    candidate_aps: List[WifiAP] = []
    all_scanned_aps: List[WifiAP] = []
    same_ssid_count: int = 0
    can_switch: bool = False
    best_metrics: BestNetworkMetrics = Field(default_factory=BestNetworkMetrics)
    is_scanning: bool = False
    is_testing: bool = False
    is_switching: bool = False
    testing_bssid: Optional[str] = None
    status_message: str = "Ready"
    last_updated: str = Field(default_factory=now_iso)
