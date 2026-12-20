# Anforderungen

Kennzeichnung: **MUST** verpflichtend, **SHOULD** bevorzugt, **MAY** optional. Jede Anforderung hat eine stabile ID.

## Funktional
- FR-001 MUST: WinGet-Verfügbarkeit prüfen; fehlt WinGet, verständlich erklären (App-Installer aus dem Microsoft Store).
- FR-002 MUST (v0.1): Installierte Apps über WinGet und Registry erfassen und Herkunft markieren; Registry-Einträge, die WinGet bereits meldet, nicht doppelt anzeigen.
- FR-003 MUST (v0.1): WinGet-, Store- und nicht zugeordnete Einträge unterscheiden; "Quelle leer" nicht als Installationsherkunft interpretieren.
- FR-004 MUST (v0.1): Suchen, nach Kennzahl filtern, CSV-Export.
- FR-005 MUST (v0.1): Fehlende/unklare Werte ausdrücklich als unbekannt anzeigen.
- FR-006 MUST (v0.2): Verfügbare Updates je App mit Zielversion anzeigen; Grundlage ist `winget upgrade` im selben Scan.
- FR-007 MUST (v0.2): Update einer einzelnen, explizit gewählten App nach Bestätigung durchführen.
- FR-008 MUST (v0.2): Laufende Aktionen, Rückgabecodes und Fehler anzeigen; Abbruch anfordern können.
- FR-009 MUST (v0.2): Deinstallation einer einzelnen App nur nach expliziter Auswahl und finaler Bestätigung.
- FR-010 MUST (v0.2): Schutzliste für OS-Komponenten, Laufzeiten und Treiber; Deinstallation blockieren und auf Windows-Einstellungen verweisen.
- FR-011 MUST (v0.2): Mögliche Konflikte (Mehrfachinstallationen aus mehreren Quellen, in mehreren Versionen oder doppelt registriert) erkennen, erklären, eine zu behaltende Installation empfehlen und die übrigen zur Deinstallation anbieten – ohne automatische Lösung.
- FR-012 MUST (v0.2): Lokale Aktionshistorie mit Zeit, Paketkennung, Kommando, Ergebnis.
- FR-013 MAY (zurückgestellt): Manuelle Zuordnung nicht verwalteter Apps zu WinGet-Katalogpaketen. Entfernt zugunsten einer einfacheren UI (ADR-008).
- FR-014 MUST: Weder Scan noch Start lösen Updates oder Deinstallationen aus.
- FR-015 MUST: WinGet-Paket-Pins respektieren und anzeigen; angeheftete Pakete nicht aktualisieren.
- FR-016 MUST: Beim Start automatisch einen lesenden Scan (Inventar, Updates, Pins) ausführen und bis dahin den letzten Snapshot zeigen.
- FR-017 MUST: Eine einzige Ansicht ohne Navigation (siehe `07-ux.md`).

## Nichtfunktional
- NFR-001 MUST: Windows 10/11; eigenes App-Fenster über Microsoft Edge (Fallback Standardbrowser); kein Netzwerkzugriff außerhalb des Loopback-Interfaces.
- NFR-002 MUST: Standardmäßig keine Administratorrechte; UAC nur durch den jeweiligen Installer.
- NFR-003 MUST: Keine Telemetrie, keine Cloud-Anmeldung.
- NFR-004 MUST: Keine Shell-Stringausführung; nur Argumentlisten und validierte, ungekürzte Paketkennungen.
- NFR-005 MUST: Zeitlimits, Abbruchmöglichkeit und sichere Fehlerbehandlung bei externen Prozessen.
- NFR-006 MUST: Keine UI-Blockierung bei langen Scans.
- NFR-007 SHOULD: Barrierearme, tastaturbedienbare deutsche Oberfläche.
- NFR-008 MUST: Logs dürfen keine unnötigen persönlichen Daten enthalten.
- NFR-009 MUST: Unbekannte Quelle/Version nie als "veraltet" oder "unsicher" klassifizieren.
- NFR-010 MUST: Leichtgewichtig – portables Paket ohne Installation und ohne zusätzliche Laufzeit, Ziel < 30 MB entpackt.
- NFR-011 MUST: Jeder Build ist versioniert, getestet, mit SBOM versehen und auf bekannte Schwachstellen geprüft; Releases tragen Prüfsummen und eine Provenance-Attestierung.
- NFR-012 SHOULD: Distribution ohne SmartScreen-/Defender-Warnungen (Store-MSIX oder signierte EXE, siehe ADR-010).

## Rückverfolgbarkeit
Tests und Akzeptanzkriterien in `08-teststrategie.md` und `12-abnahme.md` referenzieren die FR-/NFR-IDs.