"""Read-only WinGet diagnostics. No arbitrary shell execution."""
import os
import shutil
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class CommandResult:
    exit_code: int
    output: str
    error: str


def check_winget() -> CommandResult:
    """Check availability without modifying installed applications."""
    if os.name != "nt":
        return CommandResult(1, "", "WinGet-Diagnose ist nur unter Windows verfügbar.")
    binary = shutil.which("winget")
    if not binary:
        return CommandResult(1, "", "winget wurde im PATH nicht gefunden.")
    try:
        result = subprocess.run(
            [binary, "--version"], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=20, check=False,
            shell=False,
        )
        return CommandResult(result.returncode, result.stdout.strip(), result.stderr.strip())
    except (OSError, subprocess.TimeoutExpired) as exc:
        return CommandResult(1, "", f"WinGet-Diagnose fehlgeschlagen: {exc}")
