"""Local presentation gateway. Python standard library only; never serves the API key."""
import argparse
import json
import os
from pathlib import Path
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib import request, error

ROOT = Path(__file__).resolve().parents[1]
LOCK = threading.Lock()


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


UPSTREAM = request.build_opener(NoRedirect)


def load_key():
    key = os.environ.get("AGENT_API_KEY", "")
    secret_file = ROOT / "06-lab-complete/.env.railway.local"
    if not key and secret_file.exists():
        for line in secret_file.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("AGENT_API_KEY="):
                key = line.split("=", 1)[1].strip().strip("\"'")
    return key


def evidence():
    return {
        "loads": [json.loads((ROOT / f"reports/load_v2_c{n}.json").read_text(encoding="utf-8-sig")) for n in (1, 10, 50, 100)],
        "eval": json.loads((ROOT / "reports/eval_v2_fixed.json").read_text(encoding="utf-8-sig")),
    }


class DemoServer(ThreadingHTTPServer):
    daemon_threads = True


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass  # Do not log questions, headers or secrets.

    def send(self, status, body, mime="application/json; charset=utf-8"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def trusted(self):
        # Block DNS rebinding and cross-origin use of the authenticated gateway.
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def forward(self, path, question=None, authenticated=False):
        headers = {"Content-Type": "application/json"}
        if authenticated:
            headers["X-API-Key"] = self.server.api_key
        data = json.dumps({"question": question}).encode() if question is not None else None
        req = request.Request(self.server.target + path, data=data, headers=headers)
        started = time.perf_counter()
        try:
            try:
                response = UPSTREAM.open(req, timeout=12)
            except error.HTTPError as exc:
                response = exc
            with response:
                result = {"status": response.status, "body": json.loads(response.read(65536).decode("utf-8")), "retry_after": response.headers.get("Retry-After")}
        except (OSError, ValueError):
            result = {"status": 502, "body": {"detail": "Không kết nối được API Railway. Kiểm tra mạng và deployment."}, "retry_after": None}
        result["duration_ms"] = round((time.perf_counter() - started) * 1000, 1)
        result["path"] = path
        return result

    def do_GET(self):
        if not self.trusted():
            return self.send(403, {"detail": "Use the printed 127.0.0.1 URL"})
        routes = {"/": (ROOT / "demo/index.html", "text/html; charset=utf-8"), "/app.js": (ROOT / "demo/app.js", "text/javascript; charset=utf-8"), "/style.css": (ROOT / "demo/style.css", "text/css; charset=utf-8")}
        if self.path in routes:
            path, mime = routes[self.path]
            return self.send(200, path.read_bytes(), mime)
        if self.path == "/api/evidence":
            return self.send(200, evidence())
        if self.path == "/api/status":
            return self.send(200, {"target": self.server.target, "key_configured": bool(self.server.api_key), "checks": [self.forward("/health"), self.forward("/ready")]})
        if self.path.startswith("/screenshots/"):
            name = self.path.removeprefix("/screenshots/")
            if name in {"dashboard.png", "grafana-dashboard.png", "jaeger-slow-trace.png", "prometheus-alert-firing.png"}:
                return self.send(200, (ROOT / "screenshots" / name).read_bytes(), "image/png")
        return self.send(404, {"detail": "Not found"})

    def do_POST(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        if not self.trusted() or self.headers.get("Origin") != origin or self.headers.get("X-Demo-Request") != "1":
            return self.send(403, {"detail": "Same-origin browser request required"})
        if self.path not in ("/api/ask", "/api/unauthorized", "/api/burst"):
            return self.send(404, {"detail": "Not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 10000:
                raise ValueError()
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            question = body.get("question", "Hello")
            if not isinstance(question, str) or not 1 <= len(question.strip()) <= 2000:
                raise ValueError()
        except (ValueError, AttributeError):
            return self.send(400, {"detail": "Câu hỏi cần từ 1 đến 2000 ký tự."})
        authenticated = self.path != "/api/unauthorized"
        if authenticated and not self.server.api_key:
            return self.send(503, {"detail": "Chưa cấu hình AGENT_API_KEY ở server demo."})
        if not LOCK.acquire(blocking=False):
            return self.send(409, {"detail": "Một lượt demo đang chạy. Chờ hoàn tất rồi thử lại."})
        try:
            count = 12 if self.path == "/api/burst" else 1
            results = []
            for _ in range(count):
                results.append(self.forward("/ask", question.strip(), authenticated))
                if results[-1]["status"] >= 500 or results[-1]["status"] in (401, 402):
                    break
            return self.send(200, {"results": results})
        finally:
            LOCK.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    deployment = json.loads((ROOT / "reports/public-deployment-check.json").read_text(encoding="utf-8-sig"))
    server = DemoServer(("127.0.0.1", args.port), Handler)
    server.target = deployment["url"].rstrip("/")
    server.api_key = load_key()
    print(f"Demo: http://127.0.0.1:{args.port}", flush=True)
    print("API key configured:", bool(server.api_key), "| Ctrl+C to stop", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
