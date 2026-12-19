# Architekturentscheidungen (ADR)

## ADR-001: Python + PySide6 (gewählt)
Grund: schneller lokaler Desktop-Prototyp, native Windows-Bedienung. Alternative: .NET/WPF, Tauri. Nachteil: Python-Runtime/Packaging.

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
