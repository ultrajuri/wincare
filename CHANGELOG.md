# Changelog

Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionierung nach [SemVer](https://semver.org/lang/de/).

## Unveröffentlicht

### Hinzugefügt
- Aktivitätsleiste am unteren Fensterrand, unabhängig von der Scrollposition: laufender Scan bzw. laufende Aktion mit Schritt („Schritt 1 von 4“), Fortschrittsbalken (Download-Prozent aus der WinGet-Ausgabe), letzter WinGet-Statuszeile, Laufzeit und „Abbrechen“. Ergebnisse bleiben stehen, bis sie geschlossen werden. Fortschritt zusätzlich im Fenstertitel und als „Wird deinstalliert …“ direkt an der betroffenen App.
- Nach einer als erfolgreich gemeldeten Aktion prüft WinCare im anschließenden Scan, ob sie gewirkt hat, und meldet andernfalls „Ohne Wirkung“ statt „abgeschlossen“.

### Behoben
- MSIX-Frameworks (z. B. `Microsoft.UI.Xaml`, `Microsoft.VCLibs`) wurden als Konflikt gemeldet und zur Deinstallation angeboten, obwohl Windows je Architektur eigene Versionen vorhält und sie selbst verwaltet. Sie gelten jetzt als geschützt.

## 0.2.0 – 2026-12-20

### Geändert
- Oberfläche auf einen Bildschirm reduziert: automatischer Scan beim Start, Kennzahlen „Installiert / Updates / Konflikte / Ohne WinGet-Verwaltung“ als Filter, Liste mit Detailpanel. Dashboard, Navigation und Einzelknöpfe für Diagnose, Update-Prüfung, Pins und Paketzuordnung entfallen.
- Updates werden im selben Scan ermittelt; Update und Deinstallation betreffen genau eine App und werden per Inventar-ID statt Paket-ID-Liste angefordert.
- WinCare öffnet sich in einem eigenen App-Fenster (Edge-App-Modus) und beendet sich nach dem Schließen.
- Pipeline in einem Workflow zusammengeführt: Testmatrix Python 3.11–3.14, Build mit Python 3.14, Versionsstempel, PyInstaller onedir mit selbst kompiliertem Bootloader, Icon und Versionsressource, Smoke-Test, CycloneDX-SBOM mit Grype-Gate, CodeQL, Dependency Review, Dependabot, Provenance-Attestierung, optionales Code-Signing, MSIX für den Microsoft Store. Alle Actions auf Node-24-Versionen per SHA gepinnt (behebt „Node.js 20 is deprecated“).

### Hinzugefügt
- Konflikterkennung für Mehrfachinstallationen mit Erklärung und Empfehlung.
- Deinstallation nicht katalogisierter Apps über ihre exakte lokale WinGet-ID (`ARP\…`, `MSIX\…`).
- Serverseitiger CSV-Export, `wincare --self-test`, `SECURITY.md`.

### Behoben
- Registry-Einträge erschienen zusätzlich zu den WinGet-Zeilen als zweite Installation.
- Deutsche `winget upgrade`-Ausgabe („Verfügbar“) wurde nicht erkannt; Fußzeilen und die Tabelle „explizites Targeting“ wurden als Pakete gelesen.
- `winget uninstall` wurde mit dem dort ungültigen Argument `--accept-package-agreements` aufgerufen.
- Spaltenversatz bei Namen mit CJK-Zeichen.

### Entfernt
- Manuelle Paketzuordnung (FR-013 zurückgestellt) und Pin-Verwaltung in der UI.

## 0.1.0 – Initiales Repository
- Dokumentierte Produktvision, Anforderungen, Architektur und Roadmap.
- Nur-lesende WinGet-Diagnose als GUI-Starter.
- Unit-Tests und Windows-CI.