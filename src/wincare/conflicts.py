"""Detect possible conflicts: the same application installed more than once.

Grouping is a cautious heuristic on normalized names. Results are presented as
"possible conflicts" with a recommendation; nothing is removed automatically.
"""

import re
from collections import defaultdict
from dataclasses import dataclass

from .domain import InstalledApplication, app_uid, origin, origin_label
from .policy import is_protected

_BRACKETS = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_VERSIONS = re.compile(r"\bv?\d+(?:[._-]\d+)+\w*", re.IGNORECASE)
_ARCH = re.compile(r"\b(?:x64|x86|x86_64|amd64|arm64|(?:64|32)[- ]?bit)\b", re.IGNORECASE)
_ORIGIN_RANK = {"winget": 0, "msstore": 1, "unmanaged": 3}


@dataclass(frozen=True)
class Conflict:
    key: str
    kind: str
    title: str
    explanation: str
    recommendation: str
    members: tuple[str, ...]
    keep: str

    def to_dict(self) -> dict:
        return {
            "id": self.key, "kind": self.kind, "title": self.title,
            "explanation": self.explanation, "recommendation": self.recommendation,
            "members": list(self.members), "keep": self.keep,
        }


def normalize_name(name: str) -> str:
    """Strip versions, architecture and bracketed suffixes from a display name."""
    text = name.casefold().replace("…", " ")
    text = _BRACKETS.sub(" ", text)
    text = _VERSIONS.sub(" ", text)
    text = _ARCH.sub(" ", text)
    text = re.sub(r"[^\w+#]+", " ", text)
    return " ".join(text.split())


def version_key(version: str | None) -> tuple:
    parts = re.findall(r"\d+|[a-z]+", (version or "").casefold())
    return tuple((1, int(part)) if part.isdigit() else (0, part) for part in parts)


def _ranked(members: list[InstalledApplication]) -> list[InstalledApplication]:
    """Best installation first: catalog source, then highest version."""
    by_version = sorted(members, key=lambda app: version_key(app.installed_version), reverse=True)
    return sorted(by_version, key=lambda app: _ORIGIN_RANK.get(origin(app), 2))


def _describe(app: InstalledApplication) -> str:
    return (
        f"„{app.display_name}“ ({origin_label(app)}, "
        f"{app.installed_version or 'Version unbekannt'})"
    )


def find_conflicts(applications: list[InstalledApplication]) -> list[Conflict]:
    groups: dict[str, list[InstalledApplication]] = defaultdict(list)
    for app in applications:
        if is_protected(app):
            continue
        key = normalize_name(app.display_name)
        if key:
            groups[key].append(app)

    conflicts = []
    for key, members in sorted(groups.items()):
        if len(members) < 2:
            continue
        ordered = _ranked(members)
        keep = ordered[0]
        found = "Gefunden: " + ", ".join(_describe(app) for app in ordered) + "."
        origins = {origin(app) for app in members}
        versions = {(app.installed_version or "").casefold() for app in members}
        if len(origins) > 1:
            kind = "sources"
            title = f"{keep.display_name}: aus mehreren Quellen installiert"
            explanation = (
                f"{found} Parallele Installationen belegen doppelt Platz, können sich "
                "gegenseitig überschreiben und werden unterschiedlich aktualisiert."
            )
            recommendation = (
                f"Behalte die Installation aus {origin_label(keep)}"
                + (" – darüber erhältst du Updates." if origin(keep) != "unmanaged" else ".")
                + " Deinstalliere die übrigen Einträge."
            )
        elif len(versions) > 1:
            kind = "versions"
            title = f"{keep.display_name}: mehrere Versionen installiert"
            explanation = found
            recommendation = (
                f"Behalte die neueste Version ({keep.installed_version or 'unbekannt'}). "
                "Deinstalliere ältere Versionen, sofern du sie nicht bewusst parallel "
                "brauchst (z. B. mehrere Python-Versionen für die Entwicklung)."
            )
        else:
            kind = "duplicate"
            title = f"{keep.display_name}: doppelt registriert"
            explanation = (
                f"{found} Dieselbe Version ist mehrfach registriert, z. B. für deinen "
                "Benutzer und für alle Benutzer oder als 32- und 64-Bit-Variante."
            )
            recommendation = (
                "Behalte einen Eintrag und deinstalliere den anderen. Prüfe danach mit "
                "„Neu scannen“, ob die Anwendung weiterhin startet."
            )
        conflicts.append(Conflict(
            key=key, kind=kind, title=title, explanation=explanation,
            recommendation=recommendation,
            members=tuple(app_uid(app) for app in ordered), keep=app_uid(keep),
        ))
    return conflicts
