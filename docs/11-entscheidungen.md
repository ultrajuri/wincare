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

## ADR-007: Lokale Web-UI statt nativer Python-Widgets (gewählt)
Die Anwendung benötigt eine bessere, automatisierbar testbare UI. Standard-HTML/CSS/JavaScript ermöglicht Browser- und Playwright-Tests, ohne ein UI-Framework zur Laufzeit zu installieren. Ein gebündelter Python-HTTP-Server bindet ausschließlich an Loopback; Doppelklick startet ihn und öffnet den Standardbrowser. Es werden keine externen Web-Ressourcen geladen. Aktionen sind durch ein zufälliges lokales Sitzungstoken geschützt.
