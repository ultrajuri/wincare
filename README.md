# WinCare

Lokaler, sicherheitsorientierter Windows-Softwaremanager auf Basis von WinGet. **Status: v0.1, lesendes Inventar.** Keine Update-/Deinstallationsaktionen implementiert.

## Schnellstart (Windows, PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
wincare
```

Voraussetzungen für den Quellcode-Start: Windows 10/11, Python 3.11+ und WinGet. Die UI ist eine lokale Web-App ohne zusätzliche Web-Framework-Abhängigkeiten; zum Start wird ein installierter Browser benötigt. Die Pipeline erstellt eine portable Windows-x64-Anwendung, die keine separate Python-Installation benötigt.

## Windows-Anwendung herunterladen

Die GitHub-Actions-Pipeline testet und baut `WinCare.exe` für Windows x64. Nach einem Push oder Pull Request kann die EXE im erfolgreichen Lauf unter **Actions → Windows application → Artifacts** heruntergeladen werden (GitHub liefert Actions-Artefakte technisch als ZIP-Download; darin liegt direkt die EXE, kein zusätzlich gezipptes Archiv). Für eine dauerhafte Version erstelle und pushe einen Versions-Tag, zum Beispiel:

```powershell
git tag v0.1.0
git push origin v0.1.0
```

Nach erfolgreichem Build liegt `WinCare.exe` direkt als Asset im GitHub Release des Tags. Doppelklick startet den lokalen Webserver und öffnet WinCare im Standardbrowser. Die App benötigt weiterhin WinGet für den Inventar-Scan. Der erste Start kann durch Windows SmartScreen bestätigt werden müssen, da die Datei nicht signiert ist.

```powershell
python -m pytest
python -m ruff check .
```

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

Keine automatischen Löschungen, keine stillschweigenden Installationen, keine ungeprüften Paketzuordnungen. Administratorrechte nur für konkret erforderliche Aktionen. Fehlende WinGet-Quelle bedeutet nicht, dass eine Anwendung ungenutzt oder unsicher ist.

## Git

Dieses Archiv enthält ein initialisiertes Git-Repository mit erstem Commit. Nach dem Entpacken: `git status`, `git log --oneline`.
