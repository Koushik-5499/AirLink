"""
Tests for Live Performance Measurement Functions
"""

import unittest
from backend.services.performance import ping_target, get_default_gateway, test_dns_latency as measure_dns_latency

class TestPerformance(unittest.TestCase):
    def test_ping_loopback(self):
        # 127.0.0.1 must respond with 0% loss and very low latency
        res = ping_target("127.0.0.1", count=2, interval_sec=0.1)
        self.assertTrue(res["success"])
        self.assertEqual(res["packet_loss_pct"], 0.0)
        self.assertIsNotNone(res["avg_ms"])
        self.assertLess(res["avg_ms"], 10.0)

    def test_get_default_gateway(self):
        gw = get_default_gateway()
        if gw:
            self.assertRegex(gw, r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$")

    def test_dns_latency_call(self):
        lat = measure_dns_latency("localhost")
        self.assertIsNotNone(lat)
        self.assertGreaterEqual(lat, 0.0)

if __name__ == "__main__":
    unittest.main()
