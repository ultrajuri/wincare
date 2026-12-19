# Entwicklungsworkflow

## Voraussetzungen
Windows 10/11, Python 3.11+, Git, WinGet, VS Code empfohlen.

## Setup
```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
wincare
```

Falls PowerShell Skriptaktivierung blockiert, direkt `.\.venv\Scripts\python.exe -m pip ...` und `.\.venv\Scripts\wincare.exe` verwenden; keine globale Policy-Änderung nötig.

## Branching
`main` stabil; Feature-Branches `feat/inventory`, `feat/updates`, `feat/uninstall`; PR mit Tests und referenzierten FR-IDs. Semantische Commit-Nachrichten empfohlen.

## CI
GitHub Actions prüft Tests und Lint unter Windows; keine Live-Installationen/Deinstallationen in CI.

## Releases
Tag `vX.Y.Z`; Changelog; später PyInstaller EXE in Windows-CI. Vor Veröffentlichung Signierung und Virenscanner-Fehlalarme evaluieren.

## Datenschutz
Keine persönlichen Inventar-Exports in Git; Fixtures anonymisieren; Log-Dateien bleiben lokal.
