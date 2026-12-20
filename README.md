# WinCare

Lokaler, sicherheitsorientierter Windows-App-Manager auf Basis von WinGet. **Status: v0.2.**

Starten – WinCare scannt automatisch und zeigt auf einem Bildschirm:

- **Installiert:** alle Apps mit Version und Quelle (WinGet, Microsoft Store, nicht verwaltet)
- **Updates verfügbar:** pro App mit Zielversion und „Aktualisieren“-Knopf
- **Mögliche Konflikte:** dieselbe App mehrfach installiert (mehrere Quellen, Versionen oder doppelt registriert) – mit Empfehlung, welche Installation du behältst, und „Deinstallieren“ für die übrigen
- **Ohne WinGet-Verwaltung:** Apps, für die WinCare keine Updates prüfen kann

Aktionen betreffen immer genau eine App und laufen erst nach Bestätigung. Systemkomponenten und Laufzeiten sind geschützt.

## Herunterladen

Releases (`Releases` auf GitHub) enthalten `WinCare-<version>-win-x64.zip`, eine SBOM (`.cdx.json`) und `SHA256SUMS.txt`. ZIP entpacken und `WinCare\WinCare.exe` starten – keine Installation, keine Python-Installation nötig. Voraussetzung: Windows 10/11 mit WinGet (App-Installer) und Microsoft Edge.

Solange der Download nicht signiert bzw. nicht über den Microsoft Store verteilt wird, kann Windows SmartScreen beim ersten Start nachfragen („Weitere Informationen › Trotzdem ausführen“). Hintergrund und Plan: [ADR-009/ADR-010](docs/11-entscheidungen.md). Echtheit prüfen: [SECURITY.md](SECURITY.md).

Builds aus `main` und Pull Requests liegen unter **Actions › CI › Artifacts** (30 Tage).

## Aus dem Quellcode starten (PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
wincare
python -m pytest
python -m ruff check .
```

Release erstellen: `__version__` in `src/wincare/__init__.py` erhöhen, `CHANGELOG.md` ergänzen, dann `git tag vX.Y.Z` und `git push origin vX.Y.Z`. Details: [Entwicklungsworkflow](docs/10-entwicklung.md).

## Dokumentation

- [Produktvision](docs/01-produktvision.md)
- [Anforderungen](docs/02-anforderungen.md)
- [Architektur](docs/03-architektur.md)
- [Datenmodell](docs/04-datenmodell.md)
- [WinGet-Integration](docs/05-winget-integration.md)
- [Sicherheit](docs/06-sicherheit.md)
- [UX](docs/07-ux.md)
- [Teststrategie](docs/08-teststrategie.md)
- [Roadmap](docs/09-roadmap.md)
- [Entwicklungsworkflow](docs/10-entwicklung.md)
- [Entscheidungen](docs/11-entscheidungen.md)
- [Abnahmekriterien](docs/12-abnahme.md)
- [Risiken](docs/13-risiken.md)
- [Quellen](docs/14-quellen.md)

## Grundprinzipien

Keine automatischen Löschungen, keine stillschweigenden Installationen, keine ungeprüften Paketzuordnungen. Administratorrechte nur, wenn ein Installer sie verlangt. Fehlende WinGet-Quelle bedeutet nicht, dass eine Anwendung veraltet oder unsicher ist. Alle Daten bleiben lokal, keine Telemetrie.