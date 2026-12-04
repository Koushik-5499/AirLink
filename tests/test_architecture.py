"""
Architecture, Frontend Asset, WebSocket, and Security Verification Tests
"""

import json
import os
import unittest
from pathlib import Path
from fastapi.testclient import TestClient

from backend.api import app, _is_allowed_client
from backend.config import SERVER_HOST, SERVER_PORT, FRONTEND_DIR, BASE_DIR
from backend.state import StateManager


class TestArchitecture(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_localhost_default_config(self):
        self.assertEqual(SERVER_HOST, "127.0.0.1")
        self.assertEqual(SERVER_PORT, 8000)
        self.assertTrue(FRONTEND_DIR.exists())
        self.assertTrue((FRONTEND_DIR / "index.html").exists())

    def test_frontend_static_assets_served(self):
        assets = [
            "/static/css/styles.css",
            "/static/js/app.js",
            "/static/js/api.js",
            "/static/js/ws.js",
            "/static/js/utils.js",
            "/static/js/components/connectionCard.js",
            "/static/js/components/apTable.js",
            "/static/js/components/bestMetrics.js",
            "/static/js/components/terminalMonitor.js",
            "/static/assets/favicon.svg",
        ]
        for path in assets:
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200, f"Failed to serve {path}")

    def test_websocket_init_and_ping_pong(self):
        with self.client.websocket_connect("/ws") as ws:
            raw = ws.receive_text()
            payload = json.loads(raw)
            self.assertEqual(payload.get("type"), "init")
            self.assertIn("state", payload)
            self.assertIn("logs", payload)

            ws.send_text("ping")
            self.assertEqual(ws.receive_text(), "pong")

    def test_client_ip_filter(self):
        self.assertTrue(_is_allowed_client("127.0.0.1"))
        self.assertTrue(_is_allowed_client("::1"))
        self.assertTrue(_is_allowed_client("localhost"))
        self.assertTrue(_is_allowed_client("10.0.0.5"))
        self.assertTrue(_is_allowed_client("192.168.1.25"))
        self.assertFalse(_is_allowed_client("8.8.8.8"))
        self.assertFalse(_is_allowed_client("invalid-host"))

    def test_state_manager_logs_buffer(self):
        sm = StateManager.get_instance()
        sm.add_terminal_log("architecture test log", "info", "test")
        logs = sm.get_terminal_logs(limit=5)
        self.assertTrue(any(l["text"] == "architecture test log" for l in logs))

    def test_scripts_exist_and_executable(self):
        scripts_dir = BASE_DIR / "scripts"
        expected = ["install.sh", "start.sh", "stop.sh", "run.sh", "diagnose.sh"]
        for name in expected:
            script = scripts_dir / name
            self.assertTrue(script.exists(), f"Missing script: {script}")
            self.assertTrue(os.access(script, os.X_OK), f"Script not executable: {script}")


if __name__ == "__main__":
    unittest.main()

