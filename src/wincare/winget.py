"""Read-only WinGet diagnostics and inventory adapter."""
import os
import re
import shutil
import subprocess
from dataclasses import dataclass

from .domain import InstalledApplication, Observation, ScanSource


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


def parse_winget_list(output: str) -> list[InstalledApplication]:
    """Parse the localized-ish tabular winget list fallback.

    Header positions are detected instead of relying on fixed start columns.
    Source is only set when a real source cell is present.
    """
    lines = output.replace("\r\n", "\n").splitlines()
    header_index = -1
    column_names: list[str] = []
    for index, line in enumerate(lines):
        lower = line.lower()
        if "name" in lower and ("id" in lower or "package" in lower) and "version" in lower:
            header_index = index
            column_names = ["Name", "Id", "ID", "Version", "Available", "Verfügbar", "Source", "Quelle"]
            break
    if header_index < 0:
        return []

    header = lines[header_index]
    alias = {
        "name": "name", "id": "id", "ID": "id", "version": "version",
        "available": "available", "verfügbar": "available",
        "source": "source", "quelle": "source",
    }
    starts: list[tuple[str, int]] = []
    for name in column_names:
        match = re.search(re.escape(name), header, re.IGNORECASE)
        if match:
            canonical = alias[name.lower() if name.lower() != "id" else "id"]
            if canonical not in {existing for existing, _ in starts}:
                starts.append((canonical, match.start()))
    starts.sort(key=lambda item: item[1])
    if not starts:
        return []

    applications: list[InstalledApplication] = []
    for line in lines[header_index + 1:]:
        if not line.strip() or set(line.strip()) <= {"-", " ", "═", "="}:
            continue

        row: dict[str, str] = {}
        for position, (name, start) in enumerate(starts):
            end = starts[position + 1][1] if position + 1 < len(starts) else len(line)
            row[name] = line[start:end].strip()

        # When a localized/long name overruns the fixed header width, use
        # multi-space column separators as a fallback for the remaining cells.
        parts = [part.strip() for part in re.split(r"\s{2,}", line.strip()) if part.strip()]
        if len(parts) >= 3:
            fixed_name = row.get("name", "").strip()
            name_width = starts[1][1] - starts[0][1] if len(starts) > 1 else 50
            if len(fixed_name) >= name_width:
                row = {
                    "name": parts[0],
                    "id": parts[1] if len(parts) > 1 else "",
                    "version": parts[2] if len(parts) > 2 else "",
                    "source": parts[3] if len(parts) > 3 else "",
                }
        name = row.get("name", "").strip()
        if not name:
            continue
        source_text = row.get("source", "").strip()
        package_id = row.get("id", "").strip()
        version = row.get("version", "").strip()

        observations = [Observation(
            source=ScanSource.WINGET,
            package_id=package_id or None,
            source_name=source_text or None,
        )]
        applications.append(InstalledApplication(
            display_name=name,
            publisher=None,
            installed_version=version or None,
            source=ScanSource.WINGET if source_text else ScanSource.NONE,
            package_id=package_id or None,
            available_version=row.get("available") or None,
            observations=observations,
            uncertainty="Paketzuordnung unklar" if not source_text or not package_id else "Direkt erkannt",
        ))
    return applications


def list_winget(timeout: int = 30) -> tuple[CommandResult, list[InstalledApplication]]:
    """Read installed WinGet applications; never mutates the system."""
    if os.name != "nt":
        return CommandResult(1, "", "WinGet-Inventar ist nur unter Windows verfügbar."), []
    binary = shutil.which("winget")
    if not binary:
        return CommandResult(1, "", "winget wurde im PATH nicht gefunden."), []
    try:
        result = subprocess.run(
            [binary, "list", "--accept-source-agreements", "--disable-interactivity"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, check=False, shell=False,
        )
        output = result.stdout.strip()
        return (
            CommandResult(result.returncode, output, result.stderr.strip()),
            parse_winget_list(output),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return CommandResult(1, "", f"WinGet-Inventar fehlgeschlagen: {exc}"), []
