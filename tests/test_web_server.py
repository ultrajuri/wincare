import json
import threading
import urllib.error
import urllib.request

from wincare.manager import WinCareManager
from wincare.web_server import create_server


def test_local_web_api_requires_token_and_serves_ui():
    manager = WinCareManager()
    server = create_server(manager)
    try:
        url = f"http://127.0.0.1:{server.server_port}"
        server_thread = __import__("threading").Thread(target=server.serve_forever, daemon=True)
        server_thread.start()

        with urllib.request.urlopen(f"{url}/") as response:
            assert response.status == 200
            assert b"WinCare" in response.read()

        with urllib.request.urlopen(f"{url}/favicon.ico") as response:
            assert response.status == 204

        try:
            urllib.request.urlopen(f"{url}/api/state")
        except urllib.error.HTTPError as error:
            assert error.code == 403
        else:
            raise AssertionError("API should require the session token")

        request = urllib.request.Request(
            f"{url}/api/state",
            headers={"X-Wincare-Token": server.wincare_token},
        )
        with urllib.request.urlopen(request) as response:
            assert json.loads(response.read())["applications"] == []

        manager.tasks["running"] = {"id": "running", "state": "running"}
        manager.cancel_events["running"] = threading.Event()
        cancel_request = urllib.request.Request(
            f"{url}/api/cancel",
            data=json.dumps({"task_id": "running"}).encode(),
            headers={
                "X-Wincare-Token": server.wincare_token,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(cancel_request) as response:
            assert response.status == 202
        assert manager.tasks["running"]["state"] == "cancelling"
    finally:
        server.shutdown()
        server.server_close()
