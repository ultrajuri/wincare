"""Domain types for the application inventory."""

import csv
import hashlib
import io
from dataclasses import dataclass, field
from enum import StrEnum


class ScanSource(StrEnum):
    WINGET = "winget"
    REGISTRY = "registry"
    NONE = "unknown"


@dataclass(frozen=True)
class Observation:
    source: ScanSource
    package_id: str | None = None
    source_name: str | None = None


@dataclass
class InstalledApplication:
    display_name: str
    publisher: str | None = None
    installed_version: str | None = None
    installed_scope: str = "unknown"
    source: ScanSource = ScanSource.NONE
    package_id: str | None = None
    available_version: str | None = None
    uncertainty: str = "Unbekannt"
    observations: list[Observation] = field(default_factory=list)
    update_available: bool = False
    pinned: bool = False


ORIGIN_LABELS = {"winget": "WinGet", "msstore": "Microsoft Store", "unmanaged": "Nicht verwaltet"}


def origin(app: InstalledApplication) -> str:
    """Where updates come from: a WinGet source name (winget, msstore, …) or "unmanaged"."""
    for observation in app.observations:
        if observation.source == ScanSource.WINGET and observation.source_name:
            return observation.source_name.casefold()
    return "unmanaged"


def origin_label(app: InstalledApplication) -> str:
    value = origin(app)
    return ORIGIN_LABELS.get(value, value)


def app_uid(app: InstalledApplication) -> str:
    """Stable identity of one inventory row for UI selection and action requests."""
    raw = "\0".join((
        app.display_name, app.installed_version or "", app.package_id or "", app.publisher or "",
    ))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def applications_to_csv(applications: list[InstalledApplication]) -> str:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow([
        "Name", "Hersteller", "Installierte Version", "Verfügbare Version",
        "Quelle", "Zuordnungsstatus", "Paket-ID", "Unsicherheit",
    ])
    for app in applications:
        writer.writerow([
            app.display_name,
            app.publisher or "",
            app.installed_version or "unbekannt",
            app.available_version or "unbekannt",
            origin_label(app),
            "WinGet-Zuordnung" if origin(app) != "unmanaged" else "keine WinGet-Zuordnung",
            app.package_id or "",
            app.uncertainty,
        ])
    return stream.getvalue()
