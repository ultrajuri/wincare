# Anforderungen

Kennzeichnung: **MUST** verpflichtend, **SHOULD** bevorzugt, **MAY** optional. Jede Anforderung hat eine stabile ID.

## Funktional
- FR-001 MUST: WinGet-Verfügbarkeit und Version prüfen; Fehler verständlich darstellen.
- FR-002 MUST (v0.1): Installierte Apps über geeignete Quellen erfassen und Herkunft markieren.
- FR-003 MUST (v0.1): WinGet-, Store- und nicht zugeordnete Einträge unterscheiden; "Quelle leer" nicht als Installationsherkunft interpretieren.
- FR-004 MUST (v0.1): Suchen, filtern, sortieren, CSV-Export.
- FR-005 MUST (v0.1): Fehlende/unklare Werte ausdrücklich als unbekannt anzeigen.
- FR-006 MUST (v0.2): Verfügbare Updates nach Paket-ID und Version anzeigen.
- FR-007 MUST (v0.2): Einzelne oder mehrere explizit ausgewählte Updates durchführen.
- FR-008 MUST (v0.2): Laufende Aktionen, Rückgabecodes und Fehler anzeigen.
- FR-009 MUST (v1.0): Deinstallation nur nach expliziter Auswahl und finaler Bestätigung.
- FR-010 MUST (v1.0): Schutzliste für OS-Komponenten, Laufzeiten und Treiber; blockieren oder gesondert warnen.
- FR-011 SHOULD (v1.0): Mögliche Mehrfachversionen gruppieren, ohne sie als Duplikate zu behaupten.
- FR-012 MUST (v1.0): Lokale Aktionshistorie mit Zeit, Paketkennung, Kommando, Ergebnis.
- FR-013 SHOULD: Manuelle Zuordnung zu WinGet-Katalogkandidaten mit Konfidenz und Bestätigung.
- FR-014 MUST: Keine Update-/Deinstallationsaktion beim Scan oder Start.
- FR-015 SHOULD: Paket-Pins und Updatesperren berücksichtigen.

## Nichtfunktional
- NFR-001 MUST: Windows 10/11, Python >=3.11; lokale Browser-UI, Start durch Doppelklick, kein Netzwerkzugriff außerhalb des Loopback-Interfaces.
- NFR-002 MUST: Standardmäßig keine Administratorrechte.
- NFR-003 MUST: Keine Telemetrie, keine Cloud-Anmeldung.
- NFR-004 MUST: Keine Shell-Stringausführung; nur Argumentlisten und validierte Paketkennungen.
- NFR-005 MUST: Zeitlimits, Abbruchmöglichkeit und sichere Fehlerbehandlung bei externen Prozessen.
- NFR-006 MUST: Keine UI-Blockierung bei langen Scans.
- NFR-007 SHOULD: Barrierearme, tastaturbedienbare deutsche Oberfläche.
- NFR-008 MUST: Logs dürfen keine unnötigen persönlichen Daten enthalten.
- NFR-009 MUST: Unbekannte Quelle/Version nie als "veraltet" oder "unsicher" klassifizieren.

## Rückverfolgbarkeit
Tests und Akzeptanzkriterien in `08-teststrategie.md` und `12-abnahme.md` referenzieren die FR-/NFR-IDs.
