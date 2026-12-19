# WinCare

Lokaler, sicherheitsorientierter Windows-Softwaremanager auf Basis von WinGet. **Status: Entwicklungs-Starter v0.1, nur lesender Prototyp.** Keine Update-/Deinstallationsaktionen implementiert.

## Schnellstart (Windows, PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
wincare
```

Voraussetzungen: Windows 10/11, Python 3.11+, `winget --version` funktioniert. Die erste GUI zeigt den WinGet-Status und einen sicheren Diagnose-Scan; noch **kein vollständiges Softwareinventar**. Unter Linux sind nur Tests und Codeprüfung vorgesehen.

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
