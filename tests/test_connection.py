"""
Tests for Connection Manager BSSID Validation and Safety Guardrails
"""

import unittest
from backend.wifi.connection_manager import ConnectionManager, BSSID_REGEX
from backend.models import WifiAP

class TestConnection(unittest.TestCase):
    def test_bssid_validation(self):
        valid_bssids = [
            "00:11:22:33:44:55",
            "aa:bb:cc:dd:ee:ff",
            "12:34:56:78:9A:BC",
            "AA-BB-CC-DD-EE-FF"
        ]
        invalid_bssids = [
            "invalid_bssid",
            "00:11:22:33:44",
            "00:11:22:33:44:55:66",
            "00:11:22:ZZ:44:55",
            "; rm -rf / ;",
            ""
        ]

        for b in valid_bssids:
            self.assertTrue(bool(BSSID_REGEX.match(b)), f"Should be valid: {b}")

        for b in invalid_bssids:
            self.assertFalse(bool(BSSID_REGEX.match(b)), f"Should be invalid: {b}")

    def test_switch_validation_rejects_missing_candidate(self):
        cm = ConnectionManager.get_instance()
        candidates = [
            WifiAP(bssid="00:11:22:33:44:01", ssid="TestSSID", band="2.4 GHz", channel=6, frequency_mhz=2437, signal_pct=80, signal_dbm=-60, security="WPA2", is_eligible=True)
        ]
        # Attempting to switch to a BSSID not in candidate scan
        res = cm.switch_to_bssid("AA:BB:CC:DD:EE:FF", "TestSSID", candidates)
        self.assertFalse(res.success)
        self.assertIn("not present in the latest Wi-Fi scan", res.message)

    def test_switch_validation_rejects_ssid_mismatch(self):
        cm = ConnectionManager.get_instance()
        candidates = [
            WifiAP(bssid="00:11:22:33:44:01", ssid="DifferentSSID", band="2.4 GHz", channel=6, frequency_mhz=2437, signal_pct=80, signal_dbm=-60, security="WPA2", is_eligible=True)
        ]
        res = cm.switch_to_bssid("00:11:22:33:44:01", "ExpectedSSID", candidates)
        self.assertFalse(res.success)
        self.assertIn("SSID mismatch", res.message)

if __name__ == "__main__":
    unittest.main()

