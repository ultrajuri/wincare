"""Domain types for read-only application inventory."""

import csv
import io
from dataclasses import dataclass, field
from enum import Enum


class ScanSource(str, Enum):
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
    confirmed_match: bool = False
    match_confidence: str | None = None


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
            app.source.value,
            "WinGet-Zuordnung" if app.source == ScanSource.WINGET else (
                "manuell bestätigt" if app.confirmed_match else "keine WinGet-Zuordnung"
            ),
            app.package_id or "",
            app.uncertainty,
        ])
    return stream.getvalue()
