"""
Tests for Channel Survey Telemetry and Client Count Privacy Guardrails
"""

import unittest
from backend.wifi.channel_analyzer import get_iw_survey_statistics
from backend.wifi.client_research import get_client_count_for_bssid, UNAVAILABLE_MSG

class TestChannelAndClient(unittest.TestCase):
    def test_iw_survey_unavailable_handling(self):
        # On interfaces where driver does not expose survey telemetry,
        # it must return supported=False and standard message.
        stats = get_iw_survey_statistics("nonexistent_iface")
        self.assertFalse(stats["supported"])
        self.assertEqual(stats["text"], "Channel utilization unavailable on this Wi-Fi adapter/driver.")

    def test_client_count_unauthorized_privacy(self):
        # Without authorized admin file, must strictly return None and standard message
        count, note = get_client_count_for_bssid("00:11:22:33:44:01")
        self.assertIsNone(count)
        self.assertEqual(note, UNAVAILABLE_MSG)
        self.assertIn("administrator access required", note)

if __name__ == "__main__":
    unittest.main()

