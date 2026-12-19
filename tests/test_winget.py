from unittest.mock import patch

from wincare.domain import ScanSource, applications_to_csv
from wincare.winget import (
    CommandResult,
    check_winget,
    list_winget,
    parse_winget_list,
    run_package_action,
)


class FakeProcess:
    def __init__(self, output):
        self.returncode = None
        self.output = output
        self.terminated = False
        self.stdout = None
        self.stderr = None

    def communicate(self, timeout=None):
        self.returncode = 0
        return self.output, ""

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
    with (
        patch("wincare.winget.os.name", "nt"),
        patch("wincare.winget.shutil.which", return_value="winget.exe"),
        patch("wincare.winget.subprocess.CREATE_NO_WINDOW", 0x08000000, create=True),
        patch("wincare.winget.subprocess.Popen", return_value=FakeProcess("ok")) as run,
    ):
        result = run_package_action("upgrade", "Example.App")

    assert result.exit_code == 0
    assert run.call_args.args[0] == [
        "winget.exe", "upgrade", "--id", "Example.App", "--exact",
        "--disable-interactivity", "--accept-source-agreements",
        "--accept-package-agreements", "--silent",
    ]
    assert run.call_args.kwargs["shell"] is False
    assert run.call_args.kwargs["creationflags"] == 0x08000000


def test_cancelled_process_is_terminated():
    process = FakeProcess("")

    class CancelEvent:
        checks = 0

        def is_set(self):
            self.checks += 1
            return self.checks > 1

    with patch("wincare.winget.os.name", "nt"), patch(
        "wincare.winget.shutil.which", return_value="winget.exe"
    ), patch("wincare.winget.subprocess.Popen", return_value=process):
        result = run_package_action("upgrade", "Example.App", cancel_event=CancelEvent())

    assert result.exit_code == -2
    assert process.terminated
