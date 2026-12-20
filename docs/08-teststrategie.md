# Teststrategie

## Ebenen
- Unit: Parser, Merge, Konflikte, Schutzregeln, Argumentaufbau, Versionierung.
- Integration: Manager mit gefälschtem WinGet-Runner; lokaler HTTP-Server mit echten Requests.
- Build-Smoke-Test: Die gepackte `WinCare.exe --self-test` muss in CI mit Exitcode 0 enden (Web-Assets vorhanden, Server bindet).
- Windows E2E (manuell): Windows 10/11, deutsche/englische WinGet-Ausgabe, User-/Admin-Kontext, UAC-Abbruch.

## Pflichtfälle
- T-001 / FR-001: WinGet fehlt, Timeout, Fehlercode.
- T-002 / FR-002: Registry-Einträge werden an WinGet-Zeilen angereichert statt dupliziert; gekürzte Namen werden ergänzt.
- T-003 / FR-003, NFR-009: leere Quelle führt nicht zu "veraltet".
- T-004 / FR-004: CSV-Escaping, Unicode, BOM, Download-Header.
- T-005 / FR-006, FR-015: `upgrade`-Tabelle (DE), Fußzeilen, zweite Tabelle und Pins; Exitcode „keine Pakete“.
- T-006 / FR-007, FR-009, FR-014: nur die gewählte App, nur mit gültiger Planung; abgelehnte Pläne starten keinen Prozess.
- T-007 / NFR-004: Validierung von IDs (Metazeichen, führendes `-`, gekürzt, lokal nur bei Deinstallation); `uninstall` ohne `--accept-package-agreements`.
- T-008 / FR-010: geschützte Komponenten werden blockiert.
- T-009 / NFR-006: Abbruch und Sperre paralleler Aufgaben.
- T-010 / FR-012: Erfolg/Fehler im Verlauf mit Kommando.
- T-011 / FR-011: Konflikte nach Quellen, Versionen, Duplikaten; Empfehlung; Laufzeiten ausgenommen.
- T-012 / NFR-001: Token-, Host- und Pfadprüfung der lokalen API; Idle-Abschaltung nur ohne laufende Aufgabe.
- T-013 / FR-017: UI ohne Inline-Code, eindeutige IDs, Aktionen nur über Bestätigung.

## Fixtures
Anonymisierte, synthetische Ausgaben für `winget list`, `upgrade`, unterschiedliche Sprachversionen, lange Namen, CJK-Zeichen, unbekannte Versionen. Keine echten privaten Inventardaten committen. Tests schreiben nur in ein temporäres `%LOCALAPPDATA%` (`tests/conftest.py`).

## Definition of Done
Code Review, grüne CI (Lint, Tests auf Python 3.11–3.13, Build, Smoke-Test, SBOM-Scan), Dokumentation, keine unbeabsichtigten Systemänderungen, Changelog.