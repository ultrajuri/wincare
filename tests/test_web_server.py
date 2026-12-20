import json
import threading
import time
import urllib.error
import urllib.request
from unittest.mock import MagicMock

import pytest

from wincare.domain import InstalledApplication
from wincare.manager import WinCareManager
from wincare.web_server import create_server, watch_idle

# Talk to the loopback server directly, even if a system proxy is configured.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


@pytest.fixture
def running_server():
    manager = WinCareManager()
    server = create_server(manager)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server, manager, f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


def request(url, token=None, data=None, headers=None):
    all_headers = {"X-Wincare-Token": token} if token else {}
    all_headers.update(headers or {})
    body = json.dumps(data).encode() if data is not None else None
    return OPENER.open(urllib.request.Request(
        url, data=body, headers=all_headers, method="POST" if body is not None else "GET",
    ))


def status_of(url, **kwargs):
    try:
        with request(url, **kwargs) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def test_local_web_api_requires_token_and_serves_ui(running_server):
    server, manager, url = running_server

    with request(f"{url}/") as response:
        assert response.status == 200
        assert b"WinCare" in response.read()
        assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert status_of(f"{url}/favicon.ico") == 204
    assert status_of(f"{url}/../pyproject.toml") == 404
    assert status_of(f"{url}/..%5Cpyproject.toml") == 404
    assert status_of(f"{url}/wincare/web/app.js") == 404
    assert status_of(f"{url}/api/state") == 403
    assert status_of(f"{url}/api/scan", data={}) == 403
    assert status_of(
        f"{url}/api/state", token=server.wincare_token, headers={"Host": "evil.example"},
    ) == 403

    with request(f"{url}/api/state", token=server.wincare_token) as response:
        state = json.loads(response.read())
    assert state["applications"] == [] and state["conflicts"] == []

    manager.tasks["running"] = {"id": "running", "state": "running"}
    manager.cancel_events["running"] = threading.Event()
    assert status_of(
        f"{url}/api/cancel", token=server.wincare_token, data={"task_id": "running"},
    ) == 202
    assert manager.tasks["running"]["state"] == "cancelling"


def test_invalid_action_is_rejected_with_reason(running_server):
    server, _manager, url = running_server

    with pytest.raises(urllib.error.HTTPError) as error:
        request(
            f"{url}/api/action", token=server.wincare_token,
            data={"action": "uninstall", "uid": "unknown"},
        )

    assert error.value.code == 409
    assert "Bitte neu scannen" in json.loads(error.value.read())["error"]


def test_csv_export_is_a_download(running_server):
    server, manager, url = running_server
    manager.applications = [InstalledApplication(display_name="Anwendung, Übergroß")]

    with request(f"{url}/api/export", token=server.wincare_token) as response:
        body = response.read().decode("utf-8")
        assert response.headers["Content-Type"].startswith("text/csv")
        assert "attachment" in response.headers["Content-Disposition"]
    assert body.startswith("\ufeffName,")
    assert '"Anwendung, Übergroß"' in body


def test_idle_server_shuts_down_only_without_running_task():
    server = MagicMock()
    manager = MagicMock()
    server.last_activity = time.monotonic() - 10
    manager.has_running_task.side_effect = [True, False]

    watch_idle(server, manager, timeout=1, interval=0)

    server.shutdown.assert_called_once()
    assert manager.has_running_task.call_count == 2
