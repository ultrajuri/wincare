"""Safety policy: protected components and the actions an inventory entry allows."""

from .domain import InstalledApplication, origin
from .winget import validate_package_id

PROTECTED_TERMS = (
    "windows", "microsoft visual c++", "visual c++", "redistributable",
    ".net", "dotnet", "runtime", "driver", "chipset", "firmware",
    "webview2", "windows sdk",
)
# MSIX framework packages: Windows keeps one per architecture and version as long
# as any app of any user depends on it, so parallel entries are expected.
FRAMEWORK_PREFIXES = (
    "microsoft.ui.xaml.", "microsoft.vclibs.", "microsoft.net.native.",
    "microsoft.windowsappruntime", "microsoft.services.store.engagement",
    "microsoft.directxruntime", "microsoft.winappruntime",
)
SETTINGS_HINT = "Deinstallation bei Bedarf über Windows-Einstellungen › Apps."


def is_protected(application: InstalledApplication) -> bool:
    identity = f"{application.display_name} {application.publisher or ''}".casefold()
    if any(term in identity for term in PROTECTED_TERMS):
        return True
    package_id = (application.package_id or "").casefold().removeprefix("msix\\")
    names = (application.display_name.casefold(), package_id)
    return any(name.startswith(FRAMEWORK_PREFIXES) for name in names)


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
