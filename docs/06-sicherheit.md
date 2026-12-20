# Sicherheit und Schutzkonzept

## Bedrohungen
Falsche Paketzuordnung, ungewollte Deinstallation, beschädigte Entwicklungsumgebungen, Rechteausweitung, manipulierbare Prozessargumente, Zugriff anderer Webseiten auf die lokale API, irreführende Erfolgsanzeige, sensible Logdaten, manipulierte Build-Artefakte.

## Maßnahmen in der App
- Scans sind lesend; Updates/Deinstallationen nur für genau eine App nach Bestätigungsdialog.
- Aktionen adressieren eine Inventarzeile (UID); der Server prüft sie gegen den aktuellen Scan, Schutzliste, Pins und Paket-ID, bevor eine Argumentliste entsteht.
- Nur validierte, ungekürzte Paket-IDs; lokale `ARP\`/`MSIX\`-IDs nur für Deinstallation; keine Shell, kein `--force`.
- Schutzliste (Windows, Treiber, VC++, .NET, Laufzeiten, WebView2 …) blockiert Deinstallationen und schließt diese Einträge von der Konfliktempfehlung aus. Die Liste ist eine konservative Heuristik, keine Abhängigkeitsanalyse.
- Lokale API: nur 127.0.0.1, zufälliger Port, 256-Bit-Sitzungstoken (Header), Prüfung von Host- und Origin-Header (DNS-Rebinding/CSRF), Content-Security-Policy ohne Inline-Skripte, `X-Frame-Options: DENY`, Größenlimit für Requests.
- UAC nur durch den Installer; WinCare fordert selbst keine Adminrechte an. „Rollback“ wird nicht versprochen.
- Historie und Snapshots lokal in `%LOCALAPPDATA%\WinCare`.

## Lieferkette (CI/CD)
- Alle GitHub Actions auf Commit-SHAs gepinnt (Node-24-Versionen), minimale `permissions` je Job, `persist-credentials: false`.
- Build-Werkzeuge hash-gepinnt (`packaging/*-requirements.txt`, `pip --require-hashes`), PyInstaller-Bootloader aus dem Quellcode kompiliert.
- Ruff inkl. Bandit-Regeln (`S`), CodeQL (Python, JavaScript, Actions; `security-extended`), Dependency Review in Pull Requests, Dependabot für Actions und Python.
- CycloneDX-SBOM pro Build (inkl. gebündeltem CPython mit CPE); Grype-Scan bei jedem Build und wöchentlich. Behebbare Schwachstellen ab *high* blockieren den Build und damit das Release; Ergebnisse gehen in GitHub Code Scanning.
- Releases: SHA-256-Prüfsummen, Build-Provenance-Attestierung (`gh attestation verify`), optional Authenticode-Signatur (ADR-010).

## Sicherheitsabnahme
Unbekannte Einträge dürfen nicht automatisch gelöscht werden. Abbruch und Fehler dürfen niemals als Erfolg dargestellt werden. Jede mutierende Aktion braucht eine Bestätigung und wird protokolliert.