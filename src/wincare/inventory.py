"""Read-only inventory orchestration."""

import threading
from dataclasses import replace

from .adapters.windows_registry import scan_registry
from .domain import InstalledApplication
from .winget import CommandResult, list_winget


def merge_inventory(
    winget_apps: list[InstalledApplication],
    registry_apps: list[InstalledApplication],
) -> list[InstalledApplication]:
    """Add registry provenance without guessing a WinGet identity."""
    combined = {app_id(app): app for app in winget_apps}
    for app in registry_apps:
        key = app_id(app)
        existing = combined.get(key)
        if existing is None:
            combined[key] = app
        else:
            observations = list(existing.observations) + list(app.observations)
            combined[key] = replace(
                existing,
                publisher=existing.publisher or app.publisher,
                installed_scope=app.installed_scope,
                observations=observations,
                uncertainty="WinGet erkannt; Registry bestätigt",
            )
    return sorted(combined.values(), key=lambda item: item.display_name.casefold())


def app_id(app: InstalledApplication) -> str:
    parts = [
        app.display_name.casefold(),
        (app.installed_version or "").casefold(),
        (app.publisher or "").casefold(),
    ]
    return "\0".join(parts)


def scan_inventory(
    timeout: int = 30,
    cancel_event: threading.Event | None = None,
) -> tuple[CommandResult, list[InstalledApplication]]:
    result, winget_apps = list_winget(timeout, cancel_event)
    registry_apps = scan_registry()
    return result, merge_inventory(winget_apps, registry_apps)
