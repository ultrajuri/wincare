"""Use cases: read-only scan, single-app update/uninstall after confirmation, history."""

import sqlite3
import threading
import uuid
from datetime import UTC, datetime

from . import BUILD_VERSION
from .conflicts import Conflict, find_conflicts
from .domain import InstalledApplication, app_uid, applications_to_csv, origin, origin_label
from .inventory import scan_inventory
from .policy import is_protected, uninstall_block_reason, update_block_reason
from .storage import load_latest_snapshot, read_history, record_action, save_snapshot
from .winget import build_action_args, parse_progress, run_package_action

ACTION_LABELS = {"upgrade": "Aktualisierung", "uninstall": "Deinstallation"}
TASK_KINDS = frozenset({"scan", "action"})

__all__ = ["WinCareManager", "is_protected", "serialize_application"]


class _Cancelled(RuntimeError):
    pass


def serialize_application(app: InstalledApplication, conflict_ids: dict[str, str]) -> dict:
    uid = app_uid(app)
    update_reason = update_block_reason(app)
    uninstall_reason = uninstall_block_reason(app)
    return {
        "uid": uid,
        "name": app.display_name,
        "publisher": app.publisher,
        "installed_version": app.installed_version,
        "available_version": app.available_version if app.update_available else None,
        "origin": origin(app),
        "origin_label": origin_label(app),
        "package_id": app.package_id,
        "update_available": app.update_available,
        "pinned": app.pinned,
        "protected": is_protected(app),
        "can_update": update_reason is None,
        "update_blocked": update_reason if app.update_available else None,
        "can_uninstall": uninstall_reason is None,
        "uninstall_blocked": uninstall_reason,
        "conflict": conflict_ids.get(uid),
        "uncertainty": app.uncertainty,
    }


def _last_line(text: str, limit: int = 300) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1][:limit] if lines else ""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _task_label(task: dict) -> str:
    if task.get("kind") == "scan":
        return "Scan"
    return f"{ACTION_LABELS.get(task.get('action'), 'Aktion')} von {task.get('name', '?')}"


class WinCareManager:
    def __init__(self):
        self.lock = threading.RLock()
        self.tasks: dict[str, dict] = {}
        self.cancel_events: dict[str, threading.Event] = {}
        self.scan_warning: str | None = None
        self.applications: list[InstalledApplication] = []
        self.conflicts: list[Conflict] = []
        self.last_scan, applications = load_latest_snapshot()
        self._set_applications(applications)

    def _set_applications(self, applications: list[InstalledApplication]) -> None:
        conflicts = find_conflicts(applications)
        with self.lock:
            self.applications = applications
            self.conflicts = conflicts

    def state(self) -> dict:
        with self.lock:
            conflict_ids = {uid: item.key for item in self.conflicts for uid in item.members}
            return {
                "version": BUILD_VERSION,
                "applications": [
                    serialize_application(app, conflict_ids) for app in self.applications
                ],
                "conflicts": [item.to_dict() for item in self.conflicts],
                "last_scan": self.last_scan,
                "scan_warning": self.scan_warning,
                "tasks": [
                    {**task, "progress": dict(task.get("progress") or {})}
                    for task in list(self.tasks.values())[-20:]
                ],
            }

    def history(self) -> list[dict]:
        return read_history()

    def export_csv(self) -> str:
        with self.lock:
            return applications_to_csv(self.applications)

    def has_running_task(self) -> bool:
        with self.lock:
            return any(
                item["state"] in {"running", "cancelling"} for item in self.tasks.values()
            )

    def start_task(self, kind: str, payload: dict | None = None) -> str:
        if kind not in TASK_KINDS:
            raise ValueError("Unbekannte Aufgabe.")
        plan = self._plan_action(payload or {}) if kind == "action" else None
        task_id = uuid.uuid4().hex
        task = {
            "id": task_id, "kind": kind, "state": "running", "message": "Wird ausgeführt",
            "started_at": _now(), "finished_at": None,
            "progress": {"step": "Wird gestartet", "number": 0, "total": 0,
                         "percent": None, "detail": ""},
        }
        if plan:
            task.update(action=plan[1][0], uid=app_uid(plan[0]), name=plan[0].display_name)
        cancel_event = threading.Event()
        with self.lock:
            running = next(
                (item for item in self.tasks.values()
                 if item["state"] in {"running", "cancelling"}),
                None,
            )
            if running:
                raise RuntimeError(
                    f"Es läuft bereits: {_task_label(running)}. WinCare führt Scans und "
                    "Aktionen nacheinander aus, weil sich Installer gegenseitig blockieren."
                )
            self.tasks[task_id] = task
            self.cancel_events[task_id] = cancel_event
        threading.Thread(
            target=self._run_task, args=(task_id, kind, plan, cancel_event),
            name=f"wincare-{kind}", daemon=True,
        ).start()
        return task_id

    def _progress(self, task_id: str | None, **fields) -> None:
        if task_id is None:
            return
        with self.lock:
            task = self.tasks.get(task_id)
            if task is not None:
                task.setdefault("progress", {}).update(fields)

    def cancel_task(self, task_id: str) -> bool:
        with self.lock:
            task = self.tasks.get(task_id)
            cancel_event = self.cancel_events.get(task_id)
            if not task or not cancel_event or task["state"] != "running":
                return False
            task.update(state="cancelling", message="Abbruch wird angefordert")
            cancel_event.set()
            return True

    def _plan_action(self, payload: dict) -> tuple[InstalledApplication, list[str]]:
        """Validate a single-app request against the current inventory and policy."""
        action = payload.get("action")
        uid = payload.get("uid") if isinstance(payload.get("uid"), str) else None
        if action not in ACTION_LABELS:
            raise ValueError("Ungültige Aktion.")
        if uid is None:
            raise ValueError("Keine Anwendung ausgewählt.")
        with self.lock:
            app = next((item for item in self.applications if app_uid(item) == uid), None)
            same_id = 0 if app is None or not app.package_id else sum(
                1 for item in self.applications
                if (item.package_id or "").casefold() == app.package_id.casefold()
            )
        if app is None:
            raise ValueError(
                "Die Anwendung ist nicht mehr im aktuellen Scan enthalten. Bitte neu scannen."
            )
        reason = update_block_reason(app) if action == "upgrade" else uninstall_block_reason(app)
        if reason:
            raise ValueError(f"{app.display_name}: {reason}")
        source = origin(app) if origin(app) != "unmanaged" else None
        version = app.installed_version if action == "uninstall" and same_id > 1 else None
        return app, build_action_args(action, app.package_id, source=source, version=version)

    def _run_task(
        self,
        task_id: str,
        kind: str,
        plan: tuple[InstalledApplication, list[str]] | None = None,
        cancel_event: threading.Event | None = None,
    ):
        cancel_event = cancel_event or threading.Event()
        try:
            if kind == "scan":
                message, partial = self._scan(cancel_event, task_id)
                state, outcome = ("partial" if partial else "complete"), {"partial": partial}
            elif kind == "action" and plan:
                outcome = self._execute(*plan, cancel_event, task_id=task_id)
                message = outcome["message"]
                if outcome.get("unverified"):
                    state = "warning"
                elif outcome["success"]:
                    state = "complete"
                else:
                    state = "cancelled" if outcome["exit_code"] == -2 else "failed"
            else:
                raise ValueError("Unbekannte Aufgabe.")
            with self.lock:
                self.tasks[task_id].update(state=state, message=message, result=outcome)
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            with self.lock:
                if cancel_event.is_set():
                    self.tasks[task_id].update(state="cancelled", message="Abgebrochen.")
                else:
                    self.tasks[task_id].update(state="failed", message=str(exc))
        finally:
            with self.lock:
                self.cancel_events.pop(task_id, None)
                if task_id in self.tasks:
                    self.tasks[task_id]["finished_at"] = _now()

    def _scan(
        self, cancel_event: threading.Event, task_id: str | None = None, offset: int = 0,
    ) -> tuple[str, bool]:
        """Run a scan; `offset` shifts the step numbers when the scan follows an action."""

        def step(label: str, number: int, total: int) -> None:
            self._progress(
                task_id, step=label, number=offset + number, total=offset + total,
                percent=None, detail="",
            )

        result, applications = scan_inventory(cancel_event=cancel_event, progress=step)
        if cancel_event.is_set():
            raise _Cancelled("Abgebrochen.")
        if result.exit_code != 0 and not applications:
            raise RuntimeError(result.error or "Inventar konnte nicht gelesen werden.")
        captured = save_snapshot(applications)
        self._set_applications(applications)
        partial = result.exit_code != 0
        with self.lock:
            self.last_scan = captured
            self.scan_warning = (result.error or "Scan unvollständig.") if partial else None
            conflicts = len(self.conflicts)
        updates = sum(app.update_available for app in applications)
        message = (
            f"{len(applications)} Apps erfasst · {updates} Updates · "
            f"{conflicts} mögliche Konflikte"
        )
        if partial:
            message += f" – Teilscan: {self.scan_warning}"
        return message, partial

    def _execute(
        self,
        app: InstalledApplication,
        args: list[str],
        cancel_event: threading.Event,
        task_id: str | None = None,
    ) -> dict:
        action = args[0]
        label = ACTION_LABELS[action]
        self._progress(
            task_id, step=f"WinGet führt die {label} aus", number=1, total=4,
            percent=None, detail="",
        )

        def on_output(text: str) -> None:
            percent, detail = parse_progress(text)
            self._progress(task_id, percent=percent, detail=detail)

        result = run_package_action(args, cancel_event=cancel_event, on_output=on_output)
        success = result.exit_code == 0
        unverified = False
        detail = result.error or result.output[-800:]
        if success:
            message = f"{label} von {app.display_name} abgeschlossen."
            try:
                self._scan(cancel_event, task_id, offset=1)
                with self.lock:
                    still_there = any(app_uid(item) == app_uid(app) for item in self.applications)
            except (OSError, RuntimeError, sqlite3.Error):
                still_there = False
                message += " Der anschließende Scan ist fehlgeschlagen – bitte neu scannen."
            if still_there:
                unverified = True
                version = app.installed_version or "unbekannt"
                message = (
                    f"WinGet meldet die Deinstallation von {app.display_name} als erfolgreich, "
                    f"aber Version {version} ist weiterhin installiert. Windows behält "
                    "gemeinsam genutzte Komponenten, solange andere Apps oder Benutzer sie "
                    "benötigen; manche Deinstallationen wirken erst nach einem Neustart."
                    if action == "uninstall" else
                    f"WinGet meldet die Aktualisierung von {app.display_name} als erfolgreich, "
                    f"aber der Scan zeigt weiterhin Version {version}. Manche Apps "
                    "aktualisieren sich erst nach einem Neustart oder beim nächsten Start."
                )
                detail = f"{message}\n{detail}"
        elif result.exit_code == -2:
            message = f"{label} von {app.display_name} abgebrochen."
        else:
            message = (
                f"{label} von {app.display_name} fehlgeschlagen "
                f"(WinGet-Exitcode {result.exit_code}). {_last_line(detail)}"
            ).strip()
        if unverified:
            state = "unverified"
        elif success:
            state = "success"
        else:
            state = "cancelled" if result.exit_code == -2 else "failure"
        record_action(
            app.package_id or "", app.display_name, action, "winget " + " ".join(args),
            result.exit_code, state, detail,
        )
        return {
            "success": success, "unverified": unverified, "exit_code": result.exit_code,
            "message": message, "uid": app_uid(app),
        }
