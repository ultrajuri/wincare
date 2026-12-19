"""Local read-only inventory snapshots."""

import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from .domain import InstalledApplication, Observation, ScanSource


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
                "confirmed_match": app.confirmed_match,
                "match_confidence": app.match_confidence,
                "observations": [
                    {"source": observation.source.value, "package_id": observation.package_id,
                     "source_name": observation.source_name}
                    for observation in app.observations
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


def load_latest_snapshot() -> tuple[str | None, list[InstalledApplication]]:
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
    path = (Path(base) / "WinCare" if base else Path.home() / ".wincare") / "wincare.db"
    if not path.exists():
        return None, []
    connection = sqlite3.connect(path)
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS inventory_snapshots "
            "(id INTEGER PRIMARY KEY, captured_at TEXT NOT NULL, data TEXT NOT NULL)"
        )
        row = connection.execute(
            "SELECT captured_at, data FROM inventory_snapshots ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if row is None:
            return None, []
        captured_at, data = row
        applications = []
        for item in json.loads(data):
            applications.append(InstalledApplication(
                display_name=item["display_name"],
                publisher=item.get("publisher"),
                installed_version=item.get("installed_version"),
                installed_scope=item.get("installed_scope", "unknown"),
                source=ScanSource(item.get("source", ScanSource.NONE.value)),
                package_id=item.get("package_id"),
                available_version=item.get("available_version"),
                uncertainty=item.get("uncertainty", "Unbekannt"),
                observations=[
                    Observation(
                        source=ScanSource(observation["source"]),
                        package_id=observation.get("package_id"),
                        source_name=observation.get("source_name"),
                    )
                    for observation in item.get("observations", [])
                ],
                confirmed_match=item.get("confirmed_match", False),
                match_confidence=item.get("match_confidence"),
            ))
        return captured_at, applications
    finally:
        connection.close()


def _action_connection():
    connection = sqlite3.connect(database_path())
    connection.execute(
        "CREATE TABLE IF NOT EXISTS action_history ("
        "id INTEGER PRIMARY KEY, requested_at TEXT NOT NULL, package_id TEXT NOT NULL, "
        "package_name TEXT NOT NULL, action TEXT NOT NULL, command TEXT NOT NULL, "
        "exit_code INTEGER NOT NULL, state TEXT NOT NULL, message TEXT NOT NULL)"
    )
    return connection


def record_action(
    package_id: str,
    package_name: str,
    action: str,
    command: str,
    exit_code: int,
    state: str,
    message: str,
) -> None:
    connection = _action_connection()
    try:
        connection.execute(
            "INSERT INTO action_history(requested_at, package_id, package_name, action, "
            "command, exit_code, state, message) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                datetime.now(UTC).isoformat(), package_id, package_name, action,
                command, exit_code, state, message[:1000],
            ),
        )
        connection.commit()
    finally:
        connection.close()


def read_history(limit: int = 200) -> list[dict]:
    connection = _action_connection()
    try:
        rows = connection.execute(
            "SELECT requested_at, package_id, package_name, action, command, "
            "exit_code, state, message FROM action_history "
            "ORDER BY id DESC LIMIT ?", (max(1, min(limit, 500)),),
        ).fetchall()
        return [
            dict(zip(
                ("requested_at", "package_id", "package_name", "action", "command",
                 "exit_code", "state", "message"),
                row,
            ))
            for row in rows
        ]
    finally:
        connection.close()


def save_package_mapping(
    app_name: str,
    publisher: str | None,
    installed_version: str | None,
    package_id: str,
) -> None:
    connection = sqlite3.connect(database_path())
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS package_mappings ("
            "app_name TEXT NOT NULL, publisher TEXT NOT NULL, installed_version TEXT NOT NULL, "
            "package_id TEXT NOT NULL, confidence TEXT NOT NULL, confirmed_at TEXT NOT NULL, "
            "PRIMARY KEY(app_name, publisher, installed_version))"
        )
        connection.execute(
            "INSERT INTO package_mappings VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(app_name, publisher, installed_version) DO UPDATE SET "
            "package_id=excluded.package_id, confidence=excluded.confidence, "
            "confirmed_at=excluded.confirmed_at",
            (
                app_name.casefold(), (publisher or "").casefold(),
                installed_version or "", package_id, "user-confirmed",
                datetime.now(UTC).isoformat(),
            ),
        )
        connection.commit()
    finally:
        connection.close()


def read_package_mappings() -> dict[tuple[str, str, str], str]:
    connection = sqlite3.connect(database_path())
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS package_mappings ("
            "app_name TEXT NOT NULL, publisher TEXT NOT NULL, installed_version TEXT NOT NULL, "
            "package_id TEXT NOT NULL, confidence TEXT NOT NULL, confirmed_at TEXT NOT NULL, "
            "PRIMARY KEY(app_name, publisher, installed_version))"
        )
        return {
            (name, publisher, version): package_id
            for name, publisher, version, package_id in connection.execute(
                "SELECT app_name, publisher, installed_version, package_id FROM package_mappings"
            )
        }
    finally:
        connection.close()
