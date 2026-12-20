import threading
import time
from unittest.mock import patch

import pytest

from wincare.domain import InstalledApplication, Observation, ScanSource, app_uid
from wincare.manager import WinCareManager, is_protected
from wincare.storage import read_history
from wincare.winget import CommandResult, validate_package_id


def winget_app(name, package_id, version="1.0", source="winget", **extra):
    return InstalledApplication(
        display_name=name, package_id=package_id, installed_version=version,
        source=ScanSource.WINGET if source else ScanSource.NONE,
        observations=[Observation(ScanSource.WINGET, package_id, source)], **extra,
    )


def test_validate_package_ids_rejects_shell_metacharacters():
    assert validate_package_id("Publisher.App_1")
    assert not validate_package_id("Publisher.App;calc.exe")
    assert not validate_package_id("../App")
    assert not validate_package_id("ARP\\Machine\\X64\\Tool")
    assert validate_package_id("ARP\\Machine\\X64\\Tool", allow_local=True)


def test_protected_application_uses_name_and_publisher():
    assert is_protected(InstalledApplication(display_name="Runtime", publisher="Microsoft Visual C++"))
    assert is_protected(InstalledApplication(display_name="Device Driver Utility"))
    assert not is_protected(InstalledApplication(display_name="Example Editor", publisher="Example Ltd"))


def test_msix_frameworks_are_protected_and_not_reported_as_conflicts():
    manager = WinCareManager()
    manager._set_applications([
        winget_app("Microsoft.UI.Xaml.2.8", "Microsoft.UI.Xaml.2.8", version="8.2511.26001.0"),
        winget_app("Microsoft.UI.Xaml.2.8", "Microsoft.UI.Xaml.2.8", version="8.2501.31001.0"),
    ])

    state = manager.state()
    assert state["conflicts"] == []
    assert not any(app["can_uninstall"] for app in state["applications"])


def test_uninstall_of_protected_package_is_refused_before_any_action():
    manager = WinCareManager()
    runtime = winget_app("Windows App Runtime", "Microsoft.WindowsAppRuntime")
    manager.applications = [runtime]

    with patch("wincare.manager.run_package_action") as run, pytest.raises(
        ValueError, match="Geschützte"
    ):
        manager.start_task("action", {"action": "uninstall", "uid": app_uid(runtime)})

    run.assert_not_called()
    assert manager.tasks == {}


def test_update_requires_update_and_unpinned_catalog_package():
    manager = WinCareManager()
    current = winget_app("Editor", "Example.Editor")
    pinned = winget_app("Pinned", "Example.Pinned", update_available=True, pinned=True)
    local = winget_app(
        "Local", "ARP\\Machine\\X64\\Local", source=None, update_available=True,
    )
    manager.applications = [current, pinned, local]

    for app, message in ((current, "Kein Update"), (pinned, "angeheftet"), (local, "Keine eindeutige")):
        with pytest.raises(ValueError, match=message):
            manager._plan_action({"action": "upgrade", "uid": app_uid(app)})


def test_unknown_selection_and_action_are_rejected():
    manager = WinCareManager()
    app = winget_app("Editor", "Example.Editor")
    manager.applications = [app]

    with pytest.raises(ValueError, match="nicht mehr"):
        manager._plan_action({"action": "uninstall", "uid": "missing"})
    with pytest.raises(ValueError, match="Ungültige Aktion"):
        manager._plan_action({"action": "pin", "uid": app_uid(app)})


def test_uninstall_of_one_of_two_versions_targets_exact_version():
    manager = WinCareManager()
    old = winget_app("Python 3.11", "Python.Python.3", version="3.11.9")
    new = winget_app("Python 3.12", "Python.Python.3", version="3.12.4")
    manager.applications = [old, new]

    app, args = manager._plan_action({"action": "uninstall", "uid": app_uid(old)})

    assert app is old
    assert args[:7] == [
        "uninstall", "--id", "Python.Python.3", "--exact", "--source", "winget", "--version",
    ]
    assert args[7] == "3.11.9"


def test_action_is_recorded_and_followed_by_rescan():
    manager = WinCareManager()
    app = winget_app("Editor", "Example.Editor", update_available=True, available_version="2.0")
    manager.applications = [app]
    plan = manager._plan_action({"action": "upgrade", "uid": app_uid(app)})
    rescanned = [winget_app("Editor", "Example.Editor", version="2.0")]

    with patch("wincare.manager.run_package_action", return_value=CommandResult(0, "ok", "")), \
         patch("wincare.manager.scan_inventory", return_value=(CommandResult(0, "", ""), rescanned)):
        outcome = manager._execute(*plan, threading.Event())

    assert outcome["success"]
    assert manager.applications == rescanned
    [entry] = read_history()
    assert entry["state"] == "success"
    assert entry["command"].startswith("winget upgrade --id Example.Editor --exact")


def test_uninstall_reported_successful_but_still_installed_is_flagged():
    manager = WinCareManager()
    app = winget_app("Editor", "Example.Editor", version="1.0")
    manager.applications = [app]
    plan = manager._plan_action({"action": "uninstall", "uid": app_uid(app)})
    still_there = [winget_app("Editor", "Example.Editor", version="1.0")]

    with patch("wincare.manager.run_package_action", return_value=CommandResult(0, "ok", "")), \
         patch("wincare.manager.scan_inventory", return_value=(CommandResult(0, "", ""), still_there)):
        outcome = manager._execute(*plan, threading.Event())

    assert outcome["unverified"]
    assert "weiterhin installiert" in outcome["message"]
    assert read_history()[0]["state"] == "unverified"


def test_failed_action_reports_exit_code_and_last_output_line():
    manager = WinCareManager()
    app = winget_app("Editor", "Example.Editor")
    plan = (app, ["uninstall", "--id", "Example.Editor", "--exact"])
    failure = CommandResult(0x8A150056, "Starte Deinstallation …\nInstaller-Fehler 1603", "")

    with patch("wincare.manager.run_package_action", return_value=failure), \
         patch("wincare.manager.scan_inventory") as scan:
        outcome = manager._execute(*plan, threading.Event())

    assert not outcome["success"]
    assert "Installer-Fehler 1603" in outcome["message"]
    scan.assert_not_called()


def test_scan_task_finishes_and_updates_state():
    manager = WinCareManager()
    manager.tasks["task"] = {"id": "task", "state": "running"}
    apps = [
        winget_app("Tool 1.0", "Vendor.Tool", update_available=True, available_version="2.0"),
        winget_app("Tool 0.9", "ARP\\User\\X64\\Tool", version="0.9", source=None),
    ]

    with patch("wincare.manager.scan_inventory", return_value=(CommandResult(0, "", ""), apps)), \
         patch("wincare.manager.save_snapshot", return_value="2026-01-01T00:00:00+00:00"):
        manager._run_task("task", "scan", {})

    state = manager.state()
    assert [app["name"] for app in state["applications"]] == ["Tool 1.0", "Tool 0.9"]
    assert state["applications"][0]["can_update"]
    assert state["applications"][1]["can_uninstall"]
    assert state["conflicts"][0]["keep"] == state["applications"][0]["uid"]
    assert state["applications"][1]["conflict"] == state["conflicts"][0]["id"]
    assert state["last_scan"].startswith("2026")
    assert state["tasks"][0]["state"] == "complete"
    assert "1 Updates" in state["tasks"][0]["message"]


def test_running_task_can_be_cancelled():
    manager = WinCareManager()
    started = threading.Event()

    def blocked_scan(cancel_event, progress):
        progress("Installierte Apps werden gelesen", 1, 3)
        started.set()
        assert cancel_event.wait(timeout=2)
        return CommandResult(-2, "", "Abbruch angefordert."), []

    with patch("wincare.manager.scan_inventory", side_effect=blocked_scan):
        task_id = manager.start_task("scan")
        assert started.wait(timeout=2)
        assert manager.tasks[task_id]["progress"]["step"] == "Installierte Apps werden gelesen"
        assert manager.tasks[task_id]["progress"]["total"] == 3
        with pytest.raises(RuntimeError, match="läuft bereits: Scan"):
            manager.start_task("scan")
        assert manager.cancel_task(task_id)
        deadline = time.monotonic() + 2
        while manager.tasks[task_id]["state"] not in {"cancelled", "failed"}:
            assert time.monotonic() < deadline
            time.sleep(0.01)

    assert manager.tasks[task_id]["state"] == "cancelled"
    assert manager.tasks[task_id]["finished_at"]
    assert not manager.cancel_task(task_id)
