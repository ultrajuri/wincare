# Roadmap und Backlog

## Phase 0: Starter (im Archiv enthalten)
- [x] Git-Repository, Python-Paket, lokale Web-Oberfläche und Windows-Bundle
- [x] Dokumentationsbasis, minimale Tests, CI-Workflow
- [ ] Echter Windows-Smoke-Test auf Ziel-PC

## v0.1: Read-only Inventar
- [ ] WinGet-/Registry-Adapter und Provenienz
- [ ] Robustes Datenmodell und Snapshot-Persistenz
- [ ] Tabellenansicht, Suche, Filter, CSV-Export
- [ ] Nicht zugeordnete Einträge korrekt markieren
- [ ] Lokalisierungs-/Parser-Tests

## v0.2: Updates
- [ ] Update-Erkennung und Paket-Pins
- [ ] Auswahl/Plan/Bestätigung
- [ ] Prozess-Worker, Fortschritt, Abbruch, Ergebnisprüfung
- [ ] Aktionshistorie und Fehlerbehandlung

## v1.0: Aufräumen
- [ ] Regelbasierte Kandidaten und Schutzliste
- [ ] Manuelle Katalogzuordnung
- [ ] Deinstallations-Plan und Bestätigung
- [ ] Windows-E2E-Tests, Installer-/UAC-Szenarien
- [ ] EXE-Build, Signierungsstrategie, Release-Dokumentation

## Reihenfolge
Erst Datenqualität, dann Updates, zuletzt Deinstallation. Keine Mutation, solange Inventaridentität nicht zuverlässig ist.
