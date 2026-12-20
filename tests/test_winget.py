import io
from unittest.mock import patch

import pytest

from wincare.domain import ScanSource, applications_to_csv
from wincare.winget import (
    CommandResult,
    build_action_args,
    check_winget,
    list_upgrades,
    list_winget,
    parse_progress,
    parse_winget_list,
    parse_winget_upgrades,
    run_package_action,
)


class FakeProcess:
    def __init__(self, output, running=False):
        self.returncode = None if running else 0
        self.terminated = False
        self.stdout = io.BytesIO(output.encode("utf-8"))
        self.stderr = io.BytesIO()

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated = True
        self.returncode = -15

    def kill(self):
        self.returncode = -9

    def wait(self, timeout=None):
        return self.returncode


def test_result_fields():
    assert CommandResult(0, "v1", "").output == "v1"


def test_missing_binary():
    with patch("wincare.winget.os.name", "nt"), patch("wincare.winget.shutil.which", return_value=None):
        assert check_winget().exit_code == 1


def test_version_call_is_read_only():
    with patch("wincare.winget.os.name", "nt"), patch(
        "wincare.winget.shutil.which", return_value="winget.exe"
    ), patch("wincare.winget.subprocess.Popen", return_value=FakeProcess("v1.0\n")) as run:
        assert check_winget().output == "v1.0"
        assert run.call_args.args[0] == ["winget.exe", "--version"]
        assert run.call_args.kwargs["shell"] is False


def test_parse_winget_list_preserves_unicode_and_empty_source():
    output = """Name                               Id                 Version       Source
---------------------------------  -----------------  ------------  -------
Übermäßige Anwendung 日本語        Vendor.Tool        1.2.3
Eine sehr lange Anwendung mit einem außergewöhnlich langen Anzeigenamen  Vendor.Other  9.0  winget
"""
    apps = parse_winget_list(output)
    assert len(apps) == 2
    assert apps[0].display_name.startswith("Übermäßige")
    assert apps[0].source == ScanSource.NONE
    assert apps[0].uncertainty == "Paketzuordnung unklar"
    assert apps[1].installed_version == "9.0"
    assert apps[1].source == ScanSource.WINGET


def test_parse_empty_winget_output():
    assert parse_winget_list("") == []


def test_list_call_uses_argument_list_and_no_mutating_command():
    with patch("wincare.winget.os.name", "nt"), patch(
        "wincare.winget.shutil.which", return_value="winget.exe"
    ), patch(
        "wincare.winget.subprocess.Popen",
        return_value=FakeProcess("Name Id Version Source\n"),
    ) as run:
        result, apps = list_winget()
        assert result.exit_code == 0
        assert apps == []
        args = run.call_args.args[0]
        assert args == ["winget.exe", "list", "--accept-source-agreements", "--disable-interactivity"]
        assert run.call_args.kwargs["shell"] is False


def test_csv_escapes_unicode_and_commas():
    apps = parse_winget_list(
        """Name                         Id               Version       Source
---------------------------  ---------------  ------------  -------
"Anwendung, Übergroß"        Vendor.Tool      1.0
"""
    )
    csv_text = applications_to_csv(apps)
    assert '"Anwendung, Übergroß"' in csv_text
    assert "unbekannt" in csv_text
    assert "keine WinGet-Zuordnung" in csv_text


def test_empty_source_is_not_classified_as_outdated():
    apps = parse_winget_list(
        """Name                         Id               Version       Source
---------------------------  ---------------  ------------  -------
Unbekannte Anwendung         Vendor.Tool
"""
    )
    assert apps[0].source == ScanSource.NONE
    assert apps[0].available_version is None
    assert apps[0].uncertainty == "Paketzuordnung unklar"


def test_parse_german_winget_header():
    output = """Name                        ID             Version       Quelle
--------------------------  -------------  ------------  -------
Beispiel-App                Hersteller.X   2.4.1         winget
"""
    apps = parse_winget_list(output)
    assert len(apps) == 1
    assert apps[0].display_name == "Beispiel-App"
    assert apps[0].package_id == "Hersteller.X"
    assert apps[0].source == ScanSource.WINGET


def test_mutating_command_uses_validated_args_without_console_window():
    args = build_action_args("upgrade", "Example.App", source="winget")
    with (
        patch("wincare.winget.os.name", "nt"),
        patch("wincare.winget.shutil.which", return_value="winget.exe"),
        patch("wincare.winget.subprocess.CREATE_NO_WINDOW", 0x08000000, create=True),
        patch("wincare.winget.subprocess.Popen", return_value=FakeProcess("ok")) as run,
    ):
        result = run_package_action(args)

    assert result.exit_code == 0
    assert run.call_args.args[0] == [
        "winget.exe", "upgrade", "--id", "Example.App", "--exact", "--source", "winget",
        "--silent", "--accept-package-agreements",
        "--accept-source-agreements", "--disable-interactivity",
    ]
    assert run.call_args.kwargs["shell"] is False
    assert run.call_args.kwargs["creationflags"] == 0x08000000


def test_uninstall_args_are_valid_for_winget_uninstall():
    args = build_action_args("uninstall", "ARP\\Machine\\X64\\{1234-AB}", version="1.2.0")

    assert "--accept-package-agreements" not in args
    assert "--source" not in args
    assert args[:4] == ["uninstall", "--id", "ARP\\Machine\\X64\\{1234-AB}", "--exact"]
    assert args[4:6] == ["--version", "1.2.0"]


def test_local_and_truncated_ids_are_restricted():
    with pytest.raises(ValueError):
        build_action_args("upgrade", "ARP\\Machine\\X64\\Tool")
    with pytest.raises(ValueError):
        build_action_args("uninstall", "ARP\\Machine\\X64\\Very long na…")
    with pytest.raises(ValueError):
        build_action_args("uninstall", "-–force")
    with pytest.raises(ValueError):
        build_action_args("pin", "Example.App")


def test_cancelled_process_is_terminated():
    process = FakeProcess("", running=True)

    class CancelEvent:
        checks = 0

        def is_set(self):
            self.checks += 1
            return self.checks > 1

    with patch("wincare.winget.os.name", "nt"), patch(
        "wincare.winget.shutil.which", return_value="winget.exe"
    ), patch("wincare.winget.subprocess.Popen", return_value=process):
        result = run_package_action(
            build_action_args("upgrade", "Example.App"), cancel_event=CancelEvent(),
        )

    assert result.exit_code == -2
    assert process.terminated


def test_parse_german_upgrade_table_ignores_footer_and_explicit_table():
    output = """   - \r   \\ \rName              ID              Version   Verfügbar   Quelle
---------------------------------------------------------------------
Beispiel Editor   Example.Editor  1.0.0     1.2.0       winget
Store App         9NBLGGH4NNS1    2.0       2.1         msstore
2 Aktualisierungen verfügbar.

Die folgenden Pakete haben ein Upgrade, erfordern jedoch explizites Targeting:
Name              ID              Version   Verfügbar   Quelle
---------------------------------------------------------------------
Pinned App        Pinned.App      1.0       2.0         winget
"""
    upgrades = parse_winget_upgrades(output)

    assert [app.package_id for app in upgrades] == ["Example.Editor", "9NBLGGH4NNS1"]
    assert upgrades[0].available_version == "1.2.0"
    assert upgrades[1].observations[0].source_name == "msstore"


def test_no_upgrades_exit_code_is_not_an_error():
    with patch("wincare.winget.os.name", "nt"), patch(
        "wincare.winget._run_winget",
        return_value=CommandResult(0x8A150014, "Kein installiertes Paket gefunden.", ""),
    ):
        result, upgrades = list_upgrades()

    assert result.exit_code == 0
    assert upgrades == []


def test_progress_uses_latest_redrawn_segment_and_last_status_line():
    output = (
        "Gefunden Beispiel [Example.App] Version 2.0\n"
        "Download läuft https://example.invalid/setup.exe\n"
        "  ██▒▒▒▒  1.00 MB / 4.00 MB\r  ██████▒▒  3.00 MB / 4.00 MB"
    )
    assert parse_progress(output) == (75, "Download läuft https://example.invalid/setup.exe")
    assert parse_progress("Paket wird installiert …\r  -  \r 42%") == (42, "Paket wird installiert …")
    assert parse_progress("Erfolgreich deinstalliert\n") == (None, "Erfolgreich deinstalliert")


def test_streamed_output_is_reported_while_running():
    seen = []
    with patch("wincare.winget.os.name", "nt"), patch(
        "wincare.winget.shutil.which", return_value="winget.exe"
    ), patch("wincare.winget.subprocess.Popen", return_value=FakeProcess("Starte …\n")):
        result = run_package_action(
            build_action_args("uninstall", "Example.App"), on_output=seen.append,
        )

    assert result.output == "Starte …"
    assert seen == ["Starte …\n"]
