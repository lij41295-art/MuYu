"""Loopback integration tests. No model, external network or API key required."""
from http.client import HTTPConnection
import json
from threading import Thread
import unittest
from unittest.mock import patch

import app


class LocalServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = app.create_server(0)
        cls.addClassCleanup(cls.server.server_close)
        thread = Thread(target=cls.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join, 2)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path, payload=None, *, method="POST", headers=None, status=200):
        request_headers = {}
        if method == "POST":
            request_headers["X-MuYu"] = app.NONCE
            request_headers["Origin"] = "http://" + self.server.host
            if isinstance(payload, bytes):
                request_headers["Content-Type"] = "application/octet-stream"
            else:
                request_headers["Content-Type"] = "application/json"
                payload = json.dumps({} if payload is None else payload).encode()
        for name, value in (headers or {}).items():
            if value is None:
                request_headers.pop(name, None)
            else:
                request_headers[name] = value
        client = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            client.request(method, path, body=payload, headers=request_headers)
            response = client.getresponse()
            raw = response.read()
            self.assertEqual(response.status, status, path)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")
            self.assertEqual(response.headers.get_content_type(), "application/json")
            result = json.loads(raw)
            if status >= 400:
                self.assertTrue(result.get("error"))
            return result
        finally:
            client.close()

    def test_info_does_not_disclose_secrets(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        info = self.request("/info")
        self.assertEqual(info["version"], app.__version__)
        self.assertIsInstance(info["ffmpeg"], bool)
        self.assertIsInstance(info["whisper"], bool)
        self.assertTrue(info["model"])
        self.assertNotIn(app.NONCE, json.dumps(info))
        self.assertNotIn("key", info)

    def test_editor_initializes_session(self):
        client = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            client.request("GET", "/")
            response = client.getresponse()
            html = response.read().decode()
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get_content_type(), "text/html")
            self.assertIn(app.NONCE, html)
            self.assertNotIn("__SESSION__", html)
            self.assertIn("frame-ancestors 'none'", response.getheader("Content-Security-Policy"))
        finally:
            client.close()

    def test_parse_lint_repair_and_export(self):
        data = (
            "1\r\n00:00:00,000 --> 00:00:03,000\r\n第一句\r\n\r\n"
            "2\r\n00:00:02,000 --> 00:00:04,000\r\n第二句\r\n"
        ).encode("utf-8-sig")
        rows = self.request("/parse?ext=srt", data)["cues"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0], dict(id=1, start=0, end=3000, text="第一句", translation=""))
        issues = self.request("/lint", {"cues": rows})["issues"]
        self.assertEqual([(i["index"], i["code"]) for i in issues], [(1, "overlap")])
        rows = self.request("/fix", {"cues": rows})["cues"]
        self.assertEqual(rows[0]["end"], rows[1]["start"])
        self.assertEqual(self.request("/lint", {"cues": rows})["issues"], [])
        rows[0]["translation"] = "First line."
        vtt = self.request("/export", {"cues": rows, "format": "vtt", "mode": "bilingual"})["body"]
        self.assertTrue(vtt.startswith("WEBVTT\n\n00:00:00.000 --> 00:00:02.000"))
        result = self.request("/parse?ext=vtt", vtt.encode())["cues"]
        self.assertEqual([cue["text"] for cue in result], ["第一句\nFirst line.", "第二句"])

    def test_project_normalization_and_validation(self):
        original = dict(id=42, start=0, end=1000, text="你好", translation="Hi", extra="discard")
        payload = self.request("/project", {"cues": [original]})
        self.assertEqual(payload["cues"], [dict(id=1, start=0, end=1000, text="你好", translation="Hi")])
        for bad in (None, {}, ["bad"], [dict(original, start=True)], [dict(original, translation=4)]):
            with self.subTest(bad=bad):
                self.request("/project", {"cues": bad}, status=400)

    def test_invalid_input_produces_client_errors(self):
        self.request("/parse?ext=srt", b"not a subtitle", status=400)
        self.request("/parse?ext=png", b"not a subtitle", status=400)
        self.request("/export", {"cues": [], "format": "pdf", "mode": "original"}, status=400)
        self.request("/export", {"cues": [], "format": "txt", "mode": "unknown"}, status=400)
        self.request("/project", b"[}", status=400)
        self.request("/info", [], status=400)

    def test_ai_requires_explicit_boolean_consent_before_starting_job(self):
        params = {"cues": [dict(start=0, end=1000, text="本地")],
                  "task": "translate", "target": "en", "key": "dummy", "model": "dummy"}
        with patch.object(app, "launch") as launch:
            for extra in ({}, {"consent": False}, {"consent": 1}, {"consent": "true"}):
                with self.subTest(extra=extra):
                    error = self.request("/ai", {**params, **extra}, status=400)["error"]
                    self.assertIn("确认", error)
            launch.assert_not_called()

    def test_reject_wrong_host_origin_and_session(self):
        for headers in ({"Host": "other.invalid"}, {"Origin": "https://other.invalid"},
                        {"Origin": "null"}, {"X-MuYu": None}, {"X-MuYu": "expired"}):
            with self.subTest(headers=headers):
                # Auth is checked before reading a body. An empty request avoids
                # a Windows TCP reset from unread payload bytes on early return.
                self.request("/info", b"", headers=headers, status=403)
        self.request("/", method="GET", headers={"Host": "other.invalid"}, status=404)

    def test_serve_only_explicitly_public_assets(self):
        for path in ("/app.py", "/muyu/subtitles.py", "/tests/test_server.py", "/web/index.html", "/info"):
            with self.subTest(path=path):
                self.request(path, method="GET", status=404)

    def test_demo_subtitles_and_video_seeking(self):
        sample = self.request("/demo.json", method="GET")
        self.assertTrue(sample["cues"])
        self.assertEqual(self.request("/project", sample)["cues"], sample["cues"])
        client = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            client.request("GET", "/demo.mp4", headers={"Range": "bytes=4-7"})
            response = client.getresponse()
            self.assertEqual(response.status, 206)
            self.assertEqual(response.headers.get_content_type(), "video/mp4")
            self.assertRegex(response.getheader("Content-Range"), r"^bytes 4-7/\d+$")
            self.assertEqual(response.read(), b"ftyp")
        finally:
            client.close()


if __name__ == "__main__":
    unittest.main()
