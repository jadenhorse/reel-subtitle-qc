import base64
import http.client
import json
import threading
import unittest
from unittest.mock import patch

from reelqc.core import QCError
from reelqc.web import LocalServer, MAX_BODY_BYTES, decode_upload, parse_body, run_upload


def b64(data):
    return base64.b64encode(data).decode("ascii")


def delivery():
    contract = {
        "schema": "reelqc-contract-1", "series_id": "web-test", "episodes": ["EP001"],
        "source_language": "en", "expected_revision": None,
        "languages": {"en": {}, "zh": {}}, "glossary": [],
    }
    payload = {
        "contract": b64(json.dumps(contract).encode()),
        "receipt": None,
        "tracks": [
            {"path": "EP001/en.srt", "data": b64(b"1\n00:00:00,000 --> 00:00:02,000\nHello\n")},
            {"path": "EP001/zh.srt", "data": b64("1\n00:00:00,000 --> 00:00:02,000\n你好\n".encode())},
        ],
    }
    return payload


class UploadTests(unittest.TestCase):
    def test_own_upload_checked(self):
        report = run_upload(delivery())
        self.assertEqual(report["status"], "CHECKED")
        self.assertEqual(report["summary"]["present_tracks"], 2)
        self.assertNotIn("Hello", json.dumps(report))

    def test_missing_track(self):
        payload = delivery()
        payload["tracks"].pop()
        report = run_upload(payload)
        self.assertEqual(report["status"], "HOLD")
        self.assertEqual(report["summary"]["present_tracks"], 1)

    def test_path_traversal_rejected(self):
        for path in ["../en.srt", "/EP001/en.srt", "EP001/../../en.srt", "EP001\\en.srt", "folder/EP001/en.srt", "EP001/en.srt\x00", "C:/en.srt"]:
            with self.subTest(path=path):
                payload = delivery()
                payload["tracks"][0]["path"] = path
                with self.assertRaises(QCError):
                    run_upload(payload)

    def test_duplicate_path_rejected(self):
        payload = delivery()
        payload["tracks"][1]["path"] = "EP001/EN.srt"
        with self.assertRaises(QCError):
            run_upload(payload)

    def test_contract_id_case_collision(self):
        payload = delivery()
        contract = json.loads(base64.b64decode(payload["contract"]))
        contract["episodes"].append("ep001")
        payload["contract"] = b64(json.dumps(contract).encode())
        with self.assertRaises(QCError):
            run_upload(payload)

    def test_folder_case_alias_rejected(self):
        payload = delivery()
        payload["tracks"][0]["path"] = "ep001/en.srt"
        with self.assertRaises(QCError):
            run_upload(payload)

    def test_unexpected_key_rejected(self):
        payload = delivery()
        payload["root"] = "/Users/private"
        with self.assertRaises(QCError):
            run_upload(payload)

    def test_invalid_base64_rejected(self):
        with self.assertRaises(QCError):
            decode_upload("!", 1024)

    def test_oversize_rejected(self):
        with self.assertRaises(QCError):
            decode_upload(b64(b"1234"), 3)

    def test_total_size_rejected(self):
        with patch("reelqc.web.MAX_TOTAL_BYTES", 1):
            with self.assertRaises(QCError):
                run_upload(delivery())

    def test_duplicate_json_key_rejected(self):
        with self.assertRaises(QCError):
            parse_body(b'{"contract": 1, "contract": 2}')


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.server = LocalServer(0)
        except PermissionError:
            raise unittest.SkipTest("Local loopback sockets are denied by this sandbox")
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def request(self, method, path, payload=None, headers=None, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        hdr = {"Host": self.server.host_header}
        if method == "POST":
            hdr.update({"Origin": self.server.origin, "X-ReelQC-Token": self.server.token,
                        "Content-Type": "application/json"})
            if body is None:
                body = json.dumps(payload).encode()
        if headers:
            hdr.update(headers)
        try:
            conn.request(method, path, body=body, headers=hdr)
            result = conn.getresponse()
            return result.status, dict(result.getheaders()), result.read()
        finally:
            conn.close()

    def test_home_page_csp_and_no_external(self):
        status, headers, raw = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(self.server.token, raw.decode())
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertNotIn("https://", raw.decode())
        self.assertIn("webkitdirectory", raw.decode())
        self.assertIn("下载合同模板", raw.decode())

    def test_english_and_chinese_route_language(self):
        for route, label in (("/", "Batch audit"), ("/intake", "Redelivery"), ("/semantic", "Semantic review"), ("/radar", "Story radar")):
            with self.subTest(route=route):
                status, headers, raw = self.request("GET", route+"?lang=en")
                self.assertEqual(status, 200)
                page=raw.decode()
                self.assertIn('lang="en"', page)
                self.assertIn(label, page)
                self.assertIn('href="/intake?lang=en"', page)
                self.assertIn('href="'+route+'?lang=zh"', page)
                self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
                self.assertNotIn("https://", page)
                import re
                self.assertEqual(set(re.findall(r"[\u3400-\u9fff]+",page)), {"中文"})
                status, _, raw = self.request("GET", route+"?lang=zh")
                self.assertEqual(status, 200)
                self.assertIn('lang="zh-CN"', raw.decode())
                self.assertIn('href="/intake?lang=zh"', raw.decode())

    def test_browser_locale_and_explicit_switch(self):
        status, _, raw = self.request("GET", "/", headers={"Accept-Language":"en-US,en;q=0.8"})
        self.assertEqual(status, 200)
        self.assertIn('lang="en"', raw.decode())
        status, _, raw = self.request("GET", "/?lang=zh", headers={"Accept-Language":"en-US"})
        self.assertEqual(status, 200)
        self.assertIn('lang="zh-CN"', raw.decode())

    def test_invalid_locale_is_rejected(self):
        for query in ("lang=fr", "lang=en&lang=zh", "untrusted=1"):
            status, _, _ = self.request("GET", "/?"+query)
            self.assertEqual(status, 400)

    def test_host_rebinding_blocked(self):
        status, _, _ = self.request("GET", "/", headers={"Host": "example.invalid"})
        self.assertEqual(status, 403)

    def test_bad_origin_blocked(self):
        status, _, _ = self.request("POST", "/demo", {}, headers={"Origin": "https://example.invalid"})
        self.assertEqual(status, 403)

    def test_bad_token_blocked(self):
        status, _, _ = self.request("POST", "/demo", {}, headers={"X-ReelQC-Token": "wrong"})
        self.assertEqual(status, 403)

    def test_demo_result(self):
        status, _, raw = self.request("POST", "/demo", {})
        data = json.loads(raw)
        self.assertEqual(status, 200)
        self.assertEqual(data["report"]["summary"]["expected_tracks"], 12)
        self.assertEqual(data["report"]["summary"]["present_tracks"], 11)
        self.assertEqual(data["report"]["status"], "HOLD")
        self.assertIn("SYNTHETIC", data["report"]["scope"])
        self.assertIn("<!doctype html>", data["html"])
        self.assertIn("severity,episode", data["csv"])

    def test_upload_result(self):
        status, _, raw = self.request("POST", "/audit", delivery())
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["report"]["status"], "CHECKED")

    def test_upload_bad_path(self):
        payload = delivery()
        payload["tracks"][0]["path"] = "../../outside.srt"
        status, _, raw = self.request("POST", "/audit", payload)
        self.assertEqual(status, 400)
        self.assertNotIn("../../outside", raw.decode())

    def test_intake_workbench_and_demo(self):
        code, _, raw = self.request("GET", "/intake")
        self.assertEqual(code, 200)
        self.assertIn("映射预览", raw.decode())
        self.assertIn(self.server.token, raw.decode())
        code, _, raw = self.request("POST", "/intake-demo", {})
        self.assertEqual(code, 200)
        d = json.loads(raw)
        p = d["payload"]
        code, _, raw = self.request("POST", "/intake-preview", p)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(raw)["status"], "HOLD")
        p["baseline"]["mapping"] = d["confirmed_mapping"]
        code, _, raw = self.request("POST", "/intake-preview", p)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(raw)["status"], "MAPPED")
        fingerprint = json.loads(raw)["fingerprint"]
        code, _, raw = self.request("POST", "/intake-compare", {**p, "fingerprint": fingerprint})
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(raw)["report"]["summary"]["blockers"], 1)

    def test_intake_bad_origin_blocked(self):
        code, _, _ = self.request("POST", "/intake-demo", {}, headers={"Origin": "https://example.invalid"})
        self.assertEqual(code, 403)

    def test_semantic_page_local_and_status(self):
        code, headers, raw = self.request("GET", "/semantic")
        self.assertEqual(code, 200)
        self.assertIn("AI 语义复核", raw.decode())
        self.assertIn("frame-ancestors 'none'",headers["Content-Security-Policy"])
        code, _, raw = self.request("POST", "/semantic-status", {})
        self.assertEqual(code, 200)
        self.assertIn("MiniLM",json.loads(raw)["model"])

    def test_semantic_route_csrf(self):
        code, _, _ = self.request("POST", "/semantic-demo", {"threshold":0.48,"limit":500},
                                  headers={"X-ReelQC-Token":"wrong"})
        self.assertEqual(code, 403)

    def test_semantic_route_no_remote_fallback(self):
        with patch.object(self.server, "get_semantic_engine", side_effect=QCError("Local model unavailable")):
            code, _, raw = self.request("POST", "/semantic-demo", {"threshold":0.48,"limit":500})
            self.assertEqual(code, 400)
            self.assertIn("Local model unavailable", raw.decode())

    def test_radar_page_and_synthetic_snapshot(self):
        code,_,raw=self.request("GET","/radar")
        self.assertEqual(code,200)
        self.assertIn("爆款选题雷达",raw.decode())
        code,_,raw=self.request("POST","/radar-market",{})
        self.assertEqual(code,200)
        self.assertEqual(json.loads(raw)["observations"],8)

    def test_radar_script_rule_endpoint(self):
        code,_,raw=self.request("POST","/radar-script",{"text":"Who is the real CEO?","kind":"text","use_model":False})
        self.assertEqual(code,200)
        self.assertEqual(json.loads(raw)["mode"],"untimed")

    def test_radar_wrong_origin(self):
        code,_,_=self.request("POST","/radar-market",{},headers={"Origin":"https://example.invalid"})
        self.assertEqual(code,403)

    def test_oversize_content_length(self):
        status, _, _ = self.request("POST", "/audit", headers={"Content-Length": str(MAX_BODY_BYTES+1)}, body=b"")
        self.assertEqual(status, 413)

    def test_bad_content_type(self):
        status, _, _ = self.request("POST", "/demo", {}, headers={"Content-Type": "text/plain"})
        self.assertEqual(status, 400)

    def test_unexpected_route(self):
        status, _, _ = self.request("GET", "/../../private")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
