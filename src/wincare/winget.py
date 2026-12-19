"""Read-only WinGet diagnostics and inventory adapter."""
import os
import re
import shutil
import subprocess
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass

from .domain import InstalledApplication, Observation, ScanSource


@dataclass(frozen=True)
class CommandResult:
    exit_code: int
    output: str
    error: str


PACKAGE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$")


def _stop_process(process: subprocess.Popen) -> None:
    if process.poll() is None:
        try:
            process.terminate()
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
    for stream in (process.stdout, process.stderr):
        if stream:
            stream.close()


def _run_winget(
    args: Sequence[str],
    timeout: int = 30,
    cancel_event: threading.Event | None = None,
) -> CommandResult:
    """Run WinGet without shell parsing or a visible Windows console."""
    binary = shutil.which("winget") if os.name == "nt" else None
    if not binary:
        return CommandResult(1, "", "WinGet wurde nicht gefunden.")
    if cancel_event and cancel_event.is_set():
        return CommandResult(-2, "", "Abbruch angefordert.")
    startupinfo = None
    creationflags = 0
    if os.name == "nt" and hasattr(subprocess, "STARTUPINFO"):
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_HIDE
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        process = subprocess.Popen(
            [binary, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", shell=False,
            startupinfo=startupinfo, creationflags=creationflags,
        )
        deadline = time.monotonic() + timeout
        while True:
            if cancel_event and cancel_event.is_set():
                _stop_process(process)
                return CommandResult(-2, "", "WinGet-Prozess wurde abgebrochen.")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                _stop_process(process)
                return CommandResult(
                    1, "", f"WinGet-Aufruf nach {timeout} Sekunden abgebrochen."
                )
            try:
                output, error = process.communicate(timeout=min(0.2, remaining))
                return CommandResult(process.returncode, output.strip(), error.strip())
            except subprocess.TimeoutExpired:
                continue
    except OSError as exc:
        return CommandResult(1, "", f"WinGet-Aufruf fehlgeschlagen: {exc}")


def validate_package_id(package_id: str) -> bool:
    return bool(PACKAGE_ID_PATTERN.fullmatch(package_id))


def check_winget(cancel_event: threading.Event | None = None) -> CommandResult:
    """Check availability without modifying installed applications."""
    if os.name != "nt":
        return CommandResult(1, "", "WinGet-Diagnose ist nur unter Windows verfügbar.")
    return _run_winget(["--version"], timeout=20, cancel_event=cancel_event)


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


def list_winget(
    timeout: int = 30,
    cancel_event: threading.Event | None = None,
) -> tuple[CommandResult, list[InstalledApplication]]:
    """Read installed WinGet applications; never mutates the system."""
    if os.name != "nt":
        return CommandResult(1, "", "WinGet-Inventar ist nur unter Windows verfügbar."), []
    result = _run_winget(
        ["list", "--accept-source-agreements", "--disable-interactivity"],
        timeout,
        cancel_event,
    )
    return result, parse_winget_list(result.output) if result.exit_code == 0 else []


def parse_winget_upgrades(output: str) -> list[InstalledApplication]:
    lines = output.replace("\r\n", "\n").splitlines()
    header_index = next(
        (
            i for i, line in enumerate(lines)
            if "name" in line.lower() and "id" in line.lower()
            and "version" in line.lower() and "available" in line.lower()
        ),
        -1,
    )
    if header_index < 0:
        return []

    header = lines[header_index]
    columns = []
    for label, canonical in (
        ("Name", "name"), ("Id", "id"), ("Version", "version"),
        ("Available", "available"), ("Source", "source"),
    ):
        match = re.search(re.escape(label), header, re.IGNORECASE)
        if match:
            columns.append((canonical, match.start()))
    columns.sort(key=lambda col: col[1])

    upgrades = []
    for line in lines[header_index + 1:]:
        if not line.strip() or set(line.strip()) <= {"-", " ", "═", "="}:
            continue
        cells = {}
        for i, (name, start) in enumerate(columns):
            end = columns[i + 1][1] if i + 1 < len(columns) else len(line)
            cells[name] = line[start:end].strip()
        parts = [part.strip() for part in re.split(r"\s{2,}", line.strip()) if part.strip()]
        if len(parts) >= 4 and len(cells.get("name", "")) >= (
            columns[1][1] - columns[0][1]
        ):
            cells = dict(zip(("name", "id", "version", "available", "source"), parts))
        if not cells.get("id") or not validate_package_id(cells["id"]):
            continue
        upgrades.append(InstalledApplication(
            display_name=cells.get("name", "Unbekannt"),
            installed_version=cells.get("version") or None,
            available_version=cells.get("available") or None,
            source=ScanSource.WINGET if cells.get("source") else ScanSource.NONE,
            package_id=cells["id"],
            uncertainty="Update von WinGet gemeldet",
            observations=[Observation(
                source=ScanSource.WINGET,
                package_id=cells["id"],
                source_name=cells.get("source") or None,
            )],
        ))
    return upgrades


def list_upgrades(
    timeout: int = 60,
    cancel_event: threading.Event | None = None,
) -> tuple[CommandResult, list[InstalledApplication]]:
    if os.name != "nt":
        return CommandResult(1, "", "Update-Prüfung ist nur unter Windows verfügbar."), []
    result = _run_winget(
        ["upgrade", "--accept-source-agreements", "--disable-interactivity"],
        timeout,
        cancel_event,
    )
    return result, parse_winget_upgrades(result.output) if result.exit_code == 0 else []


def parse_winget_search(output: str) -> list[dict[str, str]]:
    lines = output.replace("\r\n", "\n").splitlines()
    header_index = next(
        (
            index for index, line in enumerate(lines)
            if "name" in line.lower() and "id" in line.lower() and "version" in line.lower()
        ),
        -1,
    )
    if header_index < 0:
        return []
    header = lines[header_index]
    labels = (("Name", "name"), ("Id", "id"), ("Version", "version"), ("Match", "match"), ("Source", "source"))
    columns = []
    for label, key in labels:
        match = re.search(rf"\b{re.escape(label)}\b", header, re.IGNORECASE)
        if match:
            columns.append((key, match.start()))
    columns.sort(key=lambda col: col[1])
    results = []
    for line in lines[header_index + 1:]:
        if not line.strip() or set(line.strip()) <= {"-", " ", "═", "="}:
            continue
        cells = {}
        for index, (key, start) in enumerate(columns):
            end = columns[index + 1][1] if index + 1 < len(columns) else len(line)
            cells[key] = line[start:end].strip()
        if not validate_package_id(cells.get("id", "")):
            continue
        results.append({
            "name": cells.get("name", "Unbekannt"),
            "package_id": cells["id"],
            "version": cells.get("version", ""),
            "match": cells.get("match", "Unbekannt"),
            "source": cells.get("source", ""),
        })
    return results


def search_packages(
    query: str,
    timeout: int = 45,
    cancel_event: threading.Event | None = None,
) -> tuple[CommandResult, list[dict[str, str]]]:
    if os.name != "nt":
        return CommandResult(1, "", "WinGet-Katalogsuche ist nur unter Windows verfügbar."), []
    query = query.strip()
    if not query or len(query) > 160:
        return CommandResult(1, "", "Suchtext muss 1 bis 160 Zeichen lang sein."), []
    result = _run_winget(
        [
            "search", "--query", query, "--source", "winget",
            "--accept-source-agreements", "--disable-interactivity",
        ],
        timeout,
        cancel_event,
    )
    return result, parse_winget_search(result.output) if result.exit_code == 0 else []


def list_pins(
    timeout: int = 30,
    cancel_event: threading.Event | None = None,
) -> tuple[CommandResult, set[str]]:
    if os.name != "nt":
        return CommandResult(1, "", "WinGet-Pins sind nur unter Windows verfügbar."), set()
    result = _run_winget(
        ["pin", "list", "--disable-interactivity"], timeout, cancel_event
    )
    if result.exit_code != 0:
        return result, set()
    package_ids = set()
    for line in result.output.splitlines():
        match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]{0,255})\s{2,}", line)
        if match and match.group(1).casefold() not in {"id", "package"}:
            package_ids.add(match.group(1).casefold())
    return result, package_ids


def run_package_action(
    action: str,
    package_id: str,
    timeout: int = 1800,
    cancel_event: threading.Event | None = None,
) -> CommandResult:
    if os.name != "nt":
        return CommandResult(1, "", "Paketaktionen sind nur unter Windows verfügbar.")
    if not validate_package_id(package_id):
        return CommandResult(1, "", "Ungültige WinGet-Paketkennung.")
    common = [
        "--id", package_id, "--exact", "--disable-interactivity",
        "--accept-source-agreements", "--accept-package-agreements",
    ]
    if action == "upgrade":
        args = ["upgrade", *common, "--silent"]
    elif action == "uninstall":
        args = ["uninstall", *common]
    elif action == "pin":
        args = ["pin", "add", "--id", package_id, "--exact"]
    elif action == "unpin":
        args = ["pin", "remove", "--id", package_id, "--exact"]
    else:
        return CommandResult(1, "", "Unbekannte Aktion.")
    return _run_winget(args, timeout, cancel_event)
