# Risikoregister

| ID | Risiko | Wirkung | Maßnahme |
|---|---|---|---|
| R-01 | WinGet-Ausgabe lokalisiert/abgeschnitten | falsche Zuordnung | strukturierte API evaluieren; Fixtures |
| R-02 | Leere Source fehlinterpretiert | falsche Empfehlungen | Provenienz explizit; keine automatische Bewertung |
| R-03 | Deinstallation entfernt Abhängigkeit | Programmbruch | Schutzliste, Warnung, manuelle Bestätigung |
| R-04 | UAC/Installer scheitert | inkonsistenter Status | Exitcode, Rescan, Historie |
| R-05 | Mehrere Python-Versionen | Entwicklungsumgebung beschädigt | nur Gruppierung, keine Auto-Löschung |
| R-06 | Sicherheitsstatus nicht belegbar | falsche Sicherheit | keine ungeprüften CVE-Behauptungen |
| R-07 | Paketquellen nicht erreichbar | unvollständiger Scan | Zustand "unbekannt", kein "aktuell" |
| R-08 | Unsignierte EXE | Vertrauens-/SmartScreen-Warnungen | Release-Signierung prüfen |

Risiken bei jeder Phase neu bewerten. Das Projekt ist kein Systemreparaturwerkzeug.
