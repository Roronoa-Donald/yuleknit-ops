"""Unit & HTTP integration tests for YuleKnit Ops (Fly.io Hack-mas).

Verifies:
  1. Box & GitHub auditing rules (duplicates, secret filenames, chaotic naming, ghost issues).
  2. Live VM zero-key scanner (passes cleanly, flags leaked tokens).
  3. Full HTTP server in Snowglobe Demo Mode + disk persistence across restarts.
  4. Full LIVE Sprites 2 Gateway simulation (proving ZERO Authorization headers leave the VM,
     live Box folder listing, upload fallback to /2.0/folders + 409 conflict reuse, /2.0/comments,
     and live GitHub repo/issue audit).
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
from unittest import mock
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import auditor
import connectors
import server


class MockSpritesGatewayHandler(BaseHTTPRequestHandler):
    """Simulates http://sprite.internal/v1/gateway/* and asserts NO Authorization header arrives."""

    received_auth_headers = []
    calls = []
    fail_upload = False
    folder_conflict = False

    def log_message(self, fmt, *args):
        pass

    def _record(self):
        self.__class__.calls.append((self.command, self.path))
        auth = self.headers.get("Authorization")
        if auth is not None:
            self.__class__.received_auth_headers.append(auth)

    def _json(self, data, status=HTTPStatus.OK):
        raw = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self._record()
        port = self.server.server_address[1]
        base = f"http://127.0.0.1:{port}"
        if self.path == "/v1/gateway/list":
            self._json(
                {
                    "connections": [
                        {"provider": "box", "gateway_base_url": f"{base}/gw/box"},
                        {"provider": "github", "gateway_base_url": f"{base}/gw/github"},
                    ],
                    "restricted": [],
                    "available": [{"provider": "deepgram", "next_step": "Attach in dashboard"}],
                }
            )
            return
        if self.path.startswith("/gw/box/2.0/folders/0/items"):
            self._json(
                {
                    "entries": [
                        {
                            "id": "501",
                            "type": "file",
                            "name": "stripe_prod_secrets.env",
                            "size": 512,
                            "modified_at": "2026-12-28T10:00:00Z",
                            "sha1": "aaa111",
                        },
                        {
                            "id": "502",
                            "type": "file",
                            "name": "2026-12-28_budget.csv",
                            "size": 12000,
                            "modified_at": "2026-12-28T12:00:00Z",
                            "sha1": "bbb222",
                        },
                    ]
                }
            )
            return
        if self.path.startswith("/gw/github/user/repos"):
            self._json([{"full_name": "elf/sleigh-engine"}])
            return
        if self.path.startswith("/gw/github/repos/elf/sleigh-engine/issues"):
            self._json(
                [
                    {
                        "number": 7,
                        "title": "Rotate exposed Box API key",
                        "labels": [{"name": "security"}],
                        "created_at": "2026-10-01T00:00:00Z",
                        "comments": 0,
                        "assignees": [],
                    }
                ]
            )
            return
        self._json({"error": "not found"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self):
        self._record()
        length = int(self.headers.get("Content-Length", "0") or "0")
        _ = self.rfile.read(length) if length > 0 else b""
        if self.path in ("/gw/box/upload/files/content", "/gw/box/api/2.0/files/content"):
            if self.__class__.fail_upload:
                self._json({"error": "upload host not routed"}, status=HTTPStatus.NOT_FOUND)
                return
            self._json({"entries": [{"id": "777", "name": "report.md"}]}, status=HTTPStatus.CREATED)
            return
        if self.path == "/gw/box/2.0/folders":
            if self.__class__.folder_conflict:
                self._json(
                    {"context_info": {"conflicts": [{"id": "999", "name": "YuleKnit_Nice_Archive"}]}},
                    status=HTTPStatus.CONFLICT,
                )
                return
            self._json({"id": "888", "name": "YuleKnit_Nice_Archive"}, status=HTTPStatus.CREATED)
            return
        if self.path == "/gw/box/2.0/comments":
            self._json({"id": "333", "message": "ok"}, status=HTTPStatus.CREATED)
            return
        self._json({"error": "not found"}, status=HTTPStatus.NOT_FOUND)


def _req(url: str, method: str = "GET", payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if data else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=5) as resp:
        raw = resp.read().decode("utf-8")
        ctype = resp.headers.get("Content-Type", "")
        return resp.status, (json.loads(raw) if "application/json" in ctype else raw)


class TestYuleKnitOps(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.old_state_dir = os.environ.get("YULEKNIT_STATE_DIR")
        self.old_quiet = os.environ.get("YULEKNIT_QUIET")
        self.old_gw_url = connectors.SPRITE_GATEWAY_LIST_URL
        os.environ["YULEKNIT_STATE_DIR"] = self.tmp_dir.name
        os.environ["YULEKNIT_QUIET"] = "1"
        connectors.SPRITE_GATEWAY_LIST_URL = "http://127.0.0.1:1/unreachable"

    def tearDown(self):
        connectors.SPRITE_GATEWAY_LIST_URL = self.old_gw_url
        if self.old_state_dir is None:
            os.environ.pop("YULEKNIT_STATE_DIR", None)
        else:
            os.environ["YULEKNIT_STATE_DIR"] = self.old_state_dir
        if self.old_quiet is None:
            os.environ.pop("YULEKNIT_QUIET", None)
        else:
            os.environ["YULEKNIT_QUIET"] = self.old_quiet
        self.tmp_dir.cleanup()

    def test_box_auditor_flags_duplicates_secrets_chaos_and_empty(self):
        res = auditor.audit_box_entries(auditor.snowglobe_box_entries(), "Test Vault")
        self.assertEqual(res["total_files"], 7)
        self.assertEqual(res["secret_risk_count"], 1)
        self.assertEqual(res["nice_count"], 2)
        self.assertEqual(res["naughty_count"], 5)
        self.assertEqual(len(res["duplicate_groups"]), 1)
        verdicts = {f["name"]: f["verdict"] for f in res["findings"]}
        self.assertEqual(verdicts["prod_api_keys_backup.env"], "COAL")
        self.assertEqual(verdicts["2026-12-28_clean_ledger.csv"], "NICE")
        self.assertEqual(verdicts["Q4_Supplier_Prices_Copy (2).xlsx"], "NAUGHTY")

    def test_zero_key_scanner_detects_leaked_secret_env(self):
        clean = connectors.scan_vm_for_raw_secrets()
        # Only assert clean if host doesn't already carry one of the sensitive names
        if clean["raw_keys_found"] == 0:
            self.assertEqual(clean["verdict"], "NICE_LIST_CLEAN")
        os.environ["BOX_ACCESS_TOKEN"] = "fake_leaked_token"
        try:
            dirty = connectors.scan_vm_for_raw_secrets()
            self.assertEqual(dirty["verdict"], "NAUGHTY_KEYS_IN_ENV")
            self.assertIn("BOX_ACCESS_TOKEN", dirty["flagged_vars"])
        finally:
            os.environ.pop("BOX_ACCESS_TOKEN", None)

    def test_snowglobe_server_and_disk_persistence(self):
        # Simulate running locally outside a Fly.io Sprite (even when tests run inside a live Sprite VM)
        with mock.patch.object(connectors, "is_running_on_sprite", return_value=False), \
             mock.patch.object(connectors.shutil, "which", return_value=None):
            srv = server.create_server("127.0.0.1", 0)
            port = srv.server_address[1]
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            try:
                code, html = _req(f"http://127.0.0.1:{port}/")
                self.assertEqual(code, 200)
                self.assertIn("YuleKnit Ops", html)

                code, st = _req(f"http://127.0.0.1:{port}/api/status")
                self.assertEqual(code, 200)
                self.assertEqual(st["connectors_info"]["mode"], "SNOWGLOBE_DEMO")
                self.assertEqual(st["state"]["boot_count"], 1)

                code, box_res = _req(f"http://127.0.0.1:{port}/api/audit/box", "POST", {"folder_id": "0"})
                self.assertEqual(code, 200)
                self.assertEqual(box_res["audit"]["total_files"], 7)

                code, stamp_res = _req(
                    f"http://127.0.0.1:{port}/api/box/stamp-comment",
                    "POST",
                    {"file_id": "90103", "verdict": "COAL", "suggested_action": "Rotate keys"},
                )
                self.assertEqual(code, 200)
                self.assertTrue(stamp_res["ok"])

                code, md = _req(f"http://127.0.0.1:{port}/api/report.md")
                self.assertEqual(code, 200)
                self.assertIn("# YuleKnit Ops - Box Nice List Audit Report", md)
            finally:
                srv.shutdown()
                srv.server_close()

            # Simulate Sprite sleep & wake (new server process reading same persistent disk)
            srv2 = server.create_server("127.0.0.1", 0)
            port2 = srv2.server_address[1]
            t2 = threading.Thread(target=srv2.serve_forever, daemon=True)
            t2.start()
            try:
                code, health = _req(f"http://127.0.0.1:{port2}/api/health")
                self.assertEqual(code, 200)
                self.assertEqual(health["boot_count"], 2)
                self.assertEqual(health["audits_run"], 1)
            finally:
                srv2.shutdown()
                srv2.server_close()

    def test_live_sprites_gateway_zero_auth_headers_and_box_write_fallback(self):
        MockSpritesGatewayHandler.received_auth_headers = []
        MockSpritesGatewayHandler.calls = []
        MockSpritesGatewayHandler.fail_upload = True
        MockSpritesGatewayHandler.folder_conflict = True

        gw_srv = ThreadingHTTPServer(("127.0.0.1", 0), MockSpritesGatewayHandler)
        gw_port = gw_srv.server_address[1]
        gw_thread = threading.Thread(target=gw_srv.serve_forever, daemon=True)
        gw_thread.start()

        connectors.SPRITE_GATEWAY_LIST_URL = f"http://127.0.0.1:{gw_port}/v1/gateway/list"
        app_srv = server.create_server("127.0.0.1", 0)
        app_port = app_srv.server_address[1]
        app_thread = threading.Thread(target=app_srv.serve_forever, daemon=True)
        app_thread.start()

        with mock.patch.object(connectors.shutil, "which", return_value=None):
            try:
                code, st = _req(f"http://127.0.0.1:{app_port}/api/status")
                self.assertEqual(code, 200)
                self.assertEqual(st["connectors_info"]["mode"], "LIVE_SPRITE_GATEWAY")
                self.assertEqual(st["connectors_info"]["connectors"]["box"]["match"], "connected")
                self.assertEqual(st["connectors_info"]["connectors"]["github"]["match"], "connected")

                # Live Box audit
                code, box_res = _req(f"http://127.0.0.1:{app_port}/api/audit/box", "POST", {"folder_id": "0"})
                self.assertEqual(code, 200)
                self.assertEqual(box_res["audit"]["total_files"], 2)
                self.assertEqual(box_res["audit"]["secret_risk_count"], 1)

                # Live Box wrap-report -> upload returns 404 -> falls back to /2.0/folders (409 reused)
                code, wrap_res = _req(f"http://127.0.0.1:{app_port}/api/box/wrap-report", "POST", {"folder_id": "0"})
                self.assertEqual(code, 200)
                self.assertTrue(wrap_res["uploaded_live"])
                self.assertIn("reused existing", wrap_res["note"])

                # Live Box comment stamp
                code, cmt_res = _req(
                    f"http://127.0.0.1:{app_port}/api/box/stamp-comment",
                    "POST",
                    {"file_id": "501", "verdict": "COAL", "suggested_action": "Rotate keys"},
                )
                self.assertEqual(code, 200)
                self.assertTrue(cmt_res["stamped_live"])

                # Live GitHub audit
                code, gh_res = _req(f"http://127.0.0.1:{app_port}/api/audit/github", "POST", {})
                self.assertEqual(code, 200)
                self.assertEqual(gh_res["audit"]["total_issues"], 1)
                self.assertEqual(gh_res["audit"]["items"][0]["verdict"], "COAL")

                # CRITICAL PROOF: Zero Authorization headers were ever sent from the Sprite VM!
                self.assertEqual(MockSpritesGatewayHandler.received_auth_headers, [])
            finally:
                app_srv.shutdown()
                app_srv.server_close()
                gw_srv.shutdown()
                gw_srv.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
