import tkinter as tk
from unittest.mock import patch

from wincare.app import MainWindow, filter_applications
from wincare.domain import InstalledApplication, ScanSource
from wincare.winget import CommandResult


def test_filter_applications_by_query_and_provenance():
    applications = [
        InstalledApplication(
            display_name="Browser", publisher="Example", source=ScanSource.WINGET,
        ),
        InstalledApplication(
            display_name="Text Tool", publisher="Example", source=ScanSource.REGISTRY,
        ),
    ]

    assert [app.display_name for app in filter_applications(applications, "TEXT")] == [
        "Text Tool",
    ]
    assert [
        app.display_name
        for app in filter_applications(applications, source_filter="WinGet")
    ] == ["Browser"]
    assert [
        app.display_name
        for app in filter_applications(
            applications, source_filter="Keine WinGet-Zuordnung",
        )
    ] == ["Text Tool"]


def test_applications_view_displays_all_scanned_entries():
    root = tk.Tk()
    root.withdraw()
    window = MainWindow(root)
    window.applications = [
        InstalledApplication(display_name=f"Programm {index:03}")
        for index in range(115)
    ]

    with patch("wincare.app.save_snapshot", return_value="2026-01-01T00:00:00+00:00"):
        window._scan_finished(CommandResult(0, "", ""), window.applications)

    assert window.page == "Anwendungen"
    assert len(window.table.get_children()) == 115
    assert window.table.item("0", "values")[0] == "Programm 000"
    root.destroy()
