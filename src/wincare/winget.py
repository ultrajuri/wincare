"""WinGet process adapter: read-only inventory plus explicitly confirmed actions."""
import contextlib
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

from .domain import InstalledApplication, Observation, ScanSource


@dataclass(frozen=True)
class CommandResult:
    exit_code: int
    output: str
    error: str


PACKAGE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$")
# Local identities reported by `winget list` for apps without catalog match,
# e.g. ARP\Machine\X64\{GUID} or MSIX\Vendor.App_1.0.0.0_x64__abc.
LOCAL_ID_PATTERN = re.compile(r"^(?:ARP|MSIX)\\[A-Za-z0-9 ._+\-{}()~&,\\]{1,250}$")
VERSION_PATTERN = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._+-]{0,63}$")
CATALOG_SOURCES = frozenset({"winget", "msstore"})
ACTIONS = frozenset({"upgrade", "uninstall"})
# APPINSTALLER_CLI_ERROR_NO_APPLICATIONS_FOUND (0x8A150014), unsigned and signed form.
NO_APPLICATIONS_FOUND = frozenset({0x8A150014, 0x8A150014 - 2**32})

_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_HEADER_ALIASES = {
    "name": "name", "nom": "name", "nombre": "name",
    "id": "id",
    "version": "version", "versión": "version",
    "available": "available", "verfügbar": "available", "disponible": "available",
    "source": "source", "quelle": "source", "origen": "source",
    "match": "match", "übereinstimmung": "match",
}


def _stop_process(process: subprocess.Popen) -> None:
    # Pipes stay open: the reader threads end on EOF, while closing a pipe that a
    # blocked reader (or an installer child that inherited it) holds can hang.
    if process.poll() is None:
        with contextlib.suppress(ProcessLookupError):
            process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


_PROGRESS_BYTES = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*(B|KB|MB|GB)\s*/\s*(\d+(?:[.,]\d+)?)\s*(B|KB|MB|GB)", re.IGNORECASE
)
_PROGRESS_PERCENT = re.compile(r"(\d{1,3})\s*%")
_UNITS = {"b": 1, "kb": 2**10, "mb": 2**20, "gb": 2**30}


def _size(number: str, unit: str) -> float:
    return float(number.replace(",", ".")) * _UNITS[unit.casefold()]


def parse_progress(output: str) -> tuple[int | None, str]:
    """Return (percent, last status line) from streamed WinGet output.

    WinGet redraws progress bars with carriage returns; only the latest segment
    counts. Lines without letters (spinners, bare bars) are not status text.
    """
    segments = [
        segment.strip() for segment in re.split(r"[\r\n]+", _ANSI.sub("", output))
        if segment.strip()
    ]
    percent = None
    if segments:
        latest = segments[-1]
        if match := _PROGRESS_BYTES.search(latest):
            total = _size(match.group(3), match.group(4))
            if total > 0:
                percent = min(100, int(_size(match.group(1), match.group(2)) * 100 / total))
        elif match := _PROGRESS_PERCENT.search(latest):
            percent = min(100, int(match.group(1)))
    detail = next(
        (
            segment for segment in reversed(segments)
            if re.search(r"[^\W\d_]{3}", segment)
            and not _PROGRESS_BYTES.search(segment) and not _PROGRESS_PERCENT.search(segment)
        ),
        "",
    )
    return percent, detail[:160]


def _drain(stream, sink: list[bytes], on_chunk=None) -> None:
    with contextlib.suppress(OSError, ValueError):
        while chunk := stream.read1(4096):
            sink.append(chunk)
            if on_chunk:
                on_chunk()


def _run_winget(
    args: Sequence[str],
    timeout: int = 30,
    cancel_event: threading.Event | None = None,
    on_output=None,
) -> CommandResult:
    """Run WinGet without shell parsing or a visible Windows console.

    `on_output(text)` receives the complete stdout read so far, for progress display.
    """
    binary = shutil.which("winget") if os.name == "nt" else None
    if not binary:
        return CommandResult(
            1, "", "WinGet wurde nicht gefunden. Installiere oder aktualisiere den "
            "„App-Installer“ aus dem Microsoft Store.",
        )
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
            shell=False, startupinfo=startupinfo, creationflags=creationflags,
        )
    except OSError as exc:
        return CommandResult(1, "", f"WinGet-Aufruf fehlgeschlagen: {exc}")

    stdout: list[bytes] = []
    stderr: list[bytes] = []

    def decoded(chunks: list[bytes]) -> str:
        return b"".join(chunks).decode("utf-8", errors="replace")

    def report() -> None:
        if on_output:
            with contextlib.suppress(Exception):
                on_output(decoded(stdout))

    readers = [
        threading.Thread(target=_drain, args=(process.stdout, stdout, report), daemon=True),
        threading.Thread(target=_drain, args=(process.stderr, stderr), daemon=True),
    ]
    for reader in readers:
        reader.start()
    deadline = time.monotonic() + timeout
    while process.poll() is None:
        if cancel_event and cancel_event.is_set():
            _stop_process(process)
            return CommandResult(-2, "", "WinGet-Prozess wurde abgebrochen.")
        if time.monotonic() >= deadline:
            _stop_process(process)
            return CommandResult(1, "", f"WinGet-Aufruf nach {timeout} Sekunden abgebrochen.")
        time.sleep(0.1)
    for reader in readers:
        reader.join(timeout=5)
    return CommandResult(process.returncode, decoded(stdout).strip(), decoded(stderr).strip())


def is_local_id(package_id: str | None) -> bool:
    return bool(package_id) and package_id.upper().startswith(("ARP\\", "MSIX\\"))


def validate_package_id(package_id: str, allow_local: bool = False) -> bool:
    """Accept exact catalog IDs; local ARP/MSIX IDs only where explicitly allowed.

    IDs truncated by the table output (ending in "…") are never actionable.
    """
    if not isinstance(package_id, str) or "…" in package_id:
        return False
    if PACKAGE_ID_PATTERN.fullmatch(package_id):
        return True
    return allow_local and bool(LOCAL_ID_PATTERN.fullmatch(package_id))


def check_winget(cancel_event: threading.Event | None = None) -> CommandResult:
    """Check availability without modifying installed applications."""
    if os.name != "nt":
        return CommandResult(1, "", "WinGet-Diagnose ist nur unter Windows verfügbar.")
    return _run_winget(["--version"], timeout=20, cancel_event=cancel_event)


def _char_cells(char: str) -> int:
    if unicodedata.combining(char):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def _header_columns(line: str) -> list[tuple[str, int]]:
    """Return (column, start cell) pairs if the line is a WinGet table header."""
    columns: list[tuple[str, int]] = []
    cell = 0
    previous_end = 0
    for match in re.finditer(r"\S+", line):
        cell += sum(_char_cells(char) for char in line[previous_end:match.start()])
        token = match.group(0).casefold()
        columns.append((_HEADER_ALIASES.get(token, f"extra:{token}"), cell))
        cell += sum(_char_cells(char) for char in match.group(0))
        previous_end = match.end()
    keys = {key for key, _ in columns}
    return columns if {"name", "id", "version"} <= keys else []


def _slice_cells(line: str, columns: list[tuple[str, int]]) -> dict[str, str]:
    """Cut a row at console-cell positions, so wide (CJK) characters stay aligned."""
    buffers: dict[str, list[str]] = {key: [] for key, _ in columns}
    current = -1
    position = 0
    for char in line:
        while current + 1 < len(columns) and position >= columns[current + 1][1]:
            current += 1
        if current >= 0:
            buffers[columns[current][0]].append(char)
        position += _char_cells(char)
    return {key: "".join(chars).strip() for key, chars in buffers.items()}


def _split_overflow(stripped: str, keys: list[str]) -> dict[str, str]:
    """Fallback when a long name pushes the following cells out of position."""
    parts = [part.strip() for part in re.split(r"\s{2,}", stripped) if part.strip()]
    if len(parts) == len(keys) - 1 and "available" in keys and "source" in keys:
        drop = "available" if parts[-1].casefold() in CATALOG_SOURCES else "source"
        keys = [key for key in keys if key != drop]
    return dict(zip(keys, parts, strict=False))


def parse_table(output: str) -> list[dict[str, str]]:
    """Parse the first table of localized WinGet CLI output.

    Header positions are detected per call instead of relying on fixed widths.
    Parsing stops at the first blank line after data rows, so footers and the
    secondary "explicit targeting" table of `winget upgrade` are ignored.
    """
    lines = _ANSI.sub("", output).splitlines()
    columns: list[tuple[str, int]] = []
    header_index = -1
    for index, line in enumerate(lines):
        columns = _header_columns(line)
        if columns:
            header_index = index
            break
    if header_index < 0:
        return []

    keys = [key for key, _ in columns]
    name_width = columns[1][1] - columns[0][1] if len(columns) > 1 else 50
    rows: list[dict[str, str]] = []
    for line in lines[header_index + 1:]:
        stripped = line.strip()
        if not stripped:
            if rows:
                break
            continue
        if set(stripped) <= {"-", " ", "═", "=", "─"}:
            continue
        row = _slice_cells(line, columns)
        if len(row.get("name", "")) >= name_width:
            row = _split_overflow(stripped, keys)
        if row.get("name"):
            rows.append(row)
    return rows


def parse_winget_list(output: str) -> list[InstalledApplication]:
    """Map `winget list` rows; Source is only set when a real source cell exists."""
    applications: list[InstalledApplication] = []
    for row in parse_table(output):
        source_text = row.get("source", "")
        package_id = row.get("id", "")
        applications.append(InstalledApplication(
            display_name=row["name"],
            installed_version=row.get("version") or None,
            source=ScanSource.WINGET if source_text else ScanSource.NONE,
            package_id=package_id or None,
            available_version=(row.get("available") or None) if source_text else None,
            observations=[Observation(
                source=ScanSource.WINGET,
                package_id=package_id or None,
                source_name=source_text or None,
            )],
            uncertainty=(
                "Paketzuordnung unklar" if not source_text or not package_id
                else "Direkt erkannt"
            ),
        ))
    return applications


def parse_winget_upgrades(output: str) -> list[InstalledApplication]:
    upgrades = []
    for row in parse_table(output):
        package_id = row.get("id", "")
        if not validate_package_id(package_id) or not row.get("available"):
            continue
        upgrades.append(InstalledApplication(
            display_name=row["name"],
            installed_version=row.get("version") or None,
            available_version=row["available"],
            source=ScanSource.WINGET if row.get("source") else ScanSource.NONE,
            package_id=package_id,
            uncertainty="Update von WinGet gemeldet",
            update_available=True,
            observations=[Observation(
                source=ScanSource.WINGET,
                package_id=package_id,
                source_name=row.get("source") or None,
            )],
        ))
    return upgrades


def list_winget(
    timeout: int = 120,
    cancel_event: threading.Event | None = None,
) -> tuple[CommandResult, list[InstalledApplication]]:
    """Read installed applications; never mutates the system."""
    if os.name != "nt":
        return CommandResult(1, "", "WinGet-Inventar ist nur unter Windows verfügbar."), []
    result = _run_winget(
        ["list", "--accept-source-agreements", "--disable-interactivity"],
        timeout,
        cancel_event,
    )
    return result, parse_winget_list(result.output) if result.exit_code == 0 else []


def list_upgrades(
    timeout: int = 120,
    cancel_event: threading.Event | None = None,
) -> tuple[CommandResult, list[InstalledApplication]]:
    """Read update candidates; WinGet itself excludes pinned packages."""
    if os.name != "nt":
        return CommandResult(1, "", "Update-Prüfung ist nur unter Windows verfügbar."), []
    result = _run_winget(
        ["upgrade", "--accept-source-agreements", "--disable-interactivity"],
        timeout,
        cancel_event,
    )
    if result.exit_code in NO_APPLICATIONS_FOUND:
        return CommandResult(0, result.output, ""), []
    return result, parse_winget_upgrades(result.output) if result.exit_code == 0 else []


def list_pins(
    timeout: int = 30,
    cancel_event: threading.Event | None = None,
) -> tuple[CommandResult, set[str]]:
    if os.name != "nt":
        return CommandResult(1, "", "WinGet-Pins sind nur unter Windows verfügbar."), set()
    result = _run_winget(["pin", "list", "--disable-interactivity"], timeout, cancel_event)
    if result.exit_code != 0:
        return result, set()
    return result, {
        row["id"].casefold() for row in parse_table(result.output)
        if validate_package_id(row.get("id", ""))
    }


def build_action_args(
    action: str,
    package_id: str,
    source: str | None = None,
    version: str | None = None,
) -> list[str]:
    """Build validated argument lists; raises ValueError for anything unsafe."""
    if action not in ACTIONS:
        raise ValueError("Unbekannte Aktion.")
    if not validate_package_id(package_id, allow_local=action == "uninstall"):
        raise ValueError("Ungültige WinGet-Paketkennung.")
    args = [action, "--id", package_id, "--exact"]
    if source and source.casefold() in CATALOG_SOURCES and not is_local_id(package_id):
        args += ["--source", source.casefold()]
    if action == "upgrade":
        args += ["--silent", "--accept-package-agreements"]
    elif version and VERSION_PATTERN.fullmatch(version):
        args += ["--version", version]
    return [*args, "--accept-source-agreements", "--disable-interactivity"]


def run_package_action(
    args: list[str],
    timeout: int = 1800,
    cancel_event: threading.Event | None = None,
    on_output=None,
) -> CommandResult:
    if os.name != "nt":
        return CommandResult(1, "", "Paketaktionen sind nur unter Windows verfügbar.")
    if not args or args[0] not in ACTIONS:
        return CommandResult(1, "", "Unbekannte Aktion.")
    return _run_winget(args, timeout, cancel_event, on_output)
