# Roadmap und Backlog

## v0.1: Read-only Inventar
- [x] WinGet-/Registry-Adapter und Provenienz
- [x] Snapshot-Persistenz
- [x] Suche, Filter, CSV-Export
- [x] Nicht zugeordnete Einträge korrekt markieren
- [x] Lokalisierungs-/Parser-Tests

## v0.2: Eine Ansicht, Updates, Konflikte, Einzelaktionen
- [x] Automatischer Scan beim Start inkl. Updates und Pins
- [x] Ein-Bildschirm-UI mit Kennzahlen als Filter und Detailpanel
- [x] Konflikterkennung mit Empfehlung
- [x] Update/Deinstallation einer App mit Bestätigung, Abbruch, Historie
- [x] Schutzliste
- [x] Eigenes App-Fenster (Edge-App-Modus)
- [x] CI: Testmatrix, Versionierung, SBOM + Schwachstellenscan, CodeQL, Provenance, MSIX-Artefakt
- [ ] Windows-Smoke-Test auf Ziel-PC (deutsche WinGet-Ausgabe)

## v1.0: Vertrauenswürdige Distribution
- [ ] Partner-Center-Konto, App-Name reservieren, Repository-Variablen `STORE_*` setzen, MSIX einreichen
- [ ] Optional: Code-Signing für den GitHub-Download (ADR-010)
- [ ] Veröffentlichung in `winget-pkgs` (portable ZIP)
- [ ] Windows-E2E-Tests, Installer-/UAC-Szenarien

## Später
- [ ] Strukturierte WinGet-Schnittstelle (COM-API) und ggf. .NET-Host mit WebView2 (ADR-005/ADR-009)
- [ ] Manuelle Katalogzuordnung nur bei nachgewiesenem Bedarf (FR-013)

## Reihenfolge
Erst Datenqualität, dann Aktionen, dann Distribution. Keine Mutation ohne verlässliche Identität.