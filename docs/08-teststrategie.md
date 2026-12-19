# Teststrategie

## Ebenen
- Unit: Domänenregeln, Versionen, Quellen, Paketidentität, Parser.
- Integration: WinGet-Prozessadapter mit Fake-Runner und gespeicherten Fixtures.
- Windows E2E: Windows 10/11, unterschiedliche Spracheinstellungen, User-/Admin-Kontext.
- Manuelle Explorations-/Sicherheitstests: mehrdeutige Einträge, UAC, Neustart, blockierte Pakete.

## Pflichtfälle
- T-001 / FR-001: WinGet vorhanden/fehlend, Timeout, Fehlercode.
- T-002 / FR-002: Installationen mit und ohne Quelle.
- T-003 / FR-003, NFR-009: leere Quelle führt nicht zu "veraltet".
- T-004 / FR-004: CSV-Escaping und Unicode.
- T-005 / FR-006: Update-Verfügbarkeit ohne automatische Installation.
- T-006 / FR-007, FR-014: nur ausgewählte Pakete verändern.
- T-007 / FR-009, NFR-004: Bestätigung und validierte IDs.
- T-008 / FR-010: geschützte Komponenten.
- T-009 / NFR-006: UI bleibt während langem Scan bedienbar.
- T-010 / FR-012: Erfolgs-/Fehler-/Abbruch-Log.

## Fixtures
Anonymisierte Ausgaben für `winget list`, `upgrade`, unterschiedliche Sprachversionen, lange Namen, unbekannte Versionen und Fehlermeldungen. Keine echten privaten Inventardaten committen.

## Definition of Done
Code Review, Tests, Dokumentation, keine unbeabsichtigten Systemänderungen, Windows-Smoketest, Release-Notizen.
