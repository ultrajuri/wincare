"""Read-only inventory orchestration: installed apps, updates and pins in one scan."""

import threading
from dataclasses import replace

from .adapters.windows_registry import scan_registry
from .domain import InstalledApplication, ScanSource, origin
from .winget import CommandResult, list_pins, list_upgrades, list_winget


def _names_match(winget_name: str, registry_name: str) -> bool:
    """Equal names, or a WinGet name truncated with "…" that prefixes the registry name."""
    left, right = winget_name.casefold(), registry_name.casefold()
    if left == right:
        return True
    if left.endswith("…"):
        prefix = left[:-1].rstrip()
        return bool(prefix) and right.startswith(prefix)
    return False


def merge_inventory(
    winget_apps: list[InstalledApplication],
    registry_apps: list[InstalledApplication],
) -> list[InstalledApplication]:
    """Enrich WinGet rows with registry data without inventing new identities.

    `winget list` already contains every uninstall-registry entry. A registry
    entry is therefore matched by name and version (falling back to a unique
    name match) instead of being shown as a second, phantom installation.
    Registry-only rows remain only if WinGet did not report the app at all.
    """
    merged = [replace(app, observations=list(app.observations)) for app in winget_apps]
    from_winget = list(merged)
    for registry_app in registry_apps:
        candidates = [
            app for app in from_winget
            if _names_match(app.display_name, registry_app.display_name)
        ]
        version = (registry_app.installed_version or "").casefold()
        targets = [
            app for app in candidates if (app.installed_version or "").casefold() == version
        ] or (candidates if len(candidates) == 1 else [])
        if not targets:
            if not candidates:
                merged.append(registry_app)
            continue
        for app in targets:
            app.publisher = app.publisher or registry_app.publisher
            if app.display_name.endswith("…"):
                app.display_name = registry_app.display_name
            app.observations.extend(registry_app.observations)
            app.uncertainty = (
                "WinGet erkannt; Registry bestätigt" if app.source == ScanSource.WINGET
                else "Lokal erkannt (WinGet und Registry), keine Katalogzuordnung"
            )
    return sorted(merged, key=lambda item: item.display_name.casefold())


def apply_updates(
    applications: list[InstalledApplication],
    upgrades: list[InstalledApplication] | None,
    pins: set[str],
) -> None:
    """Mark update candidates. Without an upgrade list, fall back to `winget list` data."""
    by_id = {
        app.package_id.casefold(): app for app in upgrades or [] if app.package_id
    }
    for app in applications:
        key = (app.package_id or "").casefold()
        app.pinned = bool(key) and key in pins
        if origin(app) == "unmanaged":
            app.update_available = False
            continue
        if upgrades is None:
            app.update_available = bool(app.available_version)
            continue
        candidate = by_id.get(key)
        app.update_available = candidate is not None
        if candidate is not None:
            app.available_version = candidate.available_version


def scan_inventory(
    timeout: int = 120,
    cancel_event: threading.Event | None = None,
    progress=None,
) -> tuple[CommandResult, list[InstalledApplication]]:
    """`progress(step, number, total)` is called before each of the three phases."""
    step = progress or (lambda *_: None)
    step("Installierte Apps werden gelesen", 1, 3)
    result, winget_apps = list_winget(timeout, cancel_event)
    applications = merge_inventory(winget_apps, scan_registry())
    if result.exit_code != 0:
        return result, applications
    step("Verfügbare Updates werden geprüft", 2, 3)
    upgrade_result, upgrades = list_upgrades(timeout, cancel_event)
    step("Angeheftete Pakete werden gelesen", 3, 3)
    _pin_result, pins = list_pins(cancel_event=cancel_event)
    if upgrade_result.exit_code != 0:
        apply_updates(applications, None, pins)
        return CommandResult(
            upgrade_result.exit_code, result.output,
            f"Update-Prüfung unvollständig: {upgrade_result.error or 'unbekannter Fehler'}",
        ), applications
    apply_updates(applications, upgrades, pins)
    return result, applications
