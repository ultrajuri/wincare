"""Loopback-only local web application for WinCare."""

import hmac
import ipaddress
import json
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .manager import WinCareManager


def _web_root() -> Path:
    bundle_root = getattr(__import__("sys"), "_MEIPASS", None)
    if bundle_root:
        return Path(bundle_root) / "wincare" / "web"
    return Path(__file__).parent / "web"


def create_server(manager: WinCareManager | None = None):
    manager = manager or WinCareManager()
    token = secrets.token_urlsafe(32)
    web_root = _web_root()

    class Handler(BaseHTTPRequestHandler):
        server_version = "WinCareLocal"

        def log_message(self, _format, *_args):
            return

        def _json(self, status: int, data: dict):
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _authorized(self, allow_beacon: bool = False) -> bool:
            supplied = self.headers.get("X-Wincare-Token", "")
            if allow_beacon and not supplied:
                supplied = urlparse(self.path).query.removeprefix("token=")
            if not hmac.compare_digest(token, supplied):
                self._json(403, {"error": "Zugriff verweigert."})
                return False
            origin = self.headers.get("Origin")
            if origin and origin != f"http://127.0.0.1:{self.server.server_port}":
                self._json(403, {"error": "Ungültiger Request-Origin."})
                return False
            return True

        def do_GET(self):
            try:
                remote = ipaddress.ip_address(self.client_address[0])
            except ValueError:
                self._json(403, {"error": "Nur lokaler Zugriff ist erlaubt."})
                return
            if not remote.is_loopback:
                self._json(403, {"error": "Nur lokaler Zugriff ist erlaubt."})
                return
            path = urlparse(self.path).path
            if path == "/api/state":
                if self._authorized():
                    self._json(200, manager.state())
                return
            if path == "/api/history":
                if self._authorized():
                    self._json(200, {"history": manager.history()})
                return
            if path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            asset = web_root / ("index.html" if path == "/" else path.lstrip("/"))
            if not asset.is_file() or web_root.resolve() not in asset.resolve().parents:
                self.send_error(404)
                return
            content_type = "text/html; charset=utf-8" if asset.suffix == ".html" else (
                "text/css; charset=utf-8" if asset.suffix == ".css" else
                "text/javascript; charset=utf-8"
            )
            data = asset.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            if not self._authorized(allow_beacon=True):
                return
            path = urlparse(self.path).path
            if path == "/api/shutdown":
                self._json(200, {"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            length = int(self.headers.get("Content-Length", "0"))
            if length > 65536:
                self._json(413, {"error": "Request ist zu groß."})
                return
            try:
                payload = json.loads(self.rfile.read(length) or b"{}")
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._json(400, {"error": "Ungültiges JSON."})
                return
            if path == "/api/cancel":
                task_id = payload.get("task_id") if isinstance(payload, dict) else None
                if not isinstance(task_id, str) or not manager.cancel_task(task_id):
                    self._json(409, {"error": "Keine abbrechbare Aufgabe gefunden."})
                    return
                self._json(202, {"ok": True})
                return
            if path == "/api/scan":
                kind = "scan"
            elif path == "/api/updates":
                kind = "updates"
            elif path == "/api/diagnostic":
                kind = "diagnostic"
            elif path == "/api/search":
                kind = "search"
            elif path == "/api/actions":
                kind = "actions"
            elif path == "/api/mapping":
                kind = "mapping"
            else:
                self._json(404, {"error": "Unbekannter Endpunkt."})
                return
            try:
                task_id = manager.start_task(kind, payload)
            except (RuntimeError, ValueError) as exc:
                self._json(409, {"error": str(exc)})
                return
            self._json(202, {"task_id": task_id})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.wincare_manager = manager
    server.wincare_token = token
    return server


def run_web_app():
    server = create_server()
    thread = threading.Thread(target=server.serve_forever, name="wincare-http", daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/?token={server.wincare_token}"
    if not webbrowser.open(url, new=1, autoraise=True):
        server.shutdown()
        raise RuntimeError("Der Standardbrowser konnte nicht geöffnet werden.")
    try:
        thread.join()
    except KeyboardInterrupt:
        server.shutdown()
    finally:
        server.server_close()


if __name__ == "__main__":
    run_web_app()
