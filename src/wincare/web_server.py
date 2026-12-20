"""Loopback-only local web application for WinCare."""

import hmac
import ipaddress
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .manager import WinCareManager
from .storage import app_data_dir

IDLE_TIMEOUT_SECONDS = 120
# Fixed allowlist: URL paths are never turned into file system paths.
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
}
CSP = (
    "default-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


def _web_root() -> Path:
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        return Path(bundle_root) / "wincare" / "web"
    return Path(__file__).parent / "web"


def create_server(manager: WinCareManager | None = None):
    manager = manager or WinCareManager()
    token = secrets.token_urlsafe(32)
    web_root = _web_root().resolve()

    class Handler(BaseHTTPRequestHandler):
        server_version = "WinCareLocal"

        def log_message(self, _format, *_args):
            return

        def _send(self, status: int, body: bytes, content_type: str, extra: dict | None = None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            for name, value in (extra or {}).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, data: dict):
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self._send(status, body, "application/json; charset=utf-8")

        def _local_request(self) -> bool:
            try:
                remote = ipaddress.ip_address(self.client_address[0])
            except ValueError:
                remote = None
            host = self.headers.get("Host", "")
            if remote is None or not remote.is_loopback or host != (
                f"127.0.0.1:{self.server.server_port}"
            ):
                self._json(403, {"error": "Nur lokaler Zugriff ist erlaubt."})
                return False
            return True

        def _authorized(self) -> bool:
            supplied = self.headers.get("X-Wincare-Token", "")
            if not hmac.compare_digest(token, supplied):
                self._json(403, {"error": "Zugriff verweigert."})
                return False
            origin = self.headers.get("Origin")
            if origin and origin != f"http://127.0.0.1:{self.server.server_port}":
                self._json(403, {"error": "Ungültiger Request-Origin."})
                return False
            self.server.last_activity = time.monotonic()
            return True

        def do_GET(self):
            if not self._local_request():
                return
            path = urlparse(self.path).path
            if path.startswith("/api/"):
                if not self._authorized():
                    return
                if path == "/api/state":
                    self._json(200, manager.state())
                elif path == "/api/history":
                    self._json(200, {"history": manager.history()})
                elif path == "/api/export":
                    body = ("\ufeff" + manager.export_csv()).encode("utf-8")
                    self._send(200, body, "text/csv; charset=utf-8", {
                        "Content-Disposition": 'attachment; filename="wincare-inventar.csv"',
                    })
                else:
                    self._json(404, {"error": "Unbekannter Endpunkt."})
                return
            if path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            static = STATIC_FILES.get(path)
            if static is None:
                self.send_error(404)
                return
            filename, content_type = static
            self._send(200, (web_root / filename).read_bytes(), content_type, {
                "Content-Security-Policy": CSP,
                "X-Frame-Options": "DENY",
            })

        def do_POST(self):
            if not self._local_request() or not self._authorized():
                return
            path = urlparse(self.path).path
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = -1
            if length < 0 or length > 65536:
                self._json(413, {"error": "Ungültige Request-Größe."})
                return
            try:
                payload = json.loads(self.rfile.read(length) or b"{}")
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._json(400, {"error": "Ungültiges JSON."})
                return
            if not isinstance(payload, dict):
                self._json(400, {"error": "Ungültiges JSON."})
                return
            if path == "/api/cancel":
                task_id = payload.get("task_id")
                if not isinstance(task_id, str) or not manager.cancel_task(task_id):
                    self._json(409, {"error": "Keine abbrechbare Aufgabe gefunden."})
                    return
                self._json(202, {"ok": True})
                return
            kinds = {"/api/scan": "scan", "/api/action": "action"}
            if path not in kinds:
                self._json(404, {"error": "Unbekannter Endpunkt."})
                return
            try:
                task_id = manager.start_task(kinds[path], payload)
            except (RuntimeError, ValueError) as exc:
                self._json(409, {"error": str(exc)})
                return
            self._json(202, {"task_id": task_id})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.wincare_manager = manager
    server.wincare_token = token
    server.last_activity = time.monotonic()
    return server


def watch_idle(server, manager, timeout: float = IDLE_TIMEOUT_SECONDS, interval: float = 5.0):
    """Stop the server once the UI is gone (no heartbeat) and no task is running."""
    while True:
        time.sleep(interval)
        if manager.has_running_task():
            continue
        if time.monotonic() - server.last_activity > timeout:
            server.shutdown()
            return


def find_edge() -> str | None:
    if os.name != "nt":
        return None
    try:
        import winreg

        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(
                    root, r"Software\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"
                ) as key:
                    path = winreg.QueryValue(key, None)
            except OSError:
                continue
            if path and Path(path).is_file():
                return path
    except ImportError:
        pass
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        base = os.environ.get(variable)
        if not base:
            continue
        candidate = Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
        if candidate.is_file():
            return str(candidate)
    return None


def open_app_window(url: str) -> subprocess.Popen | None:
    """Open WinCare in its own window (Edge app mode); fall back to the default browser."""
    edge = None if os.environ.get("WINCARE_USE_BROWSER") else find_edge()
    if edge:
        try:
            return subprocess.Popen([
                edge, f"--app={url}", f"--user-data-dir={app_data_dir() / 'window'}",
                "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                "--window-size=1280,860",
            ], shell=False)
        except OSError:
            pass
    if not webbrowser.open(url, new=1, autoraise=True):
        raise RuntimeError("Weder Microsoft Edge noch ein Standardbrowser konnte geöffnet werden.")
    return None


def _close_with_window(server, manager, window: subprocess.Popen):
    started = time.monotonic()
    window.wait()
    # A quick exit means Edge handed the URL to an already running window.
    if time.monotonic() - started > 10 and not manager.has_running_task():
        server.shutdown()


def self_test() -> int:
    """Non-interactive smoke test for packaged builds: assets present, server can bind."""
    if any(not (_web_root() / name).is_file() for name, _type in STATIC_FILES.values()):
        return 2
    server = create_server()
    try:
        return 0 if server.server_port else 3
    finally:
        server.server_close()


def run_web_app():
    server = create_server()
    manager = server.wincare_manager
    thread = threading.Thread(target=server.serve_forever, name="wincare-http", daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/?token={server.wincare_token}"
    try:
        window = open_app_window(url)
    except RuntimeError:
        server.shutdown()
        server.server_close()
        raise
    threading.Thread(target=watch_idle, args=(server, manager), daemon=True).start()
    if window is not None:
        threading.Thread(
            target=_close_with_window, args=(server, manager, window), daemon=True,
        ).start()
    try:
        thread.join()
    except KeyboardInterrupt:
        server.shutdown()
    finally:
        server.server_close()


if __name__ == "__main__":
    run_web_app()
