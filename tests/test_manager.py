import threading
import time
from unittest.mock import patch

import pytest

from wincare.domain import InstalledApplication, ScanSource
from wincare.manager import WinCareManager, is_protected
from wincare.storage import read_package_mappings
from wincare.winget import CommandResult, parse_winget_upgrades, validate_package_id


def test_validate_package_ids_rejects_shell_metacharacters():
    assert validate_package_id("Publisher.App_1")
    assert not validate_package_id("Publisher.App;calc.exe")
    assert not validate_package_id("../App")


def test_parse_available_upgrade():
    output = """Name                 Id                Version       Available     Source
-------------------  ----------------  ------------  ------------  -------
Example Application  Example.App       1.0.0         2.0.0         winget
"""

    [app] = parse_winget_upgrades(output)

    assert app.display_name == "Example Application"
    assert app.package_id == "Example.App"
    assert app.installed_version == "1.0.0"
    assert app.available_version == "2.0.0"


def test_protected_application_uses_name_and_publisher():
    assert is_protected(InstalledApplication(display_name="Runtime", publisher="Microsoft Visual C++"))
    assert is_protected(InstalledApplication(display_name="Device Driver Utility"))
    assert not is_protected(InstalledApplication(display_name="Example Editor", publisher="Example Ltd"))


def test_uninstall_refuses_protected_package_before_any_action():
    manager = WinCareManager()
    manager.applications = [
        InstalledApplication(
            display_name="Windows Runtime", source=ScanSource.WINGET,
            package_id="Microsoft.Runtime",
        ),
        InstalledApplication(
            display_name="Example App", source=ScanSource.WINGET,
            package_id="Example.App",
        ),
    ]

    with (
        patch("wincare.manager.run_package_action") as run,
        pytest.raises(ValueError, match="geschützte"),
    ):
        manager._perform_actions({
            "action": "uninstall",
            "package_ids": ["Example.App", "Microsoft.Runtime"],
        })

    run.assert_not_called()


def test_rejects_unvalidated_selection_before_running_any_action():
    manager = WinCareManager()
    manager.applications = [
        InstalledApplication(display_name="Example", source=ScanSource.WINGET, package_id="Example.App")
    ]

    with (
        patch("wincare.manager.run_package_action") as run,
        pytest.raises(ValueError, match="Ungültige"),
    ):
        manager._perform_actions({
            "action": "uninstall",
            "package_ids": ["Example.App", "Example.App;evil"],
        })

    run.assert_not_called()


def test_action_result_is_recorded(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    manager = WinCareManager()
    manager.applications = [
        InstalledApplication(display_name="Example", source=ScanSource.WINGET, package_id="Example.App")
    ]
    success = CommandResult(0, "done", "")

    with patch("wincare.manager.run_package_action", return_value=success), \
         patch("wincare.manager.record_action") as record:
        result = manager._perform_actions({"action": "pin", "package_ids": ["Example.App"]})

    assert result[0]["success"]
    record.assert_called_once()


def test_scan_task_finishes_and_updates_state():
    manager = WinCareManager()
    manager.tasks["task"] = {"id": "task", "state": "running"}
    apps = [InstalledApplication(display_name="Example")]

    with patch("wincare.manager.scan_inventory", return_value=(CommandResult(0, "", ""), apps)), \
         patch("wincare.manager.save_snapshot", return_value="2026-01-01T00:00:00+00:00"):
        manager._run_task("task", "scan", {})

    state = manager.state()
    assert state["applications"][0]["name"] == "Example"
    assert state["last_scan"].startswith("2026")
    assert state["tasks"][0]["state"] == "complete"


def test_running_task_can_be_cancelled():
    manager = WinCareManager()
    started = threading.Event()

    def blocked_scan(cancel_event):
        started.set()
        assert cancel_event.wait(timeout=2)
        return CommandResult(-2, "", "Abbruch angefordert."), []

    with patch("wincare.manager.scan_inventory", side_effect=blocked_scan):
        task_id = manager.start_task("scan")
        assert started.wait(timeout=2)
        assert manager.cancel_task(task_id)
        deadline = time.monotonic() + 2
        while manager.tasks[task_id]["state"] not in {"cancelled", "failed"}:
            assert time.monotonic() < deadline
            time.sleep(0.01)

    assert manager.tasks[task_id]["state"] == "cancelled"
    assert not manager.cancel_task(task_id)


def test_manual_package_match_requires_search_candidate_and_persists(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    manager = WinCareManager()
    app = InstalledApplication(
        display_name="Example Utility", publisher="Example Ltd",
        installed_version="1.0", source=ScanSource.REGISTRY,
    )
    manager.applications = [app]
    manager.candidates = [{
        "name": "Example Utility", "package_id": "Example.Utility",
        "version": "1.0", "match": "Exact", "source": "winget",
    }]

    manager._confirm_mapping(
        "Example Utility", "Example Ltd", "1.0", "Example.Utility",
    )

    assert app.confirmed_match
    assert app.package_id == "Example.Utility"
    assert read_package_mappings()[
        ("example utility", "example ltd", "1.0")
    ] == "Example.Utility"
