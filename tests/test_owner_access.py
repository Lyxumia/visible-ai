"""Owner access inside the private LAN/Tailscale network without key/login locks."""
from __future__ import annotations

import json
import unittest

from fastapi.testclient import TestClient

from app import main, security


class OwnerAccessTests(unittest.TestCase):
    def test_private_network_classification(self):
        for host in ("127.0.0.1", "192.168.1.50", "10.1.2.3", "172.20.1.5",
                     "100.64.1.1", "100.125.113.87", "fe80::1", "fc00::1", "testclient"):
            self.assertTrue(security.is_private_client_host(host), host)
        for host in ("203.0.113.9", "8.8.8.8", "1.1.1.1", "2001:4860:4860::8888", "", None):
            self.assertFalse(security.is_private_client_host(host), host)

    def test_local_owner_has_direct_api_and_health_is_open_mode(self):
        client = TestClient(main.app)
        health = client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertFalse(health.json()["pairing_required"])
        self.assertTrue(health.json()["local_network_only"])
        session = client.get("/api/auth/session")
        self.assertEqual(session.status_code, 200)
        data = session.json()
        self.assertTrue(data["authenticated"])
        self.assertEqual(data["role"], "device")
        self.assertTrue(data.get("local_network"))
        for url in ("/", "/admin", "/api/client/config", "/api/admin/overview?profile=marco", "/api/admin/config"):
            self.assertEqual(client.get(url).status_code, 200, url)
        frame = client.post("/api/avatar/3d/frame", content=b"{}",
                            headers={"content-type": "application/json"})
        self.assertNotIn(frame.status_code, (401, 403))

    def test_websocket_owner_access_without_token(self):
        client = TestClient(main.app)
        with client.websocket_connect("/ws") as ws:
            ws.send_text(json.dumps({"type": "auth", "role": "device", "token": "",
                                     "hello": {"name": "Eigentümer", "platform": "Mac", "mode": "client"}}))
            msg = json.loads(ws.receive_text())
            self.assertEqual(msg["type"], "ready")
        with client.websocket_connect("/ws") as ws:
            ws.send_text(json.dumps({"type": "auth", "role": "admin", "token": ""}))
            msg = json.loads(ws.receive_text())
            self.assertEqual(msg["type"], "admin_ready")

    def test_public_client_rejected(self):
        public = TestClient(main.app, client=("203.0.113.9", 5555))
        for url in ("/", "/admin", "/api/health", "/api/auth/session", "/api/admin/overview", "/api/client/config"):
            self.assertEqual(public.get(url).status_code, 403, url)

    def test_no_key_or_login_prompts_in_surfaces(self):
        admin = (main.WEB / "admin.html").read_text(encoding="utf-8")
        for forbidden in ('id="login-token"', 'id="login-screen"', 'type="password"',
                          'id="smart-api-key"', 'id="llm-api-key"', 'id="vision-api-key"',
                          'id="ha-token"', 'data/secrets.json'):
            self.assertNotIn(forbidden, admin)
        for path in (main.WEB / "index.html", main.WEB / "static/index.html"):
            index = path.read_text(encoding="utf-8")
            self.assertNotIn('id="pairForm"', index)
            self.assertNotIn('id="pairCode"', index)
        for path in (main.WEB / "app.js", main.WEB / "static/app.js"):
            self.assertNotIn("show(els.pairingOverlay, true)", path.read_text(encoding="utf-8"))
        swift = (main.ROOT / "macapp/VisibleAIApp.swift").read_text(encoding="utf-8")
        for forbidden in ("promptForAdminToken", "promptTokenAlert", "windows-admin-token",
                          "Admin-Schlüssel", "keychainService", "/admin#t="):
            self.assertNotIn(forbidden, swift)


if __name__ == "__main__":
    unittest.main()
