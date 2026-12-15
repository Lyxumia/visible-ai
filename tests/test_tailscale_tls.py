import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import config, security


class TailscaleTlsTests(unittest.TestCase):
    def test_windows_without_network_does_not_run_macos_commands(self):
        with patch.object(config.sys, "platform", "win32"), \
                patch.object(config.socket, "socket", side_effect=OSError("offline")), \
                patch.object(config.subprocess, "run") as run:
            self.assertEqual(config.get_lan_ips(), [])
            self.assertIn("localhost", config.get_local_hostnames())
            run.assert_not_called()

    def test_system_info_snapshot_is_cached_and_never_blocks_health_readers(self):
        import copy
        from unittest.mock import patch as _patch
        saved = copy.deepcopy(config._SYS_INFO)
        try:
            config._SYS_INFO.update({"at": 0.0, "lan_ips": [], "tailscale": None})
            self.assertIsNone(config.system_info_cached())
            with _patch.object(config, "get_lan_ips", return_value=["192.0.2.50"]) as lan, \
                    _patch.object(config, "tailscale_status", return_value={"installed": True, "running": True, "dns_name": "host.tailnet.ts.net", "serve_url": "https://host.tailnet.ts.net:8443", "serve_active": True}) as ts:
                snap = config.refresh_system_info()
                lan.assert_called_once(); ts.assert_called_once()
            self.assertEqual(snap["lan_ips"], ["192.0.2.50"])
            self.assertEqual(snap["tailscale"]["dns_name"], "host.tailnet.ts.net")
            # Subsequent readers use only the in-memory snapshot: no subprocess/socket work is allowed here.
            with _patch.object(config, "get_lan_ips", side_effect=AssertionError("blocking lan probe")), \
                    _patch.object(config, "tailscale_status", side_effect=AssertionError("blocking tailscale probe")):
                cached = config.system_info_cached()
            self.assertEqual(cached["lan_ips"], ["192.0.2.50"])
            self.assertTrue(cached["tailscale"]["serve_active"])
        finally:
            config._SYS_INFO.clear(); config._SYS_INFO.update(saved)

    @patch.object(config.shutil, "which", return_value="/test/tailscale")
    @patch.object(config.subprocess, "run")
    def test_running_tailnet_yields_only_local_addresses(self, run, _which):
        payload = {"BackendState": "Running",
                   "Self": {"DNSName": "Spooky.MyTailnet.ts.net.",
                            "TailscaleIPs": ["100.115.2.3", "fd7a:115c:a1e0::4", "8.8.8.8", "invalid"]},
                   "Peer": {"a": {"TailscaleIPs": ["100.125.1.1"]}}}
        run.return_value.stdout = json.dumps(payload)
        self.assertEqual(config.get_tailscale_identity(),
                         (["100.115.2.3", "fd7a:115c:a1e0::4"], "spooky.mytailnet.ts.net"))
        payload["BackendState"] = "NeedsLogin"
        run.return_value.stdout = json.dumps(payload)
        self.assertEqual(config.get_tailscale_identity(), ([], ""))
        run.side_effect = subprocess.TimeoutExpired("tailscale", 3)
        self.assertEqual(config.get_tailscale_identity(), ([], ""))

    @patch.object(config, "load_config")
    @patch.object(config, "get_tailscale_identity", return_value=(["100.1.2.3"], "mac.example-tailnet.ts.net"))
    @patch.object(config, "get_lan_ips", return_value=["192.0.2.10"])
    @patch.object(config, "get_tailscale_cli", return_value="/Applications/Tailscale.app/Contents/MacOS/Tailscale")
    def test_primary_url_prefers_active_tailscale_serve(self, _cli, _lan, _ident, load_cfg):
        load_cfg.return_value = {"server": {"port": 8443, "public_base": "", "tailscale_serve_url": "https://mac.example-tailnet.ts.net:8443"}}
        self.assertEqual(config.primary_base_url(), "https://mac.example-tailnet.ts.net:8443")
        load_cfg.return_value = {"server": {"port": 8443, "public_base": "", "tailscale_serve_url": "https://mac.example-tailnet.ts.net:8443"}}
        _ident.return_value = ([], "")   # Tailscale not running anymore -> stale URL must be ignored
        self.assertEqual(config.primary_base_url(), "https://192.0.2.10:8443")

    @patch.object(config, "get_tailscale_cli", return_value="/usr/local/bin/tailscale")
    @patch.object(config, "update_config")
    @patch.object(config.subprocess, "run")
    @patch.object(config, "tailscale_status")
    def test_ensure_tailscale_serve_uses_dedicated_port_without_funnel(self, status, run, update, _cli):
        status.return_value = {"installed": True, "running": True, "dns_name": "mac.example-tailnet.ts.net", "serve_active": False, "serve_url": ""}
        run.return_value.returncode = 0
        run.return_value.stdout = ""
        run.return_value.stderr = ""
        with patch.object(config, "load_config", return_value={"server": {"port": 8443, "tailscale_serve_url": ""}}):
            info = config.ensure_tailscale_serve()
        self.assertTrue(info["serve_active"])
        self.assertEqual(info["serve_url"], "https://mac.example-tailnet.ts.net:8443")
        args = run.call_args[0][0]
        self.assertEqual(args[1:5], ["serve", "--bg", "--https=8443", "https+insecure://127.0.0.1:8443"])
        self.assertNotIn("funnel", " ".join(args))
        update.assert_called_with({"server": {"tailscale_serve_url": "https://mac.example-tailnet.ts.net:8443"}})

    def test_joining_tailnet_renews_server_cert_but_keeps_ca(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.multiple(security, CERT_DIR=root, CA_CERT=root / "ca.crt",
                                CA_KEY=root / "ca.key", SERVER_CERT=root / "server.crt",
                                SERVER_KEY=root / "server.key"), \
                    patch.object(config, "get_lan_ips", return_value=["192.0.2.20"]), \
                    patch.object(config, "get_local_hostnames", return_value=["localhost"]), \
                    patch.object(config, "get_tailscale_identity", return_value=([], "")) as identity:
                before = security.ensure_tls()
                identity.return_value = (["100.115.2.3", "fd7a:115c:a1e0::4"], "spooky.test.ts.net")
                after = security.ensure_tls()
                self.assertEqual(before["ca_fingerprint"], after["ca_fingerprint"])
                self.assertNotEqual(before["fingerprint"], after["fingerprint"])
                self.assertTrue({"192.0.2.20", "100.115.2.3", "fd7a:115c:a1e0::4", "spooky.test.ts.net"}
                                .issubset(after["sans"]))


if __name__ == "__main__":
    unittest.main()
