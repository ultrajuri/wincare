"""Safety policy: protected components and the actions an inventory entry allows."""

from .domain import InstalledApplication, origin
from .winget import validate_package_id

PROTECTED_TERMS = (
    "windows", "microsoft visual c++", "visual c++", "redistributable",
    ".net", "dotnet", "runtime", "driver", "chipset", "firmware",
    "webview2", "windows sdk",
)
SETTINGS_HINT = "Deinstallation bei Bedarf über Windows-Einstellungen › Apps."


def is_protected(application: InstalledApplication) -> bool:
    identity = f"{application.display_name} {application.publisher or ''}".casefold()
    return any(term in identity for term in PROTECTED_TERMS)


def update_block_reason(app: InstalledApplication) -> str | None:
    """None if an update may be offered, otherwise a user-facing reason."""
    if not app.update_available:
        return "Kein Update verfügbar."
    if app.pinned:
        return "Das Paket ist in WinGet angeheftet (Pin) und wird nicht aktualisiert."
    if origin(app) == "unmanaged" or not validate_package_id(app.package_id or ""):
        return "Keine eindeutige WinGet-Paketkennung."
    return None


def uninstall_block_reason(app: InstalledApplication) -> str | None:
    """None if an uninstall may be offered, otherwise a user-facing reason."""
    if is_protected(app):
        return (
            "Geschützte System- oder Laufzeitkomponente; andere Programme hängen "
            f"möglicherweise davon ab. {SETTINGS_HINT}"
        )
    if not validate_package_id(app.package_id or "", allow_local=True):
        return f"Keine eindeutige WinGet-Kennung (z. B. gekürzt). {SETTINGS_HINT}"
    return None
