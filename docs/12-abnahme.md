# Abnahmekriterien

## v0.1
- [x] FR-002 bis FR-005 nachweisbar; Tests für leere Quelle, Unicode, lange Paketnamen.
- [x] Scan verändert installierte Programme nicht.
- [x] CSV enthält Herkunft und Unsicherheitsstatus.

## v0.2
- [x] Start zeigt ohne weiteren Klick den letzten Stand und scannt automatisch (FR-016).
- [x] Eine Ansicht mit vier Kennzahlen/Filtern, Liste und Detailpanel; keine Navigation (FR-017).
- [x] Updates je App sichtbar; Update einer App nach Bestätigung (FR-006, FR-007).
- [x] Konflikte werden erklärt, mit Empfehlung und Deinstallationsangebot (FR-011).
- [x] Deinstallation einer App nach Bestätigung; geschützte Komponenten blockiert (FR-009, FR-010).
- [x] Fehler/Abbruch im UI und im Verlauf korrekt dargestellt (FR-008, FR-012).
- [x] CI: Lint, Tests (3.11–3.14), Build, Smoke-Test, SBOM-Scan, versionierte Artefakte (NFR-011).
- [ ] Windows-Start und je eine echte Update-/Deinstallationsaktion auf dem Nutzer-PC bestätigt.

## v1.0
- [ ] Installation ohne SmartScreen-/Defender-Warnung (Store-MSIX oder signiert, NFR-012).
- [ ] Tests mit mehrdeutigen Namen, Systemkomponenten und UAC-Szenarien bestanden.