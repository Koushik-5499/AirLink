"""
Tests for FastAPI Endpoints and Dashboard Routing
"""

import unittest
from fastapi.testclient import TestClient
from backend.api import app

class TestAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_root_serves_html(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("AirLink", response.text)
        self.assertIn("Available Access Points", response.text)

    def test_api_status_endpoint(self):
        response = self.client.get("/api/status")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("interface", data)
        self.assertIn("connected", data)
        self.assertIn("channel_utilization_text", data)

    def test_api_dashboard_endpoint(self):
        response = self.client.get("/api/dashboard")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("current_connection", data)
        self.assertIn("candidate_aps", data)
        self.assertIn("best_metrics", data)

    def test_auto_select_requires_confirmation(self):
        response = self.client.get("/api/auto-select")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data.get("requires_confirmation"))

    def test_terminal_logs_endpoint(self):
        response = self.client.get("/api/terminal/logs")
        self.assertEqual(response.status_code, 200)
        logs = response.json()
        self.assertIsInstance(logs, list)
        self.assertGreaterEqual(len(logs), 1)

    def test_terminal_run_command_help(self):
        response = self.client.post("/api/terminal/run", json={"command": "help"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get("exit_code"), 0)
        self.assertIn("AirLink Live Diagnostic Terminal", data.get("output"))

    def test_terminal_run_command_echo(self):
        response = self.client.post("/api/terminal/run", json={"command": "echo 'AirLink Live'"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get("exit_code"), 0)
        self.assertIn("AirLink Live", data.get("output"))

    def test_switch_and_connect_endpoints_exist(self):
        # Validation test: invalid BSSID rejected by both /api/connect and /api/switch with 200 / false or 400
        res_connect = self.client.post("/api/connect", json={"bssid": "00:11:22:33:44:55", "ssid": "TestNet"})
        self.assertIn(res_connect.status_code, (200, 400, 409))
        res_switch = self.client.post("/api/switch", json={"bssid": "00:11:22:33:44:55", "ssid": "TestNet"})
        self.assertIn(res_switch.status_code, (200, 400, 409))

    def test_toggle_ping_endpoint(self):
        res = self.client.post("/api/terminal/toggle-ping", json={"enabled": True})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json().get("ping_stream_enabled"))

if __name__ == "__main__":
    unittest.main()

