from unittest.mock import patch
from wincare.winget import CommandResult, check_winget


def test_result_fields():
    assert CommandResult(0, "v1", "").output == "v1"


def test_missing_binary():
    with patch("wincare.winget.os.name", "nt"), patch("wincare.winget.shutil.which", return_value=None):
        assert check_winget().exit_code == 1


def test_version_call_is_read_only():
    class Fake:
        returncode = 0
        stdout = "v1.0\n"
        stderr = ""
    with patch("wincare.winget.os.name", "nt"), patch("wincare.winget.shutil.which", return_value="winget.exe"), patch("wincare.winget.subprocess.run", return_value=Fake()) as run:
        assert check_winget().output == "v1.0"
        assert run.call_args.args[0] == ["winget.exe", "--version"]
        assert run.call_args.kwargs["shell"] is False
