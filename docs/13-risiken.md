# Risikoregister

| ID | Risiko | Wirkung | Maßnahme |
|---|---|---|---|
| R-01 | WinGet-Ausgabe lokalisiert/abgeschnitten | falsche Zuordnung | Header-Erkennung, Zellbreiten, gekürzte IDs nie ausführen; strukturierte API (ADR-005) |
| R-02 | Leere Source fehlinterpretiert | falsche Empfehlungen | Herkunft explizit; „Nicht verwaltet“ ≠ veraltet |
| R-03 | Deinstallation entfernt Abhängigkeit | Programmbruch | Schutzliste, Bestätigung, nur eine App |
| R-04 | UAC/Installer scheitert | inkonsistenter Status | Exitcode, Neuscan, Historie |
| R-05 | Mehrere Python-Versionen | Entwicklungsumgebung beschädigt | nur Empfehlung mit Hinweis auf bewusste Parallelinstallation, keine Auto-Löschung |
| R-06 | Sicherheitsstatus nicht belegbar | falsche Sicherheit | keine ungeprüften CVE-Behauptungen in der App |
| R-07 | Paketquellen nicht erreichbar | unvollständiger Scan | Teilscan-Hinweis, kein „aktuell“ ohne Prüfung |
| R-08 | Unsignierte EXE | SmartScreen-Warnung, Vertrauensverlust | onedir, eigener Bootloader, Store-MSIX bzw. Signatur (ADR-010) |
| R-09 | Konflikt-Heuristik irrt (gleicher Name, anderes Produkt) | unnötige Deinstallation | nur „möglicher Konflikt“, Befund sichtbar, Bestätigung, Laufzeiten ausgenommen |
| R-10 | Edge fehlt oder ist durch Richtlinien blockiert | kein App-Fenster | Fallback Standardbrowser |
| R-11 | Store lehnt App-Verwaltungswerkzeug ab | kein warnfreier Vertrieb | Richtlinien vorab prüfen; Alternative Signatur (ADR-010) |
| R-12 | Kompromittierte Build-Abhängigkeit | manipuliertes Release | SHA-gepinnte Actions, Hash-Lockfiles, SBOM-Scan, Provenance |

Risiken bei jeder Phase neu bewerten. Das Projekt ist kein Systemreparaturwerkzeug.