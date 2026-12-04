"""
Tests for Scanner, Same-SSID Detection, and Interface Discovery
"""

import unittest
from backend.wifi.scanner import (
    freq_to_band,
    freq_to_channel,
    split_nmcli_line,
    group_same_ssid_candidates
)
from backend.models import WifiAP

class TestScanner(unittest.TestCase):
    def test_freq_to_band(self):
        self.assertEqual(freq_to_band(2412), "2.4 GHz")
        self.assertEqual(freq_to_band(2462), "2.4 GHz")
        self.assertEqual(freq_to_band(5180), "5 GHz")
        self.assertEqual(freq_to_band(5745), "5 GHz")
        self.assertEqual(freq_to_band(6000), "6 GHz")

    def test_freq_to_channel(self):
        self.assertEqual(freq_to_channel(2412), 1)
        self.assertEqual(freq_to_channel(2437), 6)
        self.assertEqual(freq_to_channel(2462), 11)
        self.assertEqual(freq_to_channel(5180), 36)
        self.assertEqual(freq_to_channel(5745), 149)

    def test_split_nmcli_line(self):
        sample_line = r"*:00\:11\:22\:33\:44\:55:Corporate-WiFi:Infra:149:5745 MHz:1170 Mbit/s:65:▂▄▆_:--"
        tokens = split_nmcli_line(sample_line)
        self.assertEqual(tokens[0], "*")
        self.assertEqual(tokens[1], "00:11:22:33:44:55")
        self.assertEqual(tokens[2], "Corporate-WiFi")
        self.assertEqual(tokens[3], "Infra")
        self.assertEqual(tokens[4], "149")
        self.assertEqual(tokens[7], "65")

    def test_same_ssid_candidate_grouping(self):
        aps = [
            WifiAP(bssid="00:11:22:33:44:01", ssid="Office-WiFi", band="2.4 GHz", channel=6, frequency_mhz=2437, signal_pct=80, signal_dbm=-60, security="WPA2"),
            WifiAP(bssid="00:11:22:33:44:02", ssid="Office-WiFi", band="5 GHz", channel=36, frequency_mhz=5180, signal_pct=70, signal_dbm=-65, security="WPA2"),
            WifiAP(bssid="00:11:22:33:44:03", ssid="Office-WiFi", band="5 GHz", channel=149, frequency_mhz=5745, signal_pct=90, signal_dbm=-55, security="WPA2", in_use=True),
            WifiAP(bssid="AA:BB:CC:DD:EE:FF", ssid="Other-Network", band="2.4 GHz", channel=1, frequency_mhz=2412, signal_pct=60, signal_dbm=-70, security="WPA2")
        ]

        target_ssid, candidates, can_switch, explanation = group_same_ssid_candidates(aps, "Office-WiFi")
        self.assertEqual(target_ssid, "Office-WiFi")
        self.assertEqual(len(candidates), 3)
        self.assertTrue(can_switch)
        self.assertIn("3 candidate", explanation)

        # In-use AP should have is_eligible set
        self.assertTrue(all(c.is_eligible for c in candidates))

    def test_single_ap_cannot_switch(self):
        aps = [
            WifiAP(bssid="00:11:22:33:44:01", ssid="Single-AP-Net", band="2.4 GHz", channel=6, frequency_mhz=2437, signal_pct=80, signal_dbm=-60, security="WPA2"),
            WifiAP(bssid="AA:BB:CC:DD:EE:FF", ssid="Other-Network", band="2.4 GHz", channel=1, frequency_mhz=2412, signal_pct=60, signal_dbm=-70, security="WPA2")
        ]
        target_ssid, candidates, can_switch, explanation = group_same_ssid_candidates(aps, "Single-AP-Net")
        self.assertEqual(len(candidates), 1)
        self.assertFalse(can_switch)
        self.assertIn("requires at least two distinct BSSIDs", explanation)

if __name__ == "__main__":
    unittest.main()
