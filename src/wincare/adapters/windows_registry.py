"""Read-only Windows registry uninstall inventory."""

import os

from ..domain import InstalledApplication, Observation, ScanSource


def scan_registry() -> list[InstalledApplication]:
    if os.name != "nt":
        return []
    try:
        import winreg
    except ImportError:
        return []

    roots = (
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
        ),
    )
    views = (
        getattr(winreg, "KEY_READ", 0) | getattr(winreg, "KEY_WOW64_64KEY", 0),
        getattr(winreg, "KEY_READ", 0) | getattr(winreg, "KEY_WOW64_32KEY", 0),
    )
    results: dict[str, InstalledApplication] = {}
    for root, path in roots:
        for view in views:
            try:
                key = winreg.OpenKey(root, path, 0, view)
            except OSError:
                continue
            try:
                index = 0
                while True:
                    try:
                        subkey_name = winreg.EnumKey(key, index)
                    except OSError:
                        break
                    index += 1
                    try:
                        subkey = winreg.OpenKey(key, subkey_name)
                    except OSError:
                        continue
                    values = {}
                    try:
                        for name in (
                            "DisplayName", "Publisher", "DisplayVersion",
                            "InstallLocation", "InstallSource", "SystemComponent",
                        ):
                            try:
                                value, _ = winreg.QueryValueEx(subkey, name)
                                values[name] = value
                            except OSError:
                                pass
                    finally:
                        winreg.CloseKey(subkey)

                    name = str(values.get("DisplayName", "")).strip()
                    if not name:
                        continue
                    if str(values.get("SystemComponent", "0")).strip() in ("1", "true", "True"):
                        continue
                    identity = (
                        name.casefold(),
                        str(values.get("DisplayVersion", "")).casefold(),
                        str(values.get("Publisher", "")).casefold(),
                    )
                    key_id = "\0".join(identity)
                    app = results.get(key_id)
                    if app is None:
                        publisher = str(values.get("Publisher") or "").strip()
                        version = str(values.get("DisplayVersion") or "").strip()
                        app = InstalledApplication(
                            display_name=name,
                            publisher=publisher or None,
                            installed_version=version or None,
                            installed_scope="unknown",
                            source=ScanSource.REGISTRY,
                            uncertainty="Keine WinGet-Zuordnung",
                            observations=[Observation(source=ScanSource.REGISTRY)],
                        )
                        results[key_id] = app
            finally:
                winreg.CloseKey(key)
    return list(results.values())
