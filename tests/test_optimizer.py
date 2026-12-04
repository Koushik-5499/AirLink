"""
Tests for Optimizer, Scoring, and Auto-Selection
"""

import unittest
from backend.models import WifiAP
from backend.services.optimizer import (
    calculate_ap_quality_score,
    rank_best_metrics,
    recommend_best_candidate,
    normalize_download,
    normalize_latency,
    normalize_packet_loss
)

class TestOptimizer(unittest.TestCase):
    def test_normalizers(self):
        self.assertEqual(normalize_download(40.0), 100.0)
        self.assertEqual(normalize_download(20.0), 50.0)
        self.assertEqual(normalize_download(0.0), 0.0)

        self.assertEqual(normalize_packet_loss(0.0), 100.0)
        self.assertEqual(normalize_packet_loss(2.0), 80.0)
        self.assertEqual(normalize_packet_loss(20.0), 0.0)

        self.assertEqual(normalize_latency(10.0, target_low=10.0), 100.0)
        self.assertLess(normalize_latency(200.0, target_low=20.0), 50.0)

    def test_quality_scoring_and_ranking(self):
        # AP 1: Fast 5GHz, low latency, no loss
        ap1 = WifiAP(
            bssid="00:11:22:33:44:01",
            ssid="Company-Net",
            band="5 GHz",
            channel=149,
            frequency_mhz=5745,
            signal_pct=75,
            signal_dbm=-58,
            security="WPA2",
            latency_ms=15.0,
            jitter_ms=2.0,
            packet_loss_pct=0.0,
            download_speed_mbps=35.0,
            upload_speed_mbps=15.0,
            is_eligible=True
        )
        ap1.quality_score = calculate_ap_quality_score(ap1)

        # AP 2: High signal 2.4GHz but high latency and packet loss
        ap2 = WifiAP(
            bssid="00:11:22:33:44:02",
            ssid="Company-Net",
            band="2.4 GHz",
            channel=6,
            frequency_mhz=2437,
            signal_pct=95,
            signal_dbm=-48,
            security="WPA2",
            latency_ms=90.0,
            jitter_ms=25.0,
            packet_loss_pct=8.0,
            download_speed_mbps=4.0,
            upload_speed_mbps=1.0,
            is_eligible=True
        )
        ap2.quality_score = calculate_ap_quality_score(ap2)

        self.assertGreater(ap1.quality_score, ap2.quality_score)
        self.assertGreater(ap1.quality_score, 70.0)
        self.assertLess(ap2.quality_score, 45.0)

        metrics = rank_best_metrics([ap1, ap2])
        self.assertEqual(metrics.best_download.bssid, "00:11:22:33:44:01")
        self.assertEqual(metrics.lowest_latency.bssid, "00:11:22:33:44:01")
        self.assertEqual(metrics.best_overall.bssid, "00:11:22:33:44:01")

    def test_auto_select_requires_confirmation(self):
        ap1 = WifiAP(
            bssid="00:11:22:33:44:01",
            ssid="Company-Net",
            band="5 GHz",
            channel=149,
            frequency_mhz=5745,
            signal_pct=75,
            signal_dbm=-58,
            security="WPA2",
            latency_ms=15.0,
            download_speed_mbps=35.0,
            quality_score=85.0,
            is_eligible=True
        )
        rec = recommend_best_candidate([ap1], current_bssid="00:11:22:33:44:02")
        self.assertTrue(rec.requires_confirmation)
        self.assertEqual(rec.candidate.bssid, "00:11:22:33:44:01")
        self.assertIn("Recommended based on live measurements", rec.reason)

    def test_auto_select_preliminary_signal_fallback(self):
        # When no performance measurements exist, fallback to strongest signal
        ap1 = WifiAP(bssid="00:11:22:33:44:01", ssid="Company-Net", band="5 GHz", channel=149, frequency_mhz=5745, signal_pct=60, signal_dbm=-70, security="WPA2", is_eligible=True)
        ap2 = WifiAP(bssid="00:11:22:33:44:02", ssid="Company-Net", band="2.4 GHz", channel=6, frequency_mhz=2437, signal_pct=85, signal_dbm=-55, security="WPA2", is_eligible=True)

        rec = recommend_best_candidate([ap1, ap2], current_bssid="00:11:22:33:44:01")
        self.assertTrue(rec.requires_confirmation)
        self.assertEqual(rec.candidate.bssid, "00:11:22:33:44:02")
        self.assertIn("Preliminary recommendation based on signal strength", rec.reason)

if __name__ == "__main__":
    unittest.main()
