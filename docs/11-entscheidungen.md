# Architekturentscheidungen (ADR)

## ADR-001: Python + PySide6 (abgelöst)
Ursprüngliche Wahl für den Desktop-Prototyp. Die Qt-Runtime machte das portable Paket unnötig groß; siehe ADR-007.

## ADR-002: WinGet als primäre Datenquelle (gewählt)
Registry als Ergänzung geplant. WinGet erkennt auch fremd installierte Apps; Quelle und Installationsmethode sind nicht identisch.

## ADR-003: Standardmäßig read-only (gewählt)
Mutierende Funktionen folgen erst nach Identitäts- und Sicherheitsvalidierung.

## ADR-004: SQLite (geplant)
Lokale Snapshots und Aktionshistorie, kein Server.

## ADR-005: Strukturierte Schnittstelle vor Tabellenparser (offen)
WinGet CLI-Tabellen sind nicht stabil maschinenlesbar. Evaluation Microsoft.WinGet.Client/COM gegen tatsächliche Zielumgebung erforderlich.

## ADR-006: Keine Nutzungsheuristik ohne belastbare Daten (gewählt)
"Ungenutzt" darf nicht aus bloßer Existenz/Installationsdatum abgeleitet werden.

## ADR-007: Tkinter/ttk statt PySide6 (gewählt)
WinCare ist Windows-only und benötigt keine komplexen, plattformübergreifenden Widgets. Tkinter/ttk ist Teil der Python-Standardbibliothek, reduziert externe Runtime-Abhängigkeiten und liefert native Windows-Steuerelemente. Die portable EXE wird nach der Migration im Windows-CI gemessen; PySide6/Qt wird nicht mehr gebündelt.
