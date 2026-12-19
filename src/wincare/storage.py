"""Local read-only inventory snapshots."""

import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from .domain import InstalledApplication


def app_data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    if base:
        return Path(base) / "WinCare"
    return Path.home() / ".wincare"


def database_path() -> Path:
    directory = app_data_dir()
    directory.mkdir(parents=True, exist_ok=True)
    return directory / "wincare.db"


def save_snapshot(applications: list[InstalledApplication]) -> str:
    path = database_path()
    connection = sqlite3.connect(path)
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS inventory_snapshots "
            "(id INTEGER PRIMARY KEY, captured_at TEXT NOT NULL, data TEXT NOT NULL)"
        )
        payload = []
        for app in applications:
            payload.append({
                "display_name": app.display_name,
                "publisher": app.publisher,
                "installed_version": app.installed_version,
                "installed_scope": app.installed_scope,
                "source": app.source.value,
                "package_id": app.package_id,
                "available_version": app.available_version,
                "uncertainty": app.uncertainty,
                "observations": [
                    {"source": item.source.value, "package_id": item.package_id,
                     "source_name": item.source_name}
                    for item in app.observations
                ],
            })
        captured = datetime.now(UTC).isoformat()
        connection.execute(
            "INSERT INTO inventory_snapshots(captured_at, data) VALUES (?, ?)",
            (captured, json.dumps(payload, ensure_ascii=False)),
        )
        connection.commit()
        return captured
    finally:
        connection.close()
