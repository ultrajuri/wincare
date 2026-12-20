# Entwicklungsworkflow

## Voraussetzungen
Windows 10/11, Python 3.11+, Git, WinGet, Microsoft Edge (für das App-Fenster), VS Code empfohlen.

## Setup
```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
wincare                     # öffnet das App-Fenster
wincare --self-test         # Smoke-Test ohne UI, Exitcode 0 = ok
```
Falls PowerShell Skriptaktivierung blockiert, direkt `.\.venv\Scripts\python.exe …` verwenden. `WINCARE_USE_BROWSER=1` öffnet die UI im Standardbrowser statt im Edge-App-Fenster (z. B. für DevTools).

## Lokaler Build
```powershell
python packaging/stamp_version.py
python packaging/make_assets.py
python -m pip install --require-hashes -r packaging/build-requirements.txt
python -m PyInstaller --noconfirm --clean packaging/wincare.spec
.\dist\WinCare\WinCare.exe --self-test
```

## Branching
`main` stabil; Feature-Branches mit Pull Request. Semantische Commit-Nachrichten.

## CI (`.github/workflows/ci.yml`)
Läuft für Pushes auf alle Branches, Tags `v*.*.*`, Pull Requests, manuell und wöchentlich.
1. **Lint & test** auf Windows mit Python 3.11 bis 3.14 (Ruff inkl. Bandit-Regeln, pytest).
2. **Dependency review** (nur Pull Requests; erfordert aktivierten *Dependency graph* unter Settings › Advanced Security).
3. **Build** (Python aus `BUILD_PYTHON`, immer neuester Patch; nur Versionslinien mit Windows-Binärreleases – 3.13 erhält keine mehr): Versionsstempel → Icon → hash-gepinnte Build-Tools, Bootloader aus Quellcode → PyInstaller onedir → `--self-test` → optional Signieren → CycloneDX-SBOM → ZIP + `SHA256SUMS.txt` → Artefakt; zusätzlich unsigniertes MSIX für den Store.
4. **Vulnerability scan**: Grype auf der SBOM; behebbare Funde ab *high* lassen den Lauf scheitern; SARIF → Code Scanning (Funde werden der festlegenden Datei zugeordnet: CPython → `ci.yml`, Pakete → Lock-Datei).
5. **Release** (nur Tags): Prüfsummen verifizieren, Provenance attestieren, GitHub Release mit ZIP, SBOM und Prüfsummen.

Zusätzlich `codeql.yml` und Dependabot (`.github/dependabot.yml`). Keine Live-Installationen in CI.

## Versionen und Releases
1. `__version__` in `src/wincare/__init__.py` erhöhen (SemVer) und `CHANGELOG.md` ergänzen.
2. Nach dem Merge: `git tag v0.2.0` und `git push origin v0.2.0`.
3. Der Build bricht ab, wenn Tag und `__version__` nicht übereinstimmen. Build-Versionen außerhalb von Tags: `0.2.0-dev.<Lauf>+<Commit>`.

Build-Werkzeuge aktualisieren: `packaging/*-requirements.in` anpassen und mit pip-tools neu sperren – `pip-compile --generate-hashes --allow-unsafe --strip-extras -o packaging/<name>-requirements.txt packaging/<name>-requirements.in` – oder den Dependabot-PR übernehmen.

## Signierung und Store (optional, ADR-010)
- **Azure Artifact Signing:** App-Registrierung mit Federated Credential für dieses Repository anlegen; Secrets `AZURE_CLIENT_ID`, `AZURE_TENANT_ID` und Variablen `ARTIFACT_SIGNING_ENDPOINT` (z. B. `https://weu.codesigning.azure.net/`), `ARTIFACT_SIGNING_ACCOUNT`, `ARTIFACT_SIGNING_PROFILE` setzen. Ist die Endpoint-Variable leer, wird der Schritt übersprungen.
- **Microsoft Store:** Kostenloses Konto für Einzelentwickler über storedeveloper.microsoft.com, App-Namen reservieren, aus *Produktidentität* die Variablen `STORE_IDENTITY_NAME`, `STORE_PUBLISHER` (`CN=…`) und `STORE_PUBLISHER_DISPLAY_NAME` setzen und das Artefakt `…-store-msix` hochladen. Microsoft signiert das Paket.

## Datenschutz
Keine persönlichen Inventar-Exports in Git; Fixtures anonymisieren; Daten bleiben lokal.