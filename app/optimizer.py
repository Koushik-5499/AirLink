"""
Access Point Optimizer & Auto-Selection Engine
Location: /data/AirLink/app/optimizer.py
Calculates composite quality scores, ranks performance metrics, and recommends
the best access point candidate. Strictly requires confirmation before switching.
"""

from typing import List, Optional
from app.config import (
    WEIGHT_DOWNLOAD,
    WEIGHT_UPLOAD,
    WEIGHT_GATEWAY_LATENCY,
    WEIGHT_INTERNET_LATENCY,
    WEIGHT_PACKET_LOSS,
    WEIGHT_JITTER,
    WEIGHT_SIGNAL
)
from app.models import WifiAP, BestNetworkMetrics, AutoSelectResponse

def normalize_download(speed_mbps: Optional[float]) -> float:
    if not speed_mbps or speed_mbps <= 0:
        return 0.0
    return min(100.0, (speed_mbps / 40.0) * 100.0)

def normalize_upload(speed_mbps: Optional[float]) -> float:
    if not speed_mbps or speed_mbps <= 0:
        return 0.0
    return min(100.0, (speed_mbps / 20.0) * 100.0)

def normalize_latency(latency_ms: Optional[float], target_low: float = 20.0, max_tolerable: float = 250.0) -> float:
    if latency_ms is None or latency_ms < 0:
        return 0.0
    if latency_ms <= target_low:
        return 100.0
    if latency_ms >= max_tolerable:
        return 5.0
    ratio = (latency_ms - target_low) / (max_tolerable - target_low)
    return max(5.0, 100.0 - (ratio * 95.0))

def normalize_packet_loss(loss_pct: Optional[float]) -> float:
    if loss_pct is None:
        return 0.0
    if loss_pct <= 0.0:
        return 100.0
    elif loss_pct <= 2.0:
        return 80.0
    elif loss_pct <= 5.0:
        return 50.0
    elif loss_pct <= 10.0:
        return 20.0
    return 0.0

def normalize_jitter(jitter_ms: Optional[float]) -> float:
    if jitter_ms is None or jitter_ms < 0:
        return 50.0
    if jitter_ms <= 3.0:
        return 100.0
    elif jitter_ms >= 50.0:
        return 5.0
    return max(5.0, 100.0 - ((jitter_ms - 3.0) / 47.0) * 95.0)

def normalize_signal(signal_dbm: int) -> float:
    if signal_dbm >= -45:
        return 100.0
    if signal_dbm <= -85:
        return 10.0
    ratio = (signal_dbm - (-85)) / ((-45) - (-85))
    return max(10.0, min(100.0, ratio * 100.0))

def calculate_ap_quality_score(ap: WifiAP) -> float:
    """Computes a weighted composite Quality Score (0 to 100)."""
    s_dl = normalize_download(ap.download_speed_mbps)
    s_ul = normalize_upload(ap.upload_speed_mbps)
    s_gw = normalize_latency(ap.latency_ms, target_low=10.0, max_tolerable=150.0)
    s_loss = normalize_packet_loss(ap.packet_loss_pct)
    s_jit = normalize_jitter(ap.jitter_ms)
    s_sig = normalize_signal(ap.signal_dbm)

    score = (
        s_dl * WEIGHT_DOWNLOAD +
        s_ul * WEIGHT_UPLOAD +
        s_gw * WEIGHT_GATEWAY_LATENCY +
        s_loss * WEIGHT_PACKET_LOSS +
        s_jit * WEIGHT_JITTER +
        s_sig * WEIGHT_SIGNAL
    )
    return round(score, 1)

def rank_best_metrics(aps: List[WifiAP]) -> BestNetworkMetrics:
    """Ranks live tested APs to identify category champions."""
    metrics = BestNetworkMetrics()
    if not aps:
        return metrics

    # Best Download
    tested_dl = [a for a in aps if a.download_speed_mbps is not None and a.download_speed_mbps > 0]
    if tested_dl:
        metrics.best_download = max(tested_dl, key=lambda x: x.download_speed_mbps or 0)

    # Best Upload
    tested_ul = [a for a in aps if a.upload_speed_mbps is not None and a.upload_speed_mbps > 0]
    if tested_ul:
        metrics.best_upload = max(tested_ul, key=lambda x: x.upload_speed_mbps or 0)

    # Lowest Latency
    tested_lat = [a for a in aps if a.latency_ms is not None and a.latency_ms > 0]
    if tested_lat:
        metrics.lowest_latency = min(tested_lat, key=lambda x: x.latency_ms or 9999)

    # Best Overall
    tested_overall = [a for a in aps if a.quality_score is not None and a.quality_score > 0]
    if tested_overall:
        metrics.best_overall = max(tested_overall, key=lambda x: x.quality_score or 0)
        top = metrics.best_overall
        metrics.recommendation_reason = (
            f"Access Point {top.bssid} ({top.band}, Channel {top.channel}) achieved the highest "
            f"Quality Score ({top.quality_score}/100) based on live throughput, latency, and stability."
        )

    return metrics

def recommend_best_candidate(aps: List[WifiAP], current_bssid: Optional[str] = None) -> AutoSelectResponse:
    """
    Evaluates discovered candidate access points for the target SSID.
    Requirement:
    1. If measured performance exists, pick highest quality score.
    2. If no reliable measurements exist, recommend strongest compatible signal as a preliminary choice and label it clearly.
    3. Always require user confirmation before switching!
    """
    eligible = [a for a in aps if a.is_eligible]
    if not eligible:
        eligible = aps

    if not eligible:
        return AutoSelectResponse(
            candidate=None,
            reason="No eligible access point candidates discovered.",
            requires_confirmation=True
        )

    tested_with_score = [a for a in eligible if a.quality_score is not None and a.quality_score > 0]

    if tested_with_score:
        tested_with_score.sort(key=lambda x: x.quality_score or 0, reverse=True)
        best = tested_with_score[0]
        if current_bssid and best.bssid.upper() == current_bssid.upper():
            reason = (
                f"Your active access point ({best.bssid}, {best.band}, Ch {best.channel}) is already the best "
                f"measured option with a Quality Score of {best.quality_score}/100."
            )
        else:
            reason = (
                f"Recommended based on live measurements: {best.bssid} ({best.band}, Channel {best.channel}) "
                f"achieved Quality Score {best.quality_score}/100 "
                f"(Download: {best.download_speed_mbps or '--'} Mbps, Latency: {best.latency_ms or '--'} ms)."
            )
        return AutoSelectResponse(
            candidate=best,
            reason=reason,
            requires_confirmation=True
        )

    # Preliminary choice based on signal strength
    eligible_sorted = sorted(eligible, key=lambda x: x.signal_pct, reverse=True)
    best_sig = eligible_sorted[0]
    reason = (
        f"Preliminary recommendation based on signal strength: Access point {best_sig.bssid} "
        f"({best_sig.band}, Channel {best_sig.channel}) has the strongest signal "
        f"({best_sig.signal_dbm} dBm / {best_sig.signal_pct}%). "
        "Live performance testing is recommended before switching for verified throughput."
    )
    return AutoSelectResponse(
        candidate=best_sig,
        reason=reason,
        requires_confirmation=True
    )
