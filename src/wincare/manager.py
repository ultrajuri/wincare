"""Use cases and safety policy for user-confirmed package operations."""

import sqlite3
import threading
import uuid

from .domain import InstalledApplication, ScanSource
from .inventory import scan_inventory
from .storage import (
    load_latest_snapshot,
    read_history,
    read_package_mappings,
    record_action,
    save_package_mapping,
    save_snapshot,
)
from .winget import (
    check_winget,
    list_pins,
    list_upgrades,
    run_package_action,
    search_packages,
    validate_package_id,
)

PROTECTED_TERMS = (
    "windows", "microsoft visual c++", "visual c++", "redistributable",
    ".net", "dotnet", "runtime", "driver", "chipset", "firmware",
    "webview2", "windows sdk",
)


def is_protected(application: InstalledApplication) -> bool:
    identity = f"{application.display_name} {application.publisher or ''}".casefold()
    return any(term in identity for term in PROTECTED_TERMS)


def serialize_application(app: InstalledApplication) -> dict:
    return {
        "name": app.display_name,
        "publisher": app.publisher,
        "installed_version": app.installed_version,
        "available_version": app.available_version,
        "scope": app.installed_scope,
        "source": app.source.value,
        "package_id": app.package_id,
        "uncertainty": app.uncertainty,
        "confirmed_match": app.confirmed_match,
        "match_confidence": app.match_confidence,
        "protected": is_protected(app),
        "observations": [item.source.value for item in app.observations],
    }


class WinCareManager:
    def __init__(self):
        self.lock = threading.RLock()
        self.applications: list[InstalledApplication] = []
        self.upgrades: list[InstalledApplication] = []
        self.pins: set[str] = set()
        self.candidates: list[dict[str, str]] = []
        self.tasks: dict[str, dict] = {}
        self.cancel_events: dict[str, threading.Event] = {}
        self.last_scan, self.applications = load_latest_snapshot()

    def state(self) -> dict:
        with self.lock:
            return {
                "applications": [serialize_application(app) for app in self.applications],
                "upgrades": [
                    serialize_application(app) | {"pinned": app.package_id.casefold() in self.pins}
                    for app in self.upgrades
                ],
                "pins": sorted(self.pins),
                "candidates": list(self.candidates),
                "last_scan": self.last_scan,
                "tasks": list(self.tasks.values()),
            }

    def history(self) -> list[dict]:
        return read_history()

    def start_task(self, kind: str, payload: dict | None = None) -> str:
        task_id = uuid.uuid4().hex
        task = {"id": task_id, "kind": kind, "state": "running", "message": "Wird ausgeführt"}
        cancel_event = threading.Event()
        with self.lock:
            if any(item["state"] in {"running", "cancelling"} for item in self.tasks.values()):
                raise RuntimeError("Es läuft bereits eine WinGet-Aktion.")
            self.tasks[task_id] = task
            self.cancel_events[task_id] = cancel_event
        threading.Thread(
            target=self._run_task, args=(task_id, kind, payload or {}, cancel_event),
            name=f"wincare-{kind}", daemon=True,
        ).start()
        return task_id

    def cancel_task(self, task_id: str) -> bool:
        with self.lock:
            task = self.tasks.get(task_id)
            cancel_event = self.cancel_events.get(task_id)
            if not task or not cancel_event or task["state"] != "running":
                return False
            task.update(state="cancelling", message="Abbruch wird angefordert")
            cancel_event.set()
            return True

    def _run_task(
        self,
        task_id: str,
        kind: str,
        payload: dict,
        cancel_event: threading.Event | None = None,
    ):
        cancel_event = cancel_event or threading.Event()
        try:
            if kind == "scan":
                result, applications = scan_inventory(cancel_event=cancel_event)
                if result.exit_code != 0 and not applications:
                    raise RuntimeError(result.error or "Inventar konnte nicht gelesen werden.")
                mappings = read_package_mappings()
                for app in applications:
                    mapping = mappings.get((
                        app.display_name.casefold(),
                        (app.publisher or "").casefold(),
                        app.installed_version or "",
                    ))
                    if mapping and app.source != ScanSource.WINGET:
                        app.package_id = mapping
                        app.confirmed_match = True
                        app.match_confidence = "user-confirmed"
                        app.uncertainty = "Manuelle Paketzuordnung bestätigt"
                captured = save_snapshot(applications)
                with self.lock:
                    self.applications = applications
                    self.last_scan = captured
                message = f"{len(applications)} Anwendungen erfasst"
                if result.exit_code != 0:
                    message += f" (Teilscan: {result.error})"
                outcome = {"count": len(applications), "partial": result.exit_code != 0}
            elif kind == "diagnostic":
                result = check_winget(cancel_event=cancel_event)
                message = "WinGet bereit" if result.exit_code == 0 else (
                    result.error or "WinGet nicht verfügbar"
                )
                outcome = {
                    "version": result.output,
                    "error": result.error,
                    "exit_code": result.exit_code,
                }
            elif kind == "updates":
                result, upgrades = list_upgrades(cancel_event=cancel_event)
                if result.exit_code != 0:
                    raise RuntimeError(result.error or "Update-Prüfung fehlgeschlagen.")
                pin_result, pins = list_pins(cancel_event=cancel_event)
                if pin_result.exit_code != 0:
                    raise RuntimeError(pin_result.error or "Paket-Pins konnten nicht geprüft werden.")
                with self.lock:
                    self.upgrades = upgrades
                    self.pins = pins
                message = f"{len(upgrades)} Updates gefunden"
                outcome = {"count": len(upgrades)}
            elif kind == "search":
                query = payload.get("query")
                if not isinstance(query, str):
                    raise ValueError("Suchtext fehlt.")
                result, candidates = search_packages(query, cancel_event=cancel_event)
                if result.exit_code != 0:
                    raise RuntimeError(result.error or "WinGet-Katalogsuche fehlgeschlagen.")
                with self.lock:
                    self.candidates = candidates
                message = f"{len(candidates)} Paketkandidaten gefunden"
                outcome = {"count": len(candidates)}
            elif kind == "mapping":
                self._confirm_mapping(
                    payload.get("app_name"),
                    payload.get("publisher"),
                    payload.get("installed_version"),
                    payload.get("package_id"),
                )
                message = f"Paketzuordnung für {payload.get('app_name')} bestätigt"
                outcome = {"package_id": payload.get("package_id")}
            elif kind == "actions":
                results = self._perform_actions(payload, cancel_event)
                failed = sum(not result["success"] for result in results)
                message = f"{len(results) - failed}/{len(results)} Aktionen erfolgreich"
                outcome = {"results": results, "failed": failed}
            else:
                raise ValueError("Unbekannter Task.")
            with self.lock:
                if cancel_event.is_set():
                    self.tasks[task_id].update(
                        state="cancelled", message="Aufgabe abgebrochen", result=outcome,
                    )
                else:
                    self.tasks[task_id].update(
                        state=(
                            "partial" if outcome.get("failed") or outcome.get("partial")
                            else "complete"
                        ),
                        message=message, result=outcome,
                    )
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            with self.lock:
                if cancel_event.is_set():
                    self.tasks[task_id].update(
                        state="cancelled", message="Aufgabe abgebrochen",
                    )
                else:
                    self.tasks[task_id].update(state="failed", message=str(exc))
        finally:
            with self.lock:
                self.cancel_events.pop(task_id, None)

    def _perform_actions(
        self,
        payload: dict,
        cancel_event: threading.Event | None = None,
    ) -> list[dict]:
        action = payload.get("action")
        package_ids = payload.get("package_ids")
        if action not in {"upgrade", "uninstall", "pin", "unpin"}:
            raise ValueError("Ungültige Aktion.")
        if not isinstance(package_ids, list) or not package_ids or len(package_ids) > 100:
            raise ValueError("Wähle mindestens eine und höchstens 100 Anwendungen aus.")
        if len({str(item).casefold() for item in package_ids}) != len(package_ids):
            raise ValueError("Dieselbe Anwendung wurde mehrfach ausgewählt.")
        with self.lock:
            inventory = {app.package_id.casefold(): app for app in self.applications if app.package_id}
            upgrades = {app.package_id.casefold(): app for app in self.upgrades if app.package_id}
            pins = set(self.pins)

        planned = []
        for package_id in package_ids:
            if not isinstance(package_id, str) or not validate_package_id(package_id):
                raise ValueError("Ungültige Paketkennung in der Auswahl.")
            key = package_id.casefold()
            app = inventory.get(key)
            if action == "upgrade":
                app = upgrades.get(key)
                if app is None:
                    raise ValueError(f"{package_id} ist nicht als verfügbares Update bekannt.")
                if key in pins:
                    raise ValueError(f"{package_id} ist angeheftet und wird nicht aktualisiert.")
            elif app is None:
                raise ValueError(f"{package_id} wurde im letzten Scan nicht erkannt.")
            if action == "uninstall":
                if app.source != ScanSource.WINGET and not app.confirmed_match:
                    raise ValueError(f"{app.display_name}: keine sichere WinGet-Zuordnung.")
                if is_protected(app):
                    raise ValueError(f"{app.display_name} ist als geschützte Komponente markiert.")
            planned.append((package_id, app))

        results = []
        for package_id, app in planned:
            if cancel_event and cancel_event.is_set():
                break
            result = run_package_action(action, package_id, cancel_event=cancel_event)
            success = result.exit_code == 0
            command = (
                f"winget {action} --id {package_id} --exact"
                if action in {"upgrade", "uninstall"}
                else f"winget pin {'add' if action == 'pin' else 'remove'} --id {package_id} --exact"
            )
            message = result.error or result.output[-800:]
            record_action(
                package_id, app.display_name, action, command, result.exit_code,
                (
                    "success" if success else "cancelled" if result.exit_code == -2
                    else "failure"
                ),
                message,
            )
            results.append({
                "package_id": package_id, "name": app.display_name,
                "success": success, "exit_code": result.exit_code,
                "message": message,
            })
            if result.exit_code == -2:
                break
            if action == "pin" and success:
                with self.lock:
                    self.pins.add(key)
            if action == "unpin" and success:
                with self.lock:
                    self.pins.discard(key)
        if action in {"upgrade", "uninstall"} and any(item["success"] for item in results):
            result, apps = scan_inventory(cancel_event=cancel_event)
            if result.exit_code == 0:
                mappings = read_package_mappings()
                for app in apps:
                    mapping = mappings.get((
                        app.display_name.casefold(),
                        (app.publisher or "").casefold(),
                        app.installed_version or "",
                    ))
                    if mapping and app.source != ScanSource.WINGET:
                        app.package_id = mapping
                        app.confirmed_match = True
                        app.match_confidence = "user-confirmed"
                        app.uncertainty = "Manuelle Paketzuordnung bestätigt"
                with self.lock:
                    self.applications = apps
        return results

    def _confirm_mapping(
        self,
        app_name: str,
        publisher: str,
        installed_version: str,
        package_id: str,
    ) -> None:
        if (
            not isinstance(app_name, str)
            or not isinstance(publisher, str)
            or not isinstance(installed_version, str)
            or not isinstance(package_id, str)
            or not validate_package_id(package_id)
        ):
            raise ValueError("Ungültige Paketzuordnung.")
        with self.lock:
            app = next(
                (
                    item for item in self.applications
                    if item.display_name == app_name
                    and (item.publisher or "") == publisher
                    and (item.installed_version or "") == installed_version
                ),
                None,
            )
            candidate = next(
                (item for item in self.candidates if item["package_id"] == package_id),
                None,
            )
            if app is None or app.source == ScanSource.WINGET:
                raise ValueError("Anwendung ist nicht mehr als unzugeordnet vorhanden.")
            if candidate is None:
                raise ValueError("Paketkandidat wurde nicht aus der WinGet-Suche gewählt.")
            confidence = candidate.get("match", "user-confirmed")
        save_package_mapping(app_name, publisher, installed_version, package_id)
        with self.lock:
            app.package_id = package_id
            app.confirmed_match = True
            app.match_confidence = confidence
            app.uncertainty = "Manuelle Paketzuordnung bestätigt"
