"""Gateway integration tests using a local fake upstream; no cloud quota used."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import unittest
from urllib import request, error

from server import DemoServer, Handler


class Upstream(BaseHTTPRequestHandler):
    calls = []
    redirects = False

    def log_message(self, *_):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"ready":true,"status":"ok"}')

    def do_POST(self):
        key = self.headers.get("X-API-Key")
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.calls.append((key, body))
        if self.redirects:
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:1/leak")
            self.end_headers()
            return
        self.send_response(200 if key == "test-secret-key" else 401)
        self.end_headers()
        self.wfile.write(json.dumps({"answer": "Mock answer"} if key else {"detail": "Missing key"}).encode())


class GatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
        cls.gateway = DemoServer(("127.0.0.1", 0), Handler)
        cls.gateway.target = f"http://127.0.0.1:{cls.upstream.server_port}"
        cls.gateway.api_key = "test-secret-key"
        cls.url = f"http://127.0.0.1:{cls.gateway.server_port}"
        for server in (cls.upstream, cls.gateway):
            threading.Thread(target=server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for server in (cls.gateway, cls.upstream):
            server.shutdown()
            server.server_close()

    def setUp(self):
        Upstream.calls = []
        Upstream.redirects = False

    def call(self, path, body=None, origin=True, host=None):
        headers = {"Content-Type": "application/json", "X-Demo-Request": "1"}
        if origin:
            headers["Origin"] = self.url
        if host:
            headers["Host"] = host
        req = request.Request(self.url + path, headers=headers, data=json.dumps(body).encode() if body is not None else None)
        try:
            response = request.urlopen(req, timeout=10)
        except error.HTTPError as exc:
            response = exc
        with response:
            return response.status, response.read()

    def test_authenticated_and_missing_key_forwarding(self):
        for route, expected_key, expected_status in [("ask", "test-secret-key", 200), ("unauthorized", None, 401)]:
            status, raw = self.call(f"/api/{route}", {"question": "Xin chào"})
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(raw)["results"][0]["status"], expected_status)
            self.assertEqual(Upstream.calls[-1], (expected_key, {"question": "Xin chào"}))
            self.assertNotIn(b"test-secret-key", raw)

    def test_cross_origin_and_rebinding_blocked_before_forwarding(self):
        self.assertEqual(self.call("/api/ask", {"question": "Hello"}, origin=False)[0], 403)
        self.assertEqual(self.call("/api/ask", {"question": "Hello"}, host="attacker.test")[0], 403)
        self.assertEqual(Upstream.calls, [])

    def test_invalid_question_and_unknown_routes(self):
        self.assertEqual(self.call("/api/ask", {"question": " "})[0], 400)
        self.assertEqual(self.call("/api/ask", {"question": "a" * 2001})[0], 400)
        self.assertEqual(self.call("/screenshots/../../.env")[0], 404)
        self.assertEqual(Upstream.calls, [])

    def test_burst_is_bounded_and_secret_not_in_assets(self):
        status, raw = self.call("/api/burst", {"question": "Hello"})
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(raw)["results"]), 12)
        self.assertEqual(len(Upstream.calls), 12)
        for path in ("/", "/app.js", "/style.css", "/api/status", "/api/evidence"):
            status, raw = self.call(path)
            self.assertEqual(status, 200)
            self.assertNotIn(b"test-secret-key", raw)

    def test_redirect_does_not_forward_key(self):
        Upstream.redirects = True
        _, raw = self.call("/api/ask", {"question": "Hello"})
        self.assertEqual(json.loads(raw)["results"][0]["status"], 502)


if __name__ == "__main__":
    unittest.main()
